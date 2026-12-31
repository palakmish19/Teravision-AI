"""TerraVision AI engine entry point: uvicorn app.main:app"""
import logging
import time
import uuid
from collections.abc import Awaitable, Callable

from fastapi import Depends, FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware

from app.api.deps import require_api_key
from app.api.errors import register_error_handlers
from app.api.routes import flood, geospatial, health, landslide, rainfall, roads, satellite, terrain
from app.config.settings import get_settings
from app.utils.logging import configure_logging

logger = logging.getLogger("terravision")


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging(settings.log_level)
    app = FastAPI(title="TerraVision AI Engine", version=health.VERSION)

    @app.middleware("http")
    async def log_requests(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        request_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex
        started = time.perf_counter()
        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        logger.info(
            "%s %s %s %.1fms id=%r",
            request.method, request.url.path, response.status_code,
            (time.perf_counter() - started) * 1000, request_id,
        )
        return response

    if settings.cors_origin_list:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=settings.cors_origin_list,
            allow_methods=["GET", "POST"],
            allow_headers=["Content-Type", "X-API-Key", "X-Request-ID"],
        )

    register_error_handlers(app)
    app.include_router(health.router)
    for module in (flood, landslide, roads, satellite, terrain, rainfall, geospatial):
        app.include_router(
            module.router, prefix="/api/v1", dependencies=[Depends(require_api_key)]
        )
    return app


app = create_app()
