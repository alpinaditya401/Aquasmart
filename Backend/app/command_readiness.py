"""Admission check for installations that require the fast manual-feed protocol."""
from datetime import datetime, timezone
import json
import os

from app.models import DeviceTelemetry


def fast_manual_feed_ready(device_id):
    if os.environ.get("FEED_FAST_RESPONSE_REQUIRED", "false").lower() != "true":
        return True
    row = (DeviceTelemetry.query.filter_by(device_id=device_id, provenance="device")
           .order_by(DeviceTelemetry.received_at.desc(), DeviceTelemetry.id.desc()).first())
    if not row or row.simulation:
        return False
    try:
        payload = json.loads(row.payload)
        received = datetime.fromisoformat(row.received_at.replace("Z", "+00:00"))
        measured = datetime.fromisoformat(row.created_at.replace("Z", "+00:00"))
        now = datetime.now(timezone.utc)
        return (bool(payload.get("fw_version"))
                and payload.get("command_poll_interval_ms") == 1000
                and payload.get("manual_feed_start_window_seconds") == 10
                and -5 <= (now - received).total_seconds() <= 30
                and -5 <= (now - measured).total_seconds() <= 30)
    except (ValueError, TypeError, AttributeError):
        return False
