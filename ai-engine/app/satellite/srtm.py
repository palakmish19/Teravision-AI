"""SRTM elevation and slope summaries. Static terrain from February 2000."""
from datetime import date
from typing import Any

import ee

from app.satellite import common
from app.satellite.earth_engine import EarthEngineService

DATASET = "USGS/SRTMGL1_003"
BAND = "elevation"
SOUTH_LIMIT, NORTH_LIMIT = -56.0, 60.0  # mission coverage
MAX_PIXELS = 1e7
PROVENANCE = {
    "id": DATASET,
    "name": "NASA SRTM Global 1 arc-second V003",
    "band": BAND,
    "acquired": "February 2000",
    "vertical_datum": "EGM96 geoid",
    "surface_type": "surface model (includes canopy and buildings)",
    "licence": "Public domain (NASA/USGS)",
}


def _rounded(value: float | None, digits: int) -> float | None:
    return None if value is None else round(value, digits)


def _stats(values: dict[str, Any], name: str, digits: int) -> dict[str, float | None]:
    return {key: _rounded(values.get(f"{name}_{key}"), digits) for key in ("min", "max", "mean")}


class TerrainService:
    def __init__(self, earth_engine: EarthEngineService) -> None:
        self._earth_engine = earth_engine

    def summarize(self, area: common.Area) -> dict[str, Any]:
        def build() -> Any:
            aoi = area.geometry()
            elevation = ee.Image(DATASET).select(BAND)
            projection = elevation.projection()
            scale = projection.nominalScale()
            # slope in degrees, from the elevation neighbourhood
            layers = elevation.addBands(ee.Terrain.slope(elevation))
            region = {"geometry": aoi, "crs": projection, "scale": scale, "maxPixels": MAX_PIXELS}
            reducer = ee.Reducer.mean().combine(ee.Reducer.minMax(), None, True)
            valid = elevation.mask().unmask(0, False).rename("valid")
            return ee.Dictionary({
                "stats": layers.reduceRegion(reducer=reducer, **region),
                "valid": valid.reduceRegion(reducer=ee.Reducer.mean(), **region),
                "scale": scale,
                "crs": projection.crs(),
            })

        raw = common.run_query(self._earth_engine, build, "SRTM")
        stats = raw.get("stats") or {}
        elevation_m = _stats(stats, "elevation", 1)
        fraction = (raw.get("valid") or {}).get("valid")
        south, north = common.latitude_range(area)
        warning = None
        if south < SOUTH_LIMIT or north > NORTH_LIMIT:
            warning = "Area extends beyond SRTM coverage (56°S to 60°N)"
        elif fraction is not None and fraction < 0.999:
            warning = "Some pixels have no elevation data; statistics cover valid pixels only"
        return {
            "dataset": {
                **PROVENANCE,
                "native_resolution_m": _rounded(raw.get("scale"), 2),
                "crs": raw.get("crs"),
            },
            "analysis_scale_m": _rounded(raw.get("scale"), 2),
            "available": elevation_m["mean"] is not None,
            "valid_data_percent": None if fraction is None else round(fraction * 100, 1),
            "elevation_m": elevation_m,
            "slope_degrees": _stats(stats, "slope", 2),
            "warning": warning,
        }
