from datetime import timedelta
from fastapi import APIRouter, Depends

from app.api.deps import not_implemented
from app.api.errors import APIError
from app.integration.schemas import Envelope, FloodAnalysisRequest, FloodDetectRequest, FloodPredictRequest
from app.satellite.common import BoxArea, SatelliteDataError
from app.satellite.earth_engine import EarthEngineError, EarthEngineService, get_ee_service
from app.flood_detection.earth_engine_analysis import FloodAnalysisService
from app.flood_prediction.feature_extraction import rainfall_features, terrain_features
from app.flood_prediction.risk_scoring import estimate_risk
from app.satellite.chirps import RainfallService
from app.satellite.srtm import TerrainService

router = APIRouter(prefix="/flood", tags=["flood"])


@router.post("/analyze", response_model=Envelope[dict])
def analyze(request: FloodAnalysisRequest,
            earth_engine: EarthEngineService = Depends(get_ee_service)) -> Envelope[dict]:
    """Compare pre-event and event-period satellite observations for potential inundation."""
    box = request.bbox
    area = BoxArea(box.west, box.south, box.east, box.north)
    try:
        flood = FloodAnalysisService(earth_engine).analyze(
            {"west": box.west, "south": box.south, "east": box.east, "north": box.north},
            request.pre_event.start, request.pre_event.end,
            request.post_event.start, request.post_event.end,
        )
        rain_start = request.post_event.end - timedelta(days=29)
        rainfall = RainfallService(earth_engine).history(
            area, rain_start, request.post_event.end, product="rnl", aggregation="daily")
        daily = rainfall.get("daily", [])
        rain_values = [item.get("rainfall_mm") for item in daily]
        rain_features = rainfall_features(rain_values)
        terrain = TerrainService(earth_engine).summarize(area)
        terrain_data = terrain_features(terrain.get("elevation_m"), terrain.get("slope_degrees"))
        features = {**rain_features, **terrain_data}
        risk = estimate_risk(features, flood["flood_extent"].get("affected_percent_of_known_area"))
    except EarthEngineError as exc:
        raise APIError(503, "EARTH_ENGINE_UNAVAILABLE", str(exc)) from None
    except SatelliteDataError as exc:
        raise APIError(502, "EARTH_ENGINE_ERROR", str(exc)) from None
    return Envelope[dict](success=True, data={
        "analysis_type": "historical_flood_extent_and_risk",
        "aoi": box.model_dump(),
        "date_ranges": {"pre_event": request.pre_event.model_dump(),
                        "event_period": request.post_event.model_dump()},
        "flood_detection": flood,
        "rainfall": rainfall,
        "terrain": terrain,
        "risk_estimation": risk,
        "limitations": [
            "This is a rule-based prototype, not a trained machine-learning model.",
            "CHIRPS area-mean rainfall does not capture the full upstream Barak catchment.",
            "The map layer is a temporary Earth Engine tile URL.",
        ],
    })


@router.post("/detect")
def detect(request: FloodDetectRequest) -> None:
    # Retained legacy route; /analyze is the implemented Phase 3 workflow.
    raise not_implemented(3)


@router.post("/predict")
def predict(request: FloodPredictRequest) -> None:
    raise not_implemented(4)
