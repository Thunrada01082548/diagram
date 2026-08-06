from __future__ import annotations

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from .api.errors import register_exception_handlers
from .api.routes import create_router
from .core.config import FRONTEND_DIR, Settings, settings
from .infrastructure.renderer_client import RendererClient
from .jobs.store import InMemoryJobStore, JobStore
from .services.pipeline import DiagramPipeline


def create_app(
    app_settings: Settings | None = None,
    *,
    job_store: JobStore | None = None,
    renderer_client: RendererClient | None = None,
) -> FastAPI:
    active_settings = app_settings or settings
    store = job_store or InMemoryJobStore()
    renderer = renderer_client or RendererClient(
        active_settings.renderer_url,
        active_settings.renderer_timeout_seconds,
    )
    pipeline = DiagramPipeline(active_settings, store, renderer)

    app = FastAPI(
        title="Text-to-Diagram Job API",
        version="2.2.0",
        description="OpenRouter-first job API for Graph JSON, Mermaid and PNG generation",
    )
    app.state.job_store = store
    app.state.pipeline = pipeline
    register_exception_handlers(app)
    app.include_router(create_router(active_settings, pipeline, store))
    app.mount("/static", StaticFiles(directory=FRONTEND_DIR), name="static")
    return app


app = create_app()
