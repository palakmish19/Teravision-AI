"""Plumbing shared by the satellite services: areas, querying, errors, parsing."""
import logging
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from typing import Any

import ee

from app.satellite.earth_engine import MESSAGES, EarthEngineService, classify

logger = logging.getLogger(__name__)

MAX_IMAGES = 200
AREA_ERROR_M = 100


class SatelliteDataError(Exception):
    """A query failed; the message is safe to return to clients."""

    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(MESSAGES[code] if code != "UNKNOWN" else "Earth Engine query failed")


@dataclass(frozen=True)
class PointArea:
    latitude: float
    longitude: float
    radius_km: float

    def geometry(self) -> Any:
        return ee.Geometry.Point([self.longitude, self.latitude]).buffer(self.radius_km * 1000)


@dataclass(frozen=True)
class BoxArea:
    west: float
    south: float
    east: float
    north: float

    def geometry(self) -> Any:
        return ee.Geometry.Rectangle([self.west, self.south, self.east, self.north], None, False)


Area = PointArea | BoxArea


def latitude_range(area: Area) -> tuple[float, float]:
    if isinstance(area, BoxArea):
        return area.south, area.north
    reach = area.radius_km / 111.2  # km per degree of latitude
    return area.latitude - reach, area.latitude + reach


def filtered(dataset_id: str, aoi: Any, start: date, end: date) -> Any:
    """Server-side spatial and date filter; start and end are inclusive (UTC)."""
    return (
        ee.ImageCollection(dataset_id)
        .filterBounds(aoi)
        # filterDate excludes its end, so add a day
        .filterDate(start.isoformat(), (end + timedelta(days=1)).isoformat())
    )


def listing(collection: Any, aoi: Any) -> Any:
    """One server object holding the total count and the first images with AOI coverage."""
    def add_coverage(image: Any) -> Any:
        margin = ee.ErrorMargin(AREA_ERROR_M)
        overlap = image.geometry().intersection(aoi, margin).area(margin)
        return image.set("aoi_coverage_percent", overlap.divide(aoi.area(margin)).multiply(100))

    listed = collection.sort("system:time_start").limit(MAX_IMAGES).map(add_coverage)
    return ee.Dictionary({"total": collection.size(), "images": listed.toList(MAX_IMAGES)})


def run_query(earth_engine: EarthEngineService, build: Any, label: str) -> dict[str, Any]:
    """Connect, build and evaluate a query.

    Raises EarthEngineError if not connected, SatelliteDataError if the query fails.
    """
    earth_engine.initialize()
    try:
        return build().getInfo()
    except Exception as exc:
        code = classify(exc)
        if isinstance(exc, ee.EEException) and "timed out" in str(exc).lower():
            code = "NETWORK"
        logger.warning("%s query failed: %s (%s)", label, code, type(exc).__name__)
        raise SatelliteDataError(code) from None


def acquisition_time(props: dict[str, Any]) -> str | None:
    started = props.get("system:time_start")
    if started is None:
        return None
    return datetime.fromtimestamp(started / 1000, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def coverage_percent(props: dict[str, Any]) -> float | None:
    value = props.get("aoi_coverage_percent")
    return None if value is None else round(min(value, 100.0), 1)


def footprint_bbox(props: dict[str, Any]) -> list[float] | None:
    """[west, south, east, north] of the image footprint, if Earth Engine supplied it."""
    points = (props.get("system:footprint") or {}).get("coordinates") or []
    while points and isinstance(points[0][0], list):  # flatten polygon rings
        points = [p for ring in points for p in ring]
    if not points:
        return None
    lons, lats = [p[0] for p in points], [p[1] for p in points]
    return [round(v, 4) for v in (min(lons), min(lats), max(lons), max(lats))]


def pixel_sizes(image: dict[str, Any]) -> dict[str, float | None]:
    """Pixel size per band from its transform; null if not in a projected CRS."""
    sizes: dict[str, float | None] = {}
    for band in image.get("bands", []):
        transform = band.get("crs_transform")
        projected = transform and band.get("crs") not in (None, "EPSG:4326")
        sizes[band["id"]] = abs(transform[0]) if projected else None
    return sizes


def summarize(raw: dict[str, Any], images: list[dict[str, Any]]) -> dict[str, Any]:
    total = raw.get("total", len(images))
    platforms: dict[str, int] = {}
    for image in images:
        name = image["platform"] or "unknown"
        platforms[name] = platforms.get(name, 0) + 1
    return {
        "available": total > 0,
        "image_count": total,
        "returned_count": len(images),
        "truncated": total > len(images),
        "acquisition_dates": sorted({i["acquisition_time"][:10] for i in images if i["acquisition_time"]}),
        "platforms": platforms,
    }


def optical_summary(raw: dict[str, Any], images: list[dict[str, Any]]) -> dict[str, Any]:
    coverages = [i["aoi_coverage_percent"] for i in images if i["aoi_coverage_percent"] is not None]
    sizes = {s for i in images for s in i["band_pixel_size_meters"].values() if s is not None}
    return {
        **summarize(raw, images),
        "max_single_image_coverage_percent": max(coverages, default=None),
        "pixel_sizes_meters": sorted(sizes),
        "images": images,
    }
