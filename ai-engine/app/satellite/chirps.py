"""CHIRPS v3 daily rainfall, averaged over an area.

These are gridded estimates blending satellite and station data, not gauge
readings. Daily values are 5-day totals split into days, so multi-day totals are
more reliable than any single day.
"""
from datetime import date, timedelta
from typing import Any

import ee

from app.satellite import common
from app.satellite.earth_engine import EarthEngineService

PRODUCTS = {
    "rnl": ("UCSB-CHC/CHIRPS/V3/DAILY_RNL", "ERA5 reanalysis"),
    "sat": ("UCSB-CHC/CHIRPS/V3/DAILY_SAT", "NASA IMERG Late V07"),
}
BAND = "precipitation"
LATITUDE_LIMIT = 60.0
MAX_PIXELS = 1e7


def _period(days: list[dict[str, Any]]) -> dict[str, Any]:
    """Calculate period totals without treating missing days as zero."""
    values = [d["rainfall_mm"] for d in days if d["rainfall_mm"] is not None]
    complete = len(values) == len(days)
    status = "complete" if complete else "partial" if values else "unavailable"
    return {
        "status": status,
        "requested_days": len(days),
        "observed_days": len(values),
        "missing_days": len(days) - len(values),
        "total_mm": round(sum(values), 1) if complete else None,
        "observed_days_total_mm": round(sum(values), 1) if values else None,
        "max_daily_mm": round(max(values), 1) if values else None,
    }


def _daily_series(raw: dict[str, Any], start: date, end: date) -> list[dict[str, Any]]:
    """Expand Earth Engine date/value arrays to one record per requested day."""
    found: dict[str, float | None] = {}

    # Preferred response: parallel arrays returned by aggregate_array().
    dates = raw.get("dates") or []
    rainfall = raw.get("rainfall_mm") or []
    if dates:
        for day, value in zip(dates, rainfall):
            if day:
                found[str(day)] = None if value is None else float(value)

    # Backward-compatible parser for a FeatureCollection response.
    if not dates:
        for feature in (raw.get("days") or {}).get("features", []):
            props = feature.get("properties", {})
            day = props.get("date")
            if day:
                value = props.get("rainfall_mm")
                found[str(day)] = None if value is None else float(value)

    series = []
    for offset in range((end - start).days + 1):
        day = (start + timedelta(days=offset)).isoformat()
        value = found.get(day)
        if value is not None and value >= 0:
            series.append({"date": day, "rainfall_mm": round(value, 2), "status": "available"})
        else:
            status = "no_valid_pixels" if day in found else "no_image"
            series.append({"date": day, "rainfall_mm": None, "status": status})
    return series


class RainfallService:
    def __init__(self, earth_engine: EarthEngineService) -> None:
        self._earth_engine = earth_engine

    def history(
        self,
        area: common.Area,
        start: date,
        end: date,
        product: str = "rnl",
        aggregation: str = "daily",
    ) -> dict[str, Any]:
        dataset_id, timing = PRODUCTS[product]

        def build() -> Any:
            aoi = area.geometry()
            images = common.filtered(dataset_id, aoi, start, end).select(BAND)

            def add_area_mean(image: Any) -> Any:
                image = ee.Image(image)
                band = image.select(BAND)
                projection = band.projection()
                stats = band.reduceRegion(
                    reducer=ee.Reducer.mean(),
                    geometry=aoi,
                    crs=projection,
                    scale=projection.nominalScale(),
                    maxPixels=MAX_PIXELS,
                )
                # Return an Image with properties. ImageCollection.map() is
                # designed for image-to-image mapping; aggregate_array() then
                # retrieves the date/value properties in aligned arrays.
                return image.set({
                    "date": image.date().format("YYYY-MM-dd"),
                    "rainfall_mm": stats.get(BAND),
                })

            measured = images.map(add_area_mean)
            return ee.Dictionary({
                "dates": measured.aggregate_array("date"),
                "rainfall_mm": measured.aggregate_array("rainfall_mm"),
                "latest": ee.ImageCollection(dataset_id).aggregate_max("system:time_start"),
            })

        raw = common.run_query(self._earth_engine, build, "CHIRPS")
        series = _daily_series(raw, start, end)
        latest = common.acquisition_time({"system:time_start": raw.get("latest")})
        result = {
            "dataset": {
                "id": dataset_id,
                "name": "CHIRPS v3 daily",
                "daily_partitioning": timing,
                "resolution_degrees": 0.05,
                "licence": "Public domain (UCSB Climate Hazards Center)",
                "latest_available_date": latest[:10] if latest else None,
            },
            "units": {"rainfall": "mm", "daily_rate": "mm/day"},
            "spatial_statistic": "area mean",
            "aggregation": aggregation,
            "period": _period(series),
            "warning": None,
        }
        if aggregation == "daily":
            result["daily"] = series
        else:
            months: dict[str, list[dict[str, Any]]] = {}
            for day in series:
                months.setdefault(day["date"][:7], []).append(day)
            result["monthly"] = [
                {"month": month, **_period(month_days)}
                for month, month_days in months.items()
            ]
        south, north = common.latitude_range(area)
        if south < -LATITUDE_LIMIT or north > LATITUDE_LIMIT:
            result["warning"] = "Area extends beyond CHIRPS coverage (60°S to 60°N)"
        elif result["period"]["status"] != "complete":
            result["warning"] = "Data is missing for some requested days; no full-period total"
        return result
