"""Shared-secret check between Express and the AI engine."""
import secrets

from typing import Any

from fastapi import Depends
from fastapi.security import APIKeyHeader

from app.api.errors import APIError
from app.config.settings import Settings, get_settings
from app.integration.schemas import AreaQuery
from app.satellite.common import Area, BoxArea, PointArea
from app.satellite.earth_engine import EarthEngineError, EarthEngineService, get_ee_service

api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


def require_api_key(
    key: str | None = Depends(api_key_header),
    settings: Settings = Depends(get_settings),
) -> None:
    expected = settings.ai_engine_api_key
    if expected is None or not expected.get_secret_value():
        return  # auth disabled
    if key is None or not secrets.compare_digest(
        key.encode(), expected.get_secret_value().encode()
    ):
        raise APIError(401, "UNAUTHORIZED", "Missing or invalid X-API-Key")


def not_implemented(phase: int) -> APIError:
    return APIError(
        501, "NOT_IMPLEMENTED", f"Input is valid, but this engine arrives in Phase {phase}"
    )


def require_earth_engine(
    service: EarthEngineService = Depends(get_ee_service),
) -> None:
    """For routes that need imagery; fails with 503 instead of crashing."""
    try:
        service.initialize()
    except EarthEngineError as exc:
        raise APIError(503, "EARTH_ENGINE_UNAVAILABLE", str(exc)) from None


def resolve_area(query: AreaQuery) -> tuple[Area, dict[str, Any]]:
    """Turn a validated query into an area and its description for the response."""
    if query.latitude is not None:
        point = PointArea(query.latitude, query.longitude, query.radius_km or 5.0)
        return point, {"type": "point_radius", **vars(point)}
    box = BoxArea(query.west, query.south, query.east, query.north)
    return box, {"type": "bbox", **vars(box)}
