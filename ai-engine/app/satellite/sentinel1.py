"""Sentinel-1 GRD metadata retrieval. No pixel processing happens here.

Platforms are read from each image, never assumed. COPERNICUS/S1_GRD values are
already calibrated, terrain-corrected backscatter in dB.
"""
from collections import Counter
from datetime import date
from typing import Any

import ee

from app.satellite import common
from app.satellite.common import Area, BoxArea, PointArea, SatelliteDataError
from app.satellite.earth_engine import EarthEngineService

__all__ = ["BoxArea", "PointArea", "SatelliteDataError", "Sentinel1Service", "parse_image"]

COLLECTION = "COPERNICUS/S1_GRD"
INSTRUMENT_MODE = "IW"  # the standard mode over land


def parse_image(image: dict[str, Any]) -> dict[str, Any]:
    """Turn one Earth Engine image description into API metadata."""
    props = image.get("properties", {})
    image_id = image.get("id", "")
    name = image_id.rsplit("/", 1)[-1]
    number = props.get("platform_number")
    if not number and name.startswith("S1"):
        number = name.split("_")[0][2:]
    return {
        "id": image_id,
        "acquisition_time": common.acquisition_time(props),
        "platform": f"Sentinel-1{number}" if number else None,
        "orbit_pass": props.get("orbitProperties_pass"),
        "relative_orbit": props.get("relativeOrbitNumber_start"),
        "orbit_number": props.get("orbitNumber_start"),
        "instrument_mode": props.get("instrumentMode"),
        "polarisations": props.get("transmitterReceiverPolarisation") or [],
        "bands": [band["id"] for band in image.get("bands", [])],
        "resolution_meters": props.get("resolution_meters"),
        "aoi_coverage_percent": common.coverage_percent(props),
    }


class Sentinel1Service:
    def __init__(self, earth_engine: EarthEngineService) -> None:
        self._earth_engine = earth_engine

    def search(
        self, area: Area, start: date, end: date, orbit_pass: str | None = None
    ) -> dict[str, Any]:
        """List acquisitions intersecting the area; start and end are inclusive (UTC)."""
        def build() -> Any:
            aoi = area.geometry()
            collection = common.filtered(COLLECTION, aoi, start, end).filter(
                ee.Filter.eq("instrumentMode", INSTRUMENT_MODE))
            if orbit_pass:
                collection = collection.filter(ee.Filter.eq("orbitProperties_pass", orbit_pass))
            return common.listing(collection, aoi)

        raw = common.run_query(self._earth_engine, build, "Sentinel-1")
        images = [parse_image(item) for item in raw.get("images", [])]
        orbits = Counter((i["orbit_pass"], i["relative_orbit"]) for i in images)
        return {
            "collection": COLLECTION,
            "instrument_mode": INSTRUMENT_MODE,
            "orbit_pass_filter": orbit_pass,
            **common.summarize(raw, images),
            "orbit_passes": dict(Counter(i["orbit_pass"] or "unknown" for i in images)),
            "relative_orbits": [
                {"orbit_pass": p, "relative_orbit": o, "image_count": n}
                for (p, o), n in orbits.items()
            ],
            "images": images,
        }
