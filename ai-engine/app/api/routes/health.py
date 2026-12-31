from fastapi import APIRouter, Depends

from app.config.settings import Settings, get_settings
from app.integration.schemas import Envelope
from app.satellite.earth_engine import EarthEngineService, get_ee_service

router = APIRouter(tags=["health"])
VERSION = "0.1.0"


@router.get("/health", response_model=Envelope[dict])
def health(
    settings: Settings = Depends(get_settings),
    earth_engine: EarthEngineService = Depends(get_ee_service),
) -> Envelope[dict]:
    """Liveness. 'configured' means a value is set, not that it was verified."""
    return Envelope[dict](
        success=True,
        data={
            "status": "ok",
            "service": "terravision-ai-engine",
            "version": VERSION,
            "credentials_configured": {
                "earth_engine": earth_engine.configured,
                "nasa_firms": bool(settings.firms_map_key),
                "opentopography": bool(settings.opentopography_api_key),
            },
            "earth_engine": earth_engine.status(),
            "capabilities": {
                "flood_detection": True,
                "flood_prediction": False,
                "road_analysis": False,
                "landslide": False,
                "terrain_summary": earth_engine.configured,
                "rainfall_history": earth_engine.configured,
                "satellite_metadata": earth_engine.configured,  # metadata search
            },
        },
    )
