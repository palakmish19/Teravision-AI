from fastapi import APIRouter

from app.api.deps import not_implemented
from app.integration.schemas import RoadRequest

router = APIRouter(prefix="/roads", tags=["roads"])


@router.post("/analyze")
def analyze(request: RoadRequest) -> None:
    raise not_implemented(5)
