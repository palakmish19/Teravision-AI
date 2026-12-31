from fastapi import APIRouter, Depends
from fastapi.exceptions import RequestValidationError
from pydantic import ValidationError

from app.api.deps import resolve_area
from app.api.errors import APIError
from app.integration.schemas import AreaQuery, Envelope
from app.satellite.common import SatelliteDataError
from app.satellite.earth_engine import EarthEngineError, EarthEngineService, get_ee_service
from app.satellite.srtm import TerrainService

router = APIRouter(prefix="/terrain", tags=["terrain"])


@router.get("/summary", response_model=Envelope[dict])
def summary(
    latitude: float | None = None,
    longitude: float | None = None,
    radius_km: float | None = None,
    west: float | None = None,
    south: float | None = None,
    east: float | None = None,
    north: float | None = None,
    earth_engine: EarthEngineService = Depends(get_ee_service),
) -> Envelope[dict]:
    """Search by latitude/longitude/radius_km or by west/south/east/north."""
    try:
        query = AreaQuery(latitude=latitude, longitude=longitude, radius_km=radius_km,
                          west=west, south=south, east=east, north=north)
    except ValidationError as exc:
        raise RequestValidationError(exc.errors()) from exc
    area, aoi = resolve_area(query)
    try:
        result = TerrainService(earth_engine).summarize(area)
    except EarthEngineError as exc:
        raise APIError(503, "EARTH_ENGINE_UNAVAILABLE", str(exc)) from None
    except SatelliteDataError as exc:
        raise APIError(502, "EARTH_ENGINE_ERROR", str(exc)) from None
    return Envelope[dict](success=True, data={"aoi": aoi, **result})
