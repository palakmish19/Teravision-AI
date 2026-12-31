"""All Earth Engine responses here are invented fixtures, not real observations.

The query graph is built with the real client library (using its bundled
algorithm catalogue); only the server call is replaced.
"""
from datetime import datetime, timezone
from unittest.mock import MagicMock

import ee
import pytest
from ee import apitestcase
from fastapi.testclient import TestClient

from app.main import app
from app.satellite.check_silchar import common_orbits
from app.satellite.earth_engine import EarthEngineError, get_ee_service
from app.satellite.sentinel1 import parse_image

QUERY = {
    "latitude": 24.8333, "longitude": 92.7789, "radius_km": 10,
    "start_date": "2022-06-01", "end_date": "2022-06-30",
}
URL = "/api/v1/satellite/metadata"


def fake_image(platform="A", day=1, orbit="DESCENDING", bands=("VV", "VH", "angle")):
    when = datetime(2022, 6, day, 12, tzinfo=timezone.utc).timestamp() * 1000
    return {
        "type": "Image",
        "id": f"COPERNICUS/S1_GRD/S1{platform}_IW_GRDH_FAKE_{day}",
        "bands": [{"id": b} for b in bands],
        "properties": {
            "system:time_start": when, "platform_number": platform,
            "orbitProperties_pass": orbit, "relativeOrbitNumber_start": 41,
            "instrumentMode": "IW", "aoi_coverage_percent": 100.0000001,
            "transmitterReceiverPolarisation": [b for b in bands if b != "angle"],
        },
    }


class Server:
    """Stands in for Earth Engine's compute endpoint."""

    def __init__(self):
        self.response: dict = {"total": 0, "images": []}
        self.error: Exception | None = None
        self.requests: list[str] = []

    def compute(self, obj):
        self.requests.append(obj.serialize())
        if self.error:
            raise self.error
        return self.response


@pytest.fixture
def server(monkeypatch):
    harness = apitestcase.ApiTestCase()
    harness.setUp()
    fake = Server()
    monkeypatch.setattr(ee.data, "computeValue", fake.compute)
    yield fake
    harness.tearDown()


@pytest.fixture
def connection():
    connection = MagicMock()
    app.dependency_overrides[get_ee_service] = lambda: connection
    yield connection
    app.dependency_overrides.clear()


def get(**changes):
    params = {k: v for k, v in {**QUERY, **changes}.items() if v is not None}
    return TestClient(app).get(URL, params=params)


def test_successful_retrieval(server, connection):
    server.response = {"total": 2, "images": [fake_image(day=4), fake_image(day=16)]}
    data = get().json()["data"]
    assert data["available"] and data["image_count"] == 2
    assert data["acquisition_dates"] == ["2022-06-04", "2022-06-16"]
    first = data["images"][0]
    assert first["bands"] == ["VV", "VH", "angle"] and first["polarisations"] == ["VV", "VH"]
    assert first["acquisition_time"] == "2022-06-04T12:00:00Z"
    assert first["aoi_coverage_percent"] == 100.0
    request = server.requests[0]
    for expected in ("COPERNICUS/S1_GRD", "instrumentMode", "2022-07-01", "92.7789", "10000"):
        assert expected in request
    assert "orbitProperties_pass" not in request  # both directions by default


@pytest.mark.parametrize("orbit", ["ascending", "descending"])
def test_orbit_filter(server, connection, orbit):
    assert get(orbit_pass=orbit).status_code == 200
    assert orbit.upper() in server.requests[0]


def test_bbox_search(server, connection):
    params = dict(latitude=None, longitude=None, radius_km=None,
                  west=92.7, south=24.75, east=92.9, north=24.9)
    assert get(**params).json()["data"]["aoi"]["type"] == "bbox"


def test_no_imagery(server, connection):
    data = get().json()["data"]
    assert data["available"] is False and data["image_count"] == 0 and data["images"] == []


def test_truncation_is_reported(server, connection):
    server.response = {"total": 500, "images": [fake_image()]}
    assert get().json()["data"]["truncated"] is True


@pytest.mark.parametrize("changes", [
    {"latitude": 91}, {"longitude": 181}, {"longitude": None}, {"radius_km": 0},
    {"radius_km": 100}, {"latitude": "nan"}, {"west": 92.7},
    {"latitude": None, "longitude": None, "radius_km": None},
    {"start_date": "2022-07-02"}, {"start_date": "not-a-date"}, {"start_date": "2022-02-30"},
    {"end_date": "2999-01-01"}, {"start_date": "2020-01-01"},
])
def test_invalid_input(server, connection, changes):
    assert get(**changes).status_code == 422
    assert not server.requests
    connection.initialize.assert_not_called()


def test_authentication_failure(server, connection):
    connection.initialize.side_effect = EarthEngineError("AUTH_FAILED")
    response = get()
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "EARTH_ENGINE_UNAVAILABLE"
    assert not server.requests


@pytest.mark.parametrize("error", [
    ee.EEException("internal detail SENTINEL"), ConnectionError("SENTINEL")
])
def test_service_failure(server, connection, error, caplog):
    server.error = error
    response = get()
    assert response.status_code == 502
    assert response.json()["error"]["code"] == "EARTH_ENGINE_ERROR"
    assert "SENTINEL" not in response.text + caplog.text


@pytest.mark.parametrize("letter", ["A", "B", "C", "D"])
def test_platform_is_read_from_data(letter):
    assert parse_image(fake_image(letter))["platform"] == f"Sentinel-1{letter}"


def test_platform_fallbacks_and_single_polarisation():
    image = fake_image("C", bands=("VV",))
    del image["properties"]["platform_number"]
    parsed = parse_image(image)
    assert parsed["platform"] == "Sentinel-1C" and parsed["polarisations"] == ["VV"]
    assert parse_image({})["platform"] is None


def test_platform_counts(server, connection):
    server.response = {"total": 2, "images": [fake_image("C", 1), fake_image("D", 7)]}
    assert get().json()["data"]["platforms"] == {"Sentinel-1C": 1, "Sentinel-1D": 1}


def test_common_orbits():
    track = lambda p, o: {"orbit_pass": p, "relative_orbit": o}
    results = {"a": {"relative_orbits": [track("ASCENDING", 1), track("DESCENDING", 2)]},
               "b": {"relative_orbits": [track("DESCENDING", 2)]}}
    assert common_orbits(results, "a", "b") == [("DESCENDING", 2)]
