"""Uji OTA tanpa menghubungi GitHub atau perangkat fisik."""
from datetime import datetime, timezone
import hashlib
import io
import json

from app.routes import firmware as ota
from test_kontrak import client, DEVICE, KEY


def test_delivery(client, monkeypatch, tmp_path):
    monkeypatch.setenv("FIRMWARE_DIR", str(tmp_path))
    monkeypatch.setenv("PILOT_DEVICES", "")
    monkeypatch.setenv("SOAK_DAYS", "14")
    monkeypatch.setenv("PUBLIC_BASE_URL", "https://ota.invalid")
    monkeypatch.delenv("GITHUB_REPO", raising=False)
    headers = {"X-Device-Key": KEY}
    payload = b"test esp32"
    item = {"version": "1.4.5", "size": len(payload),
            "sha256": hashlib.sha256(payload).hexdigest(),
            "md5": hashlib.md5(payload).hexdigest()}
    url = "/api/firmware/manifest?device_id=" + DEVICE
    binary = "/api/firmware/bin/1.4.5?device_id=" + DEVICE

    def github(req, timeout):
        address = req if isinstance(req, str) else req.full_url
        if address == "https://api.github.com/repos/alpinaditya401/Aquasmart/releases/latest":
            data = {"tag_name": "v1.4.5", "published_at": datetime.now(timezone.utc).isoformat(),
                    "assets": [{"name": "manifest.json",
                                "browser_download_url": "https://example.invalid/manifest.json"}]}
        elif address == "https://example.invalid/manifest.json":
            data = {"board": "esp32", "latest": item, "stable": item}
        else:
            assert address == "https://github.com/alpinaditya401/Aquasmart/releases/download/v1.4.5/firmware.bin"
            return io.BytesIO(payload)
        return io.BytesIO(json.dumps(data).encode())

    monkeypatch.setattr(ota.urllib.request, "urlopen", github)
    assert client.get(url).status_code == 401
    assert client.get(binary, headers={"X-Device-Key": "wrong"}).status_code == 401
    assert client.get(url, headers=headers).json["latest"] == {}
    assert client.get(binary, headers=headers).status_code == 403
    monkeypatch.setenv("PILOT_DEVICES", DEVICE)
    reply = client.get(url, headers=headers)
    assert reply.json["latest"]["url"] == "https://ota.invalid" + binary
    assert reply.json["stable"] == {}
    with client.get(binary, headers=headers) as response:
        assert response.data == payload
    monkeypatch.setenv("PUBLIC_BASE_URL", "http://unsafe.invalid")
    assert client.get(url, headers=headers).status_code == 503
    report = {"device_id": DEVICE, "event": "valid", "fw_version": "1.4.5"}
    assert client.post("/api/firmware/report", json=report, headers=headers).status_code == 200
    monkeypatch.setenv("FIRMWARE_ADMIN_TOKEN", "dummy")
    assert client.get("/api/firmware/status").status_code == 401
    info = client.get("/api/firmware/status", headers={"X-Admin-Token": "dummy"})
    assert info.json["devices"][DEVICE]["fw_version"] == "1.4.5"
