from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, Query
from fastapi.exceptions import RequestValidationError
from pydantic import ValidationError

from app.api.deps import resolve_area
from app.api.errors import APIError
from app.integration.schemas import Envelope, SatelliteMetadataQuery
from app.satellite.earth_engine import EarthEngineError, EarthEngineService, get_ee_service
from app.satellite.common import SatelliteDataError
from app.satellite.landsat import LandsatService
from app.satellite.sentinel1 import Sentinel1Service
from app.satellite.sentinel2 import Sentinel2Service

router = APIRouter(prefix="/satellite", tags=["satellite"])


@router.get("/metadata", response_model=Envelope[dict])
def metadata(
    start_date: date = Query(),
    end_date: date = Query(),
    latitude: float | None = None,
    longitude: float | None = None,
    radius_km: float | None = None,
    west: float | None = None,
    south: float | None = None,
    east: float | None = None,
    north: float | None = None,
    orbit_pass: Literal["ascending", "descending"] | None = None,
    source: Literal["sentinel1", "sentinel2", "landsat"] = "sentinel1",
    max_cloud_percent: float | None = None,
    earth_engine: EarthEngineService = Depends(get_ee_service),
) -> Envelope[dict]:
    """Search by latitude/longitude/radius_km or by west/south/east/north."""
    try:
        query = SatelliteMetadataQuery(
            start_date=start_date, end_date=end_date, latitude=latitude,
            longitude=longitude, radius_km=radius_km, west=west, south=south,
            east=east, north=north, source=source, orbit_pass=orbit_pass,
            max_cloud_percent=max_cloud_percent,
        )
    except ValidationError as exc:
        raise RequestValidationError(exc.errors()) from exc
    area, aoi = resolve_area(query)
    try:
        window = (area, query.start_date, query.end_date)
        if source == "sentinel1":
            result = Sentinel1Service(earth_engine).search(
                *window, orbit_pass.upper() if orbit_pass else None)
        else:
            service = Sentinel2Service if source == "sentinel2" else LandsatService
            result = service(earth_engine).search(*window, query.max_cloud_percent)
    except EarthEngineError as exc:
        raise APIError(503, "EARTH_ENGINE_UNAVAILABLE", str(exc)) from None
    except SatelliteDataError as exc:
        raise APIError(502, "EARTH_ENGINE_ERROR", str(exc)) from None
    return Envelope[dict](success=True, data={
        "source": source,
        "aoi": aoi,
        "date_range": {"start": query.start_date.isoformat(), "end": query.end_date.isoformat()},
        **result,
    })
