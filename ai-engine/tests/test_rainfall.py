"""Rainfall tests. All values are invented fixtures, not Silchar observations."""
from datetime import datetime, timezone

import ee
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.satellite import check_silchar_rainfall
from app.satellite.earth_engine import EarthEngineError
from test_sentinel1 import connection, server  # noqa: F401  (shared fixtures)

URL = "/api/v1/rainfall/history"
QUERY = {"latitude": 24.8333, "longitude": 92.7789, "radius_km": 10,
         "start_date": "2022-06-01", "end_date": "2022-06-03"}


def reply(values):
    features = [{"properties": {"date": day, **({} if mm is None else {"rainfall_mm": mm})}}
                for day, mm in values.items()]
    latest = datetime(2026, 11, 30, tzinfo=timezone.utc).timestamp() * 1000
    return {"days": {"features": features}, "latest": latest}


FULL = reply({"2022-06-01": 10.0, "2022-06-02": 0.0, "2022-06-03": 25.5})


def get(**changes):
    return TestClient(app).get(URL, params={**QUERY, **changes})


def test_complete_period(server, connection):
    server.response = FULL
    data = get().json()["data"]
    period = data["period"]
    assert period["status"] == "complete" and period["total_mm"] == 35.5
    assert period["max_daily_mm"] == 25.5
    assert data["daily"][1] == {"date": "2022-06-02", "rainfall_mm": 0.0, "status": "available"}
    assert data["dataset"]["latest_available_date"] == "2026-11-30"
    assert data["units"]["rainfall"] == "mm" and data["warning"] is None
    for expected in ("UCSB-CHC/CHIRPS/V3/DAILY_RNL", "precipitation", "2022-06-04"):
        assert expected in server.requests[0]


def test_missing_days_are_not_zero(server, connection):
    server.response = reply({"2022-06-01": 10.0, "2022-06-02": None})
    data = get().json()["data"]
    assert data["period"]["status"] == "partial" and data["period"]["total_mm"] is None
    assert data["period"]["observed_days_total_mm"] == 10.0
    assert data["period"]["missing_days"] == 2
    assert [d["status"] for d in data["daily"]] == ["available", "no_valid_pixels", "no_image"]


@pytest.mark.parametrize("response", [{}, reply({}), reply({"2022-06-01": -9999})])
def test_unavailable(server, connection, response):
    server.response = response
    period = get().json()["data"]["period"]
    assert period["status"] == "unavailable"
    assert period["total_mm"] is None and period["observed_days_total_mm"] is None


def test_monthly_aggregation(server, connection):
    server.response = reply({"2022-05-31": 4.0, "2022-06-01": 6.0})
    data = get(start_date="2022-05-31", end_date="2022-06-02", aggregation="monthly").json()["data"]
    may, june = data["monthly"]
    assert may["month"] == "2022-05" and may["total_mm"] == 4.0
    assert june["status"] == "partial" and june["total_mm"] is None
    assert "daily" not in data


def test_satellite_product(server, connection):
    get(product="sat")
    assert "DAILY_SAT" in server.requests[0]


def test_outside_coverage(server, connection):
    assert "coverage" in get(latitude=70, longitude=20).json()["data"]["warning"]


@pytest.mark.parametrize("changes", [
    {"latitude": 91}, {"start_date": "2022-06-04"}, {"end_date": "2999-01-01"},
    {"start_date": "1980-12-31", "end_date": "1981-01-02"}, {"start_date": "2020-01-01"},
    {"start_date": "2022-02-30"}, {"product": "v2"}, {"aggregation": "hourly"}, {"west": 92},
])
def test_invalid_input(server, connection, changes):
    assert get(**changes).status_code == 422
    assert not server.requests


def test_authentication_failure(server, connection):
    connection.initialize.side_effect = EarthEngineError("AUTH_FAILED")
    assert get().status_code == 503 and not server.requests


def test_earth_engine_error(server, connection, caplog):
    server.error = ee.EEException("internal SENTINEL")
    response = get()
    assert response.status_code == 502
    assert response.json()["error"]["code"] == "EARTH_ENGINE_ERROR"
    assert "SENTINEL" not in response.text + caplog.text


def test_silchar_script(server, connection, monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(check_silchar_rainfall, "get_ee_service", lambda: connection)
    monkeypatch.setattr(check_silchar_rainfall, "OUTPUT", tmp_path / "rain.json")
    assert check_silchar_rainfall.main() == 0
    assert len(server.requests) == 6 and "status=unavailable" in capsys.readouterr().out
