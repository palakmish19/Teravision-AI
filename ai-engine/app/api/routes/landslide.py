from fastapi import APIRouter

from app.api.deps import not_implemented
from app.integration.schemas import LandslideRequest

router = APIRouter(prefix="/landslide", tags=["landslide"])


@router.post("/predict")
def predict(request: LandslideRequest) -> None:
    raise not_implemented(6)
