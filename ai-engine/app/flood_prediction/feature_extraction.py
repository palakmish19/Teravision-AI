"""Small, explicit feature summaries for rainfall and terrain evidence."""
from __future__ import annotations
import math


def rainfall_features(daily_values: list[float | None]) -> dict:
    """Summarise trailing 3/7/30-day totals; incomplete windows remain unknown."""
    values = list(daily_values)
    result = {}
    for window in (3, 7, 30):
        sample = values[-window:]
        complete = len(sample) == window and all(v is not None and math.isfinite(float(v)) for v in sample)
        result[f"rainfall_{window}d_mm"] = round(sum(float(v) for v in sample), 2) if complete else None
        result[f"rainfall_{window}d_status"] = "complete" if complete else "incomplete_or_missing"
    return result


def terrain_features(elevation_m: dict | None, slope_degrees: dict | None) -> dict:
    elevation_m, slope_degrees = elevation_m or {}, slope_degrees or {}
    return {
        "mean_elevation_m": elevation_m.get("mean"),
        "min_elevation_m": elevation_m.get("min"),
        "mean_slope_degrees": slope_degrees.get("mean"),
        "terrain_available": elevation_m.get("mean") is not None and slope_degrees.get("mean") is not None,
    }
