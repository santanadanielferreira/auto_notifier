from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import router
from app.core.config import Settings, get_settings
from app.db.base import Base
from app.db.session import engine
from app.modules.registry import module_registry
from app.notifiers.registry import notifier_registry
from app.services.runner import CheckRunner
from app.services.scheduler import SchedulerService


def create_app(settings: Settings | None = None, auto_create_tables: bool = True) -> FastAPI:
    cfg = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        if auto_create_tables:
            cfg.ensure_sqlite_dir()
            Base.metadata.create_all(bind=engine)
        module_registry.discover()
        notifier_registry.discover()

        runner = CheckRunner(settings=cfg)
        scheduler = SchedulerService(runner=runner, settings=cfg)
        app.state.runner = runner
        app.state.scheduler = scheduler
        scheduler.start()
        try:
            yield
        finally:
            scheduler.shutdown()

    app = FastAPI(title=cfg.APP_NAME, lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(router)
    return app


app = create_app()
