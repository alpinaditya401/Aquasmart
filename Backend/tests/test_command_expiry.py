"""Regression tests for expired commands shown as Antre after reconnect."""
import hashlib
import time
import json
from datetime import datetime, timezone

import bcrypt
import pytest

from app import create_app, db
from app.models import ActuatorCommand, Device, DeviceCredential, DeviceTelemetry, User
from app.scheduler import expire_pending_commands

DEVICE = "AQS-EXPIRY-01"
OTHER_DEVICE = "AQS-EXPIRY-02"
KEY = "expiry-test-device-key-only"


@pytest.fixture()
def client(monkeypatch):
    monkeypatch.setenv("SCHEDULER_ENABLED", "false")
    monkeypatch.setenv("FEED_FAST_RESPONSE_REQUIRED", "false")
    app = create_app("testing")
    app.config.update(SECRET_KEY="expiry-test", SESSION_COOKIE_SECURE=False)
    with app.app_context():
        db.create_all()
        user = User(username="expiry-test", name="Expiry test", role="admin",
                    password_hash=bcrypt.hashpw(b"test-only", bcrypt.gensalt(rounds=4)).decode())
        db.session.add(user)
        db.session.flush()
        for device_id in [DEVICE, OTHER_DEVICE]:
            db.session.add(Device(id=device_id, user_id=user.id, name="Test", location="Lab"))
            db.session.add(DeviceCredential(device_id=device_id,
                key_hash=hashlib.sha256(KEY.encode()).hexdigest(), rotated_at="2026-12-27T00:00:00Z"))
        db.session.commit()
    with app.test_client() as client:
        response = client.post("/api/auth/login", json={"username": "expiry-test", "password": "test-only"})
        assert response.status_code == 200
        client.test_csrf = {"X-CSRF-Token": response.json["csrf_token"]}
        yield client


def add_command(client, command_id, *, status="pending", expires_at=None,
                created_at=None, device_id=DEVICE, actuator="feeder"):
    now = int(time.time())
    with client.application.app_context():
        db.session.add(ActuatorCommand(id=command_id, device_id=device_id, user_id=1,
            actuator=actuator, value=1, duration=8, request_id="request-" + command_id,
            status=status, simulation=0, provenance="manual",
            created_at=now - 1 if created_at is None else created_at,
            expires_at=now - 1 if expires_at is None else expires_at,
            delivered_at=now - 2 if status in ("delivered", "succeeded") else None,
            completed_at=now - 1 if status == "succeeded" else None))
        db.session.commit()


def state(client, command_id):
    with client.application.app_context():
        command = db.session.get(ActuatorCommand, command_id)
        return {key: getattr(command, key) for key in
                ["id", "status", "created_at", "expires_at", "delivered_at", "completed_at"]}


def test_deadline_not_age_and_exact_boundary(client, monkeypatch):
    now = int(time.time())
    add_command(client, "expired-young", created_at=now - 1, expires_at=now - 1)
    add_command(client, "at-deadline", expires_at=now)
    add_command(client, "old-but-valid", created_at=now - 3600, expires_at=now + 300, actuator="aerator")
    add_command(client, "still-delivered", status="delivered")
    add_command(client, "already-succeeded", status="succeeded")
    monkeypatch.setenv("COMMAND_EXPIRY_MINUTES", "9999")
    with client.application.app_context():
        assert expire_pending_commands(now=now) == 2
        assert expire_pending_commands(now=now) == 0
    for command_id in ["expired-young", "at-deadline"]:
        row = state(client, command_id)
        assert row["status"] == "timeout"
        assert row["completed_at"] == now and row["delivered_at"] is None
    assert state(client, "old-but-valid")["status"] == "pending"
    assert state(client, "still-delivered")["status"] == "delivered"
    assert state(client, "already-succeeded")["status"] == "succeeded"


def test_history_immediately_expires_without_scheduler_and_is_device_scoped(client):
    add_command(client, "expired")
    add_command(client, "other-device", device_id=OTHER_DEVICE)
    response = client.get(f"/api/devices/{DEVICE}/commands")
    assert response.status_code == 200
    assert response.json["commands"][0]["status"] == "timeout"
    assert response.json["commands"][0]["completed_at"] is not None
    assert state(client, "other-device")["status"] == "pending"


def test_device_reconnect_does_not_deliver_expired_feed(client):
    add_command(client, "expired")
    add_command(client, "ready", expires_at=int(time.time()) + 300)
    response = client.get(f"/api/device/devices/{DEVICE}/commands", headers={"X-Device-Key": KEY})
    assert response.status_code == 200
    assert [row["id"] for row in response.json["commands"]] == ["ready"]
    assert state(client, "expired")["status"] == "timeout"
    assert state(client, "ready")["status"] == "delivered"
    assert client.get(f"/api/device/devices/{DEVICE}/commands",
        headers={"X-Device-Key": KEY}).json["commands"] == []


