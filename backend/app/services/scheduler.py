from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import Optional
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.interval import IntervalTrigger
from sqlalchemy import select

from app.core.config import Settings, get_settings
from app.db.models import Watcher
from app.db.session import SessionLocal
from app.services.runner import CheckRunner

logger = logging.getLogger(__name__)

try:
    SAO_PAULO_TZ = ZoneInfo("America/Sao_Paulo")
except ZoneInfoNotFoundError:
    SAO_PAULO_TZ = timezone(timedelta(hours=-3))


class SchedulerService:
    """Gerencia jobs agendados no APScheduler para cada Watcher ativo."""

    def __init__(self, runner: CheckRunner, settings: Optional[Settings] = None) -> None:
        self._runner = runner
        self._settings = settings or get_settings()
        self._scheduler = AsyncIOScheduler(timezone=SAO_PAULO_TZ)
        self._started = False

    def start(self) -> None:
        if not self._settings.SCHEDULER_ENABLED or self._started:
            return
        self._scheduler.start()
        self._started = True
        self.reload_all()

    def shutdown(self) -> None:
        if self._started:
            self._scheduler.shutdown(wait=False)
            self._started = False

    def _job_id(self, watcher_id: int) -> str:
        return f"watcher_{watcher_id}"

    def _build_trigger(self, schedule_type: str, schedule_value: str):
        if schedule_type == "cron":
            return CronTrigger.from_crontab(schedule_value.strip(), timezone=SAO_PAULO_TZ)
        minutes = max(1, int(schedule_value))
        return IntervalTrigger(minutes=minutes)

    def reload_all(self) -> None:
        if not self._started:
            return
        db = SessionLocal()
        try:
            watchers = db.scalars(select(Watcher).where(Watcher.is_active.is_(True))).all()
            for watcher in watchers:
                self.sync_watcher(watcher)
        finally:
            db.close()

    def sync_watcher(self, watcher: Watcher) -> None:
        if not self._started:
            return
        job_id = self._job_id(watcher.id)
        if not watcher.is_active:
            self.remove_watcher(watcher.id)
            return

        trigger = self._build_trigger(watcher.schedule_type, watcher.schedule_value)
        self._scheduler.add_job(
            self._runner.run_watcher,
            trigger=trigger,
            args=[watcher.id],
            id=job_id,
            replace_existing=True,
            max_instances=1,
            coalesce=True,
        )
        logger.info("Watcher %s (%s) agendado (%s: %s)", watcher.id, watcher.name, watcher.schedule_type, watcher.schedule_value)

    def remove_watcher(self, watcher_id: int) -> None:
        if not self._started:
            return
        job_id = self._job_id(watcher_id)
        if self._scheduler.get_job(job_id) is not None:
            self._scheduler.remove_job(job_id)

    def get_next_run_at(self, watcher_id: int) -> Optional[datetime]:
        if not self._started:
            return None
        job = self._scheduler.get_job(self._job_id(watcher_id))
        return job.next_run_time if job else None
