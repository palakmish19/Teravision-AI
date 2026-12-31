"""Terrain tests. All Earth Engine values are invented fixtures."""
import ee
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.satellite.earth_engine import EarthEngineError
from test_sentinel1 import connection, server  # noqa: F401  (shared fixtures)

URL = "/api/v1/terrain/summary"
POINT = {"latitude": 24.8333, "longitude": 92.7789, "radius_km": 10}
FULL = {
    "stats": {"elevation_min": 12, "elevation_max": 140, "elevation_mean": 31.456,
              "slope_min": 0, "slope_max": 33.333, "slope_mean": 3.14159},
    "valid": {"valid": 1.0}, "scale": 30.922, "crs": "EPSG:4326",
}


def get(params=POINT):
    return TestClient(app).get(URL, params=params)


def test_valid_request(server, connection):
    server.response = FULL
    data = get().json()["data"]
    assert data["available"] and data["warning"] is None
    assert data["elevation_m"] == {"min": 12, "max": 140, "mean": 31.5}
    assert data["slope_degrees"] == {"min": 0, "max": 33.33, "mean": 3.14}
    assert data["dataset"]["id"] == "USGS/SRTMGL1_003"
    assert data["analysis_scale_m"] == 30.92 and data["valid_data_percent"] == 100.0
    for expected in ("USGS/SRTMGL1_003", "Terrain.slope", "Image.reduceRegion", "10000"):
        assert expected in server.requests[0]


def test_bbox_request(server, connection):
    server.response = FULL
    box = {"west": 92.7, "south": 24.75, "east": 92.9, "north": 24.9}
    assert get(box).json()["data"]["aoi"]["type"] == "bbox"


@pytest.mark.parametrize("response", [{}, {"stats": {"elevation_mean": None}, "valid": {"valid": 0}}])
def test_missing_data(server, connection, response):
    server.response = response
    data = get().json()["data"]
    assert data["available"] is False
    assert set(data["elevation_m"].values()) == {None} == set(data["slope_degrees"].values())


def test_partial_data_warns(server, connection):
    server.response = {**FULL, "valid": {"valid": 0.6}}
    data = get().json()["data"]
    assert data["valid_data_percent"] == 60.0 and "no elevation data" in data["warning"]


def test_outside_coverage_warns(server, connection):
    data = get({"latitude": 70, "longitude": 20}).json()["data"]
    assert data["available"] is False and "coverage" in data["warning"]


@pytest.mark.parametrize("params", [
    {}, {"latitude": 91, "longitude": 0}, {"latitude": 0, "longitude": 181},
    {"latitude": 24}, {"latitude": "x", "longitude": 92}, {**POINT, "radius_km": 30},
    {**POINT, "west": 92}, {"west": 93, "south": 24, "east": 92, "north": 25},
])
def test_invalid_input(server, connection, params):
    assert get(params).status_code == 422
    assert not server.requests


def test_authentication_failure(server, connection):
    connection.initialize.side_effect = EarthEngineError("AUTH_FAILED")
    assert get().status_code == 503
    assert not server.requests


def test_earth_engine_error(server, connection, caplog):
    server.error = ee.EEException("internal SENTINEL")
    response = get()
    assert response.status_code == 502
    assert response.json()["error"]["code"] == "EARTH_ENGINE_ERROR"
    assert "SENTINEL" not in response.text + caplog.text
