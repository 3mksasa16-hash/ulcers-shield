from __future__ import annotations

import time

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from backend.app.api.v1.router import api_router
from backend.app.core.config import get_settings
from backend.app.core.project import OUTPUT_SEMANTICS, PROJECT_DESCRIPTION
from backend.app.core.validation import install_validation_handler
from backend.app.db.init_db import create_db
from backend.app.db.session import SessionLocal
from backend.app.logging.config import configure_logging
from backend.app.security import AuthService


def create_app() -> FastAPI:
    configure_logging()
    settings = get_settings()
    app = FastAPI(
        title="Ulcers Shield API",
        description=f"{PROJECT_DESCRIPTION} {OUTPUT_SEMANTICS}",
        version="0.1.0",
    )
    install_validation_handler(app)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["X-Process-Time-Ms"],
    )

    # Register after CORS so this timer is the outer middleware and also adds
    # the header to CORS preflight responses.
    @app.middleware("http")
    async def process_time_header(request: Request, call_next):
        started = time.perf_counter()
        response = await call_next(request)
        elapsed_ms = (time.perf_counter() - started) * 1000.0
        response.headers["X-Process-Time-Ms"] = f"{elapsed_ms:.2f}"
        if request.url.path.endswith("/telemetry"):
            print(
                f"[SERVER LATENCY] {request.method} {request.url.path} -> "
                f"{elapsed_ms:.2f} ms",
                flush=True,
            )
        return response

    app.include_router(api_router)

    @app.on_event("startup")
    def startup() -> None:
        create_db()
        with SessionLocal() as db:
            AuthService().seed_admin(db)
            db.commit()

    return app


app = create_app()
