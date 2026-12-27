"""Expire unclaimed commands using each command's expires_at deadline.

The CLI and optional scheduler sweep all devices. Command/history endpoints
also sweep the authenticated device so the UI never waits for a background job.
Commands already delivered keep their ACK lifecycle; they are not replayed.
"""
import logging
import time
from sqlalchemy import and_, or_

log = logging.getLogger(__name__)


def expire_pending_commands(device_id=None, now=None):
    """Mark expired pending commands as timeout and return the affected count."""
    from app import db
    from app.models import ActuatorCommand

    now = int(time.time()) if now is None else now
    query = ActuatorCommand.query.filter(
        ActuatorCommand.status == "pending",
        or_(ActuatorCommand.expires_at <= now,
            and_(ActuatorCommand.actuator == "feeder", ActuatorCommand.created_at + 10 <= now)),
    )
    if device_id is not None:
        query = query.filter_by(device_id=device_id)
    updated = query.update(
        {ActuatorCommand.status: "timeout", ActuatorCommand.completed_at: now},
        synchronize_session=False,
    )
    if updated:
        db.session.commit()
    return updated


def start_scheduler(app, interval_minutes=1):
    """Jalankan BackgroundScheduler (daemon) di dalam proses ini."""
    from apscheduler.schedulers.background import BackgroundScheduler

    def _run():
        with app.app_context():
            n = expire_pending_commands()
            if n:
                log.warning("scheduler: %d command expired", n)

    sched = BackgroundScheduler(daemon=True)
    sched.add_job(_run, "interval", minutes=interval_minutes,
                  id="expire_pending_commands", replace_existing=True,
                  max_instances=1, coalesce=True)
    sched.start()
    app.extensions["scheduler"] = sched
    log.warning("scheduler aktif: expire_pending_commands tiap %d menit",
                interval_minutes)
    return sched
