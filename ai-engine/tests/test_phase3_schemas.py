"""Phase 3 API request validation tests; do not contact Earth Engine."""
import pytest
from pydantic import ValidationError
from app.integration.schemas import FloodAnalysisRequest

VALID = {
    "bbox": {"west": 92.68, "south": 24.743, "east": 92.878, "north": 24.923},
    "pre_event": {"start": "2022-05-01", "end": "2022-05-31"},
    "post_event": {"start": "2022-06-01", "end": "2022-06-30"},
}


def test_valid_flood_analysis_request():
    request = FloodAnalysisRequest.model_validate(VALID)
    assert request.post_event.start.isoformat() == "2022-06-01"


@pytest.mark.parametrize("change", [
    {"post_event": {"start": "2022-05-30", "end": "2022-06-30"}},
    {"bbox": {"west": 92.9, "south": 24.7, "east": 92.8, "north": 24.9}},
    {"unexpected": True},
    {"post_event": {"start": "2022-06-01", "end": "2022-08-01"}},
])
def test_invalid_flood_analysis_request(change):
    payload = {**VALID, **change}
    with pytest.raises(ValidationError):
        FloodAnalysisRequest.model_validate(payload)
