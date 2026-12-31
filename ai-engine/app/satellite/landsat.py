"""Landsat Collection 2 Level 2 (Tier 1) metadata for Landsat 4, 5, 7, 8 and 9.

Band names differ between sensor generations and are reported as delivered.
"""
from datetime import date
from typing import Any

import ee

from app.satellite import common
from app.satellite.earth_engine import EarthEngineService

COLLECTIONS = tuple(
    f"LANDSAT/{sensor}/C02/T1_L2" for sensor in ("LT04", "LT05", "LE07", "LC08", "LC09")
)
SLC_FAILURE = "2003-05-31"  # Landsat 7 images after this date have stripe gaps


def cloud_value(value: float | None) -> float | None:
    """USGS uses -1 for 'not calculated'."""
    return None if value is None or value < 0 else round(value, 2)


def parse_image(image: dict[str, Any]) -> dict[str, Any]:
    props = image.get("properties", {})
    spacecraft = props.get("SPACECRAFT_ID")
    acquired = common.acquisition_time(props)
    bands = [band["id"] for band in image.get("bands", [])]
    gaps = None
    if spacecraft and acquired:
        gaps = spacecraft == "LANDSAT_7" and acquired[:10] > SLC_FAILURE
    return {
        "id": image.get("id"),
        "dataset_id": props.get("dataset_id"),
        "product_id": props.get("LANDSAT_PRODUCT_ID"),
        "acquisition_time": acquired,
        "platform": spacecraft.replace("LANDSAT_", "Landsat ") if spacecraft else None,
        "sensor": props.get("SENSOR_ID"),
        "wrs_path": props.get("WRS_PATH"),
        "wrs_row": props.get("WRS_ROW"),
        "processing_level": props.get("PROCESSING_LEVEL"),
        "collection_category": props.get("COLLECTION_CATEGORY"),
        "sun_elevation": props.get("SUN_ELEVATION"),
        "scene_cloud_percent": cloud_value(props.get("CLOUD_COVER")),
        "land_cloud_percent": cloud_value(props.get("CLOUD_COVER_LAND")),
        "bands": bands,
        "surface_reflectance_bands": [b for b in bands if b.startswith("SR_B")],
        "band_pixel_size_meters": common.pixel_sizes(image),
        "scan_line_gaps": gaps,
        "aoi_coverage_percent": common.coverage_percent(props),
        "footprint_bbox": common.footprint_bbox(props),
    }


class LandsatService:
    def __init__(self, earth_engine: EarthEngineService) -> None:
        self._earth_engine = earth_engine

    def search(
        self, area: common.Area, start: date, end: date, max_cloud_percent: float | None = None
    ) -> dict[str, Any]:
        def build() -> Any:
            aoi = area.geometry()

            def one(dataset_id: str) -> Any:
                collection = common.filtered(dataset_id, aoi, start, end)
                if max_cloud_percent is not None:
                    collection = collection.filter(ee.Filter.And(
                        ee.Filter.gte("CLOUD_COVER", 0),  # drop unknowns
                        ee.Filter.lte("CLOUD_COVER", max_cloud_percent),
                    ))
                return collection.map(lambda image: image.set("dataset_id", dataset_id))

            merged = one(COLLECTIONS[0])
            for dataset_id in COLLECTIONS[1:]:
                merged = merged.merge(one(dataset_id))
            return common.listing(merged, aoi)

        raw = common.run_query(self._earth_engine, build, "Landsat")
        images = [parse_image(item) for item in raw.get("images", [])]
        return {
            "datasets": list(COLLECTIONS),
            "max_cloud_percent": max_cloud_percent,
            "cloud_scope": "whole scene, not the requested area",
            "surface_reflectance": {
                "level": "L2", "band_prefix": "SR_B", "scale": 0.0000275, "offset": -0.2,
                "source": "USGS Collection 2 constants, not per-image metadata",
            },
            **common.optical_summary(raw, images),
        }
