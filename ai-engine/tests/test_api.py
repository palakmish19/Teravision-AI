import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr

from app.config.settings import Settings, get_settings
from app.main import app
from app.utils.validation import bbox_area_km2

BBOX = {"west": 92.7, "south": 24.75, "east": 92.9, "north": 24.9}
PRE = {"start": "2022-05-01", "end": "2022-05-31"}
POST = {"start": "2022-06-18", "end": "2022-06-30"}
DETECT = {"bbox": BBOX, "pre_event": PRE, "post_event": POST}


@pytest.fixture
def client():
    app.dependency_overrides[get_settings] = lambda: Settings(_env_file=None, ai_engine_api_key=None)
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_health(client):
    body = client.get("/health").json()
    assert body["success"] and body["data"]["status"] == "ok"
    assert body["data"]["capabilities"]["flood_detection"] is True
    assert body["data"]["capabilities"]["flood_prediction"] is False


@pytest.mark.parametrize("path,payload", [
    ("/flood/detect", DETECT),
    ("/flood/predict", {"location": {"latitude": 30.3, "longitude": 78.0}}),
    ("/landslide/predict", {"bbox": BBOX}),
    ("/roads/analyze", {"bbox": BBOX}),
    ("/geospatial/disaster-map", {"bbox": BBOX, "date_range": POST}),
    ("/geospatial/road-map", {"bbox": BBOX}),
])
def test_valid_requests_report_not_implemented(client, path, payload):
    response = client.post(f"/api/v1{path}", json=payload)
    assert response.status_code == 501
    assert response.json()["error"]["code"] == "NOT_IMPLEMENTED"
    assert response.json()["data"] is None


@pytest.mark.parametrize("payload", [
    {},
    {**DETECT, "bbox": {**BBOX, "east": 92.0}},
    {**DETECT, "bbox": {"west": 80, "south": 20, "east": 90, "north": 30}},
    {**DETECT, "pre_event": POST},
    {**DETECT, "post_event": {"start": "2022-06-18", "end": "2999-01-01"}},
    {**DETECT, "unknown": 1},
])
def test_invalid_detect_requests(client, payload):
    response = client.post("/api/v1/flood/detect", json=payload)
    assert response.status_code == 422
    assert response.json()["error"]["details"]


def test_metadata_query_validation(client):
    query = {**BBOX, "start_date": "2022-06-01", "end_date": "2022-06-30"}
    assert client.get("/api/v1/satellite/metadata", params=query).status_code == 503  # no credentials
    bad = {**query, "south": 95}
    assert client.get("/api/v1/satellite/metadata", params=bad).status_code == 422


def test_api_key(client):
    app.dependency_overrides[get_settings] = lambda: Settings(
        _env_file=None, ai_engine_api_key=SecretStr("test-key")
    )
    send = lambda headers: client.post("/api/v1/roads/analyze", json={"bbox": BBOX}, headers=headers)
    assert send({}).status_code == 401
    assert send({"X-API-Key": "wrong"}).status_code == 401
    assert send({"X-API-Key": "test-key"}).status_code == 501


def test_unknown_route_uses_envelope(client):
    response = client.get("/nope")
    assert response.status_code == 404 and response.json()["success"] is False


def test_area_at_equator():
    assert bbox_area_km2(0, 0, 1, 1) == pytest.approx(12364, rel=0.001)
