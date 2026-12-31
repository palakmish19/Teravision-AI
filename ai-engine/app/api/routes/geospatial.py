from fastapi import APIRouter

from app.api.deps import not_implemented
from app.integration.schemas import DisasterMapRequest, RoadRequest

router = APIRouter(prefix="/geospatial", tags=["geospatial"])


@router.post("/disaster-map")
def disaster_map(request: DisasterMapRequest) -> None:
    raise not_implemented(3)


@router.post("/road-map")
def road_map(request: RoadRequest) -> None:
    raise not_implemented(5)
