"""Sentinel-2 Level-2A surface reflectance metadata. No pixel processing."""
from datetime import date
from typing import Any

import ee

from app.satellite import common
from app.satellite.earth_engine import EarthEngineService

COLLECTION = "COPERNICUS/S2_SR_HARMONIZED"
CLOUD_PROPERTY = "CLOUDY_PIXEL_PERCENTAGE"


def parse_image(image: dict[str, Any]) -> dict[str, Any]:
    props = image.get("properties", {})
    cloud = props.get(CLOUD_PROPERTY)
    return {
        "id": image.get("id"),
        "dataset_id": COLLECTION,
        "product_id": props.get("PRODUCT_ID"),
        "acquisition_time": common.acquisition_time(props),
        "platform": props.get("SPACECRAFT_NAME"),
        "tile_id": props.get("MGRS_TILE"),
        "processing_baseline": props.get("PROCESSING_BASELINE"),
        "scene_cloud_percent": None if cloud is None else round(cloud, 2),
        "bands": [band["id"] for band in image.get("bands", [])],
        "band_pixel_size_meters": common.pixel_sizes(image),
        "aoi_coverage_percent": common.coverage_percent(props),
        "footprint_bbox": common.footprint_bbox(props),
    }


class Sentinel2Service:
    def __init__(self, earth_engine: EarthEngineService) -> None:
        self._earth_engine = earth_engine

    def search(
        self, area: common.Area, start: date, end: date, max_cloud_percent: float | None = None
    ) -> dict[str, Any]:
        def build() -> Any:
            aoi = area.geometry()
            collection = common.filtered(COLLECTION, aoi, start, end)
            if max_cloud_percent is not None:
                collection = collection.filter(ee.Filter.lte(CLOUD_PROPERTY, max_cloud_percent))
            return common.listing(collection, aoi)

        raw = common.run_query(self._earth_engine, build, "Sentinel-2")
        images = [parse_image(item) for item in raw.get("images", [])]
        return {
            "datasets": [COLLECTION],
            "max_cloud_percent": max_cloud_percent,
            "cloud_scope": "whole tile, not the requested area",
            "surface_reflectance": {
                "level": "L2A", "band_prefix": "B", "scale": 0.0001, "offset": 0.0,
                "source": "Earth Engine catalogue constants, not per-image metadata",
            },
            **common.optical_summary(raw, images),
        }
