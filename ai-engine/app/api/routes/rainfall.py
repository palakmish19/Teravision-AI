from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, Query
from fastapi.exceptions import RequestValidationError
from pydantic import ValidationError

from app.api.deps import resolve_area
from app.api.errors import APIError
from app.integration.schemas import Envelope, RainfallQuery
from app.satellite.chirps import RainfallService
from app.satellite.common import SatelliteDataError
from app.satellite.earth_engine import EarthEngineError, EarthEngineService, get_ee_service

router = APIRouter(prefix="/rainfall", tags=["rainfall"])


@router.get("/history", response_model=Envelope[dict])
def history(
    start_date: date = Query(),
    end_date: date = Query(),
    latitude: float | None = None,
    longitude: float | None = None,
    radius_km: float | None = None,
    west: float | None = None,
    south: float | None = None,
    east: float | None = None,
    north: float | None = None,
    product: Literal["rnl", "sat"] = "rnl",
    aggregation: Literal["daily", "monthly"] = "daily",
    earth_engine: EarthEngineService = Depends(get_ee_service),
) -> Envelope[dict]:
    try:
        query = RainfallQuery(
            start_date=start_date, end_date=end_date, latitude=latitude,
            longitude=longitude, radius_km=radius_km, west=west, south=south,
            east=east, north=north,
        )
    except ValidationError as exc:
        raise RequestValidationError(exc.errors()) from exc
    area, aoi = resolve_area(query)
    try:
        result = RainfallService(earth_engine).history(
            area, query.start_date, query.end_date, product, aggregation)
    except EarthEngineError as exc:
        raise APIError(503, "EARTH_ENGINE_UNAVAILABLE", str(exc)) from None
    except SatelliteDataError as exc:
        raise APIError(502, "EARTH_ENGINE_ERROR", str(exc)) from None
    return Envelope[dict](success=True, data={
        "aoi": aoi,
        "date_range": {"start": start_date.isoformat(), "end": end_date.isoformat()},
        **result,
    })
