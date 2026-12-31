"""Sentinel-2 and Landsat tests. Every image record here is an invented fixture."""
from datetime import datetime, timezone

import ee
import pytest

from app.satellite import landsat, sentinel2
from app.satellite.earth_engine import EarthEngineError
from test_sentinel1 import connection, get, server  # noqa: F401  (shared fixtures)

OPTICAL = ["sentinel2", "landsat"]
FOOTPRINT = {"type": "LinearRing", "coordinates": [[92, 24], [93, 24], [93, 25], [92, 25]]}


def image(band_sizes, date=(2022, 3, 5), **props):
    return {
        "id": "FAKE/IMAGE",
        "bands": [{"id": name, "crs": "EPSG:32646", "crs_transform": [size, 0, 0, 0, -size, 0]}
                  for name, size in band_sizes.items()],
        "properties": {
            "system:time_start": datetime(*date, 4, tzinfo=timezone.utc).timestamp() * 1000,
            "aoi_coverage_percent": 80.04, "system:footprint": FOOTPRINT, **props,
        },
    }


S2 = image({"B3": 10, "B11": 20}, CLOUDY_PIXEL_PERCENTAGE=12.345, SPACECRAFT_NAME="Sentinel-2B",
           MGRS_TILE="46RDN", PRODUCT_ID="FAKE_PRODUCT")
L8 = image({"SR_B3": 30, "ST_B10": 30, "QA_PIXEL": 30}, SPACECRAFT_ID="LANDSAT_8",
           CLOUD_COVER=40.0, CLOUD_COVER_LAND=-1, WRS_PATH=136, WRS_ROW=43,
           PROCESSING_LEVEL="L2SP", dataset_id="LANDSAT/LC08/C02/T1_L2")


def test_sentinel2_retrieval(server, connection):
    server.response = {"total": 1, "images": [S2]}
    data = get(source="sentinel2").json()["data"]
    assert data["datasets"] == [sentinel2.COLLECTION] and data["image_count"] == 1
    assert data["acquisition_dates"] == ["2022-03-05"] and data["platforms"] == {"Sentinel-2B": 1}
    assert data["pixel_sizes_meters"] == [10, 20]
    assert data["max_single_image_coverage_percent"] == 80.0
    first = data["images"][0]
    assert first["scene_cloud_percent"] == 12.35 and first["tile_id"] == "46RDN"
    assert first["band_pixel_size_meters"] == {"B3": 10, "B11": 20}
    assert first["footprint_bbox"] == [92, 24, 93, 25]
    assert sentinel2.COLLECTION in server.requests[0]
    assert "CLOUDY_PIXEL_PERCENTAGE" not in server.requests[0]


def test_landsat_retrieval(server, connection):
    server.response = {"total": 1, "images": [L8]}
    data = get(source="landsat").json()["data"]
    first = data["images"][0]
    assert first["platform"] == "Landsat 8" and first["wrs_path"] == 136
    assert first["dataset_id"] == "LANDSAT/LC08/C02/T1_L2"
    assert first["surface_reflectance_bands"] == ["SR_B3"]
    assert first["scene_cloud_percent"] == 40.0 and first["land_cloud_percent"] is None
    assert first["scan_line_gaps"] is False
    assert data["surface_reflectance"]["offset"] == -0.2
    for dataset_id in landsat.COLLECTIONS:
        assert dataset_id in server.requests[0]


@pytest.mark.parametrize("source,prop", [("sentinel2", "CLOUDY_PIXEL_PERCENTAGE"), ("landsat", "CLOUD_COVER")])
def test_cloud_filter_runs_on_server(server, connection, source, prop):
    data = get(source=source, max_cloud_percent=25).json()["data"]
    assert data["max_cloud_percent"] == 25 and prop in server.requests[0]


@pytest.mark.parametrize("source", OPTICAL)
def test_no_imagery(server, connection, source):
    data = get(source=source).json()["data"]
    assert data["available"] is False and data["images"] == []
    assert data["max_single_image_coverage_percent"] is None and data["pixel_sizes_meters"] == []


@pytest.mark.parametrize("parser", [sentinel2.parse_image, landsat.parse_image])
def test_missing_metadata_stays_null(parser):
    parsed = parser({"bands": [{"id": "B1"}]})
    for key in ("acquisition_time", "platform", "scene_cloud_percent",
                "aoi_coverage_percent", "footprint_bbox"):
        assert parsed[key] is None
    assert parsed["band_pixel_size_meters"] == {"B1": None}


@pytest.mark.parametrize("year,expected", [(2002, False), (2010, True)])
def test_landsat7_gap_flag(year, expected):
    record = image({"SR_B1": 30}, date=(year, 1, 1), SPACECRAFT_ID="LANDSAT_7")
    assert landsat.parse_image(record)["scan_line_gaps"] is expected


def test_historical_dates(server, connection):
    response = get(source="landsat", start_date="1990-01-01", end_date="1990-12-31")
    assert response.status_code == 200 and "1991-01-01" in server.requests[0]


@pytest.mark.parametrize("changes", [
    {"source": "sentinel2", "orbit_pass": "ascending"},
    {"source": "landsat", "orbit_pass": "descending"},
    {"source": "sentinel1", "max_cloud_percent": 10},
    {"source": "sentinel2", "max_cloud_percent": 101},
    {"source": "landsat", "max_cloud_percent": -1},
    {"source": "modis"},
    {"source": "sentinel2", "latitude": 95},
    {"source": "landsat", "start_date": "2022-07-02"},
])
def test_invalid_input(server, connection, changes):
    assert get(**changes).status_code == 422
    assert not server.requests


@pytest.mark.parametrize("source", OPTICAL)
def test_authentication_failure(server, connection, source):
    connection.initialize.side_effect = EarthEngineError("AUTH_FAILED")
    assert get(source=source).status_code == 503
    assert not server.requests


@pytest.mark.parametrize("source", OPTICAL)
def test_service_failure_is_safe(server, connection, source, caplog):
    server.error = ee.EEException("internal SENTINEL")
    response = get(source=source)
    assert response.status_code == 502
    assert response.json()["error"]["code"] == "EARTH_ENGINE_ERROR"
    assert "SENTINEL" not in response.text + caplog.text


@pytest.mark.parametrize("source", OPTICAL)
def test_truncation_is_reported(server, connection, source):
    server.response = {"total": 999, "images": [S2 if source == "sentinel2" else L8]}
    assert get(source=source).json()["data"]["truncated"] is True
