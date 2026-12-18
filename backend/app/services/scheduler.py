"""In-process APScheduler: daily expiry checks (and one catch-up run shortly after start-up)."""

from __future__ import annotations

import logging
from datetime import UTC, datetime, timedelta

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger

from app.core.config import get_settings
from app.db.session import SessionLocal, get_engine

log = logging.getLogger(__name__)


def run_expiry_job() -> dict | None:
    from app.services import expiry_service

    get_engine()
    db = SessionLocal()
    try:
        return expiry_service.run_all(db)
    except Exception:
        db.rollback()
        log.exception("Expiry job failed")
        return None
    finally:
        db.close()


def start_scheduler() -> BackgroundScheduler:
    s = get_settings()
    scheduler = BackgroundScheduler(timezone=s.app_timezone)
    scheduler.add_job(run_expiry_job, CronTrigger(hour=s.expiry_job_hour, minute=0, timezone=s.app_timezone),
                      id="expiry_daily", replace_existing=True, coalesce=True, max_instances=1)
    scheduler.add_job(run_expiry_job, "date", run_date=datetime.now(UTC) + timedelta(seconds=30),
                      id="expiry_catchup", replace_existing=True)
    scheduler.start()
    log.info("Scheduler started (daily expiry check at %02d:00 %s)", s.expiry_job_hour, s.app_timezone)
    return scheduler