def test_feeding_history_includes_newly_expired_command(client):
    add_command(client, "expired")
    response = client.get(f"/api/devices/{DEVICE}/feeding-logs")
    assert response.status_code == 200
    assert response.json["feeding_logs"][0]["id"] == "expired"
    assert response.json["feeding_logs"][0]["status"] == "timeout"


def test_idempotent_retry_returns_timeout_instead_of_requeuing_old_feed(client):
    add_command(client, "expired")
    response = client.post(f"/api/devices/{DEVICE}/control", headers=client.test_csrf,
        json={"actuator": "feeder", "value": True, "duration": 8, "request_id": "request-expired"})
    assert response.status_code == 200
    assert response.json["command"]["status"] == "timeout"
    with client.application.app_context():
        assert ActuatorCommand.query.count() == 1


def test_new_feed_can_be_queued_after_previous_expires(client):
    add_command(client, "expired")
    response = client.post(f"/api/devices/{DEVICE}/control", headers=client.test_csrf,
        json={"actuator": "feeder", "value": True, "duration": 1, "request_id": "new-request"})
    assert response.status_code == 201
    assert response.json["command"]["status"] == "pending"
    assert state(client, "expired")["status"] == "timeout"


def test_unauthenticated_poll_cannot_change_queue(client):
    add_command(client, "expired")
    assert client.get(f"/api/device/devices/{DEVICE}/commands").status_code == 401
    assert state(client, "expired")["status"] == "pending"


def test_manual_feed_start_window_is_ten_seconds_not_the_execution_lease(client):
    now = int(time.time())
    add_command(client, "too-late", created_at=now - 10, expires_at=now + 290)
    add_command(client, "within-window", created_at=now - 9, expires_at=now + 291)
    add_command(client, "already-running", created_at=now - 12,
                expires_at=now + 288, status="delivered")
    with client.application.app_context():
        assert expire_pending_commands(now=now) == 1
    assert state(client, "too-late")["status"] == "timeout"
    assert state(client, "within-window")["status"] == "pending"
    assert state(client, "already-running")["status"] == "delivered"


def test_single_slot_poll_leaves_other_commands_pending(client):
    now = int(time.time())
    add_command(client, "first", created_at=now - 1, expires_at=now + 299)
    add_command(client, "second", created_at=now, expires_at=now + 300, actuator="aerator")
    response = client.get(f"/api/device/devices/{DEVICE}/commands?limit=1",
                          headers={"X-Device-Key": KEY})
    assert [row["id"] for row in response.json["commands"]] == ["first"]
    assert state(client, "second")["status"] == "pending"


def test_fast_mode_rejects_unconfirmed_or_old_firmware_without_queuing(client, monkeypatch):
    monkeypatch.setenv("FEED_FAST_RESPONSE_REQUIRED", "true")
    response = client.post(f"/api/devices/{DEVICE}/control", headers=client.test_csrf,
        json={"actuator": "feeder", "value": True, "duration": 1, "request_id": "fast-not-ready"})
    assert response.status_code == 503
    assert response.json["error"]["code"] == "device_not_ready"
    with client.application.app_context():
        assert ActuatorCommand.query.count() == 0


def test_fast_mode_accepts_recent_capability_and_rejects_stale_or_legacy(client, monkeypatch):
    monkeypatch.setenv("FEED_FAST_RESPONSE_REQUIRED", "true")
    from app.command_readiness import fast_manual_feed_ready
    timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    with client.application.app_context():
        row = DeviceTelemetry(device_id=DEVICE, created_at=timestamp, received_at=timestamp,
            provenance="device", simulation=0, source_session="fast-manual-test",
            payload=json.dumps({"fw_version": "1.4.9", "command_poll_interval_ms": 1000,
                                "manual_feed_start_window_seconds": 10}))
        db.session.add(row)
        db.session.commit()
        assert fast_manual_feed_ready(DEVICE)
        row.created_at = "2020-01-01T00:00:00Z"
        db.session.commit()
        assert not fast_manual_feed_ready(DEVICE)
        row.created_at = timestamp
        row.payload = json.dumps({"fw_version": "1.4.7"})
        db.session.commit()
        assert not fast_manual_feed_ready(DEVICE)


def test_firmware_poll_always_includes_boolean_simulation_with_legacy_model(client, monkeypatch):
    original = ActuatorCommand.to_dict
    def legacy(command):
        body = original(command)
        body.pop("simulation", None)
        return body
    monkeypatch.setattr(ActuatorCommand, "to_dict", legacy)
    add_command(client, "legacy-serializer", expires_at=int(time.time()) + 300)
    response = client.get(f"/api/device/devices/{DEVICE}/commands?limit=1",
                          headers={"X-Device-Key": KEY})
    assert response.status_code == 200
    assert response.json["commands"][0]["simulation"] is False
