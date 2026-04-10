"""FastAPI application entrypoint and health contract."""

from __future__ import annotations

from dotenv import load_dotenv

load_dotenv()

from fastapi import FastAPI, HTTPException, status

from app.api.v1.router import api_v1_router
from app.core.config import load_settings_from_env
from app.db.session import check_database_connection


def startup_check() -> None:
    """Validate required runtime contract early and fail clearly."""
    try:
        load_settings_from_env()
    except ValueError as exc:
        raise RuntimeError(f"API startup configuration error: {exc}") from exc


def create_app() -> FastAPI:
    """Create and configure FastAPI app for API service foundation."""
    app = FastAPI(title="AIWeave API", version="0.1.0")

    @app.on_event("startup")
    def on_startup() -> None:
        startup_check()

    @app.get("/health/live")
    def health_live() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/health/ready")
    def health_ready() -> dict[str, str]:
        if not check_database_connection():
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="database unavailable",
            )
        return {"status": "ready"}

    app.include_router(api_v1_router, prefix="/api/v1")
    return app


app = create_app()


if __name__ == "__main__":
    print("AIWeave API application factory loaded successfully.")
