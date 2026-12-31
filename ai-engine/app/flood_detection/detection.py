"""Flood extent statistics and class summaries."""
from __future__ import annotations
import numpy as np
from app.flood_detection.change_detection import CLASS_NAMES, POTENTIAL_FLOOD, UNKNOWN


def summarize_flood_classes(classes: np.ndarray, pixel_area_m2: float | np.ndarray) -> dict:
    arr = np.asarray(classes)
    if arr.ndim != 2:
        raise ValueError("classification raster must be 2-D")
    area = np.asarray(pixel_area_m2, dtype=np.float64)
    if area.ndim == 0:
        area = np.full(arr.shape, float(area))
    if area.shape != arr.shape:
        raise ValueError("pixel area must be scalar or match classification raster")
    valid_area = np.isfinite(area) & (area > 0) & (arr != UNKNOWN)
    flooded = (arr == POTENTIAL_FLOOD) & valid_area
    total_area = float(np.sum(area[valid_area]))
    flood_area = float(np.sum(area[flooded]))
    counts = {name: int(np.count_nonzero(arr == code)) for code, name in CLASS_NAMES.items()}
    return {
        "classes": counts,
        "analysed_area_km2": round(total_area / 1_000_000, 4),
        "flood_affected_area_km2": round(flood_area / 1_000_000, 4),
        "flood_affected_percent": round(100 * flood_area / total_area, 2) if total_area else None,
        "valid_pixel_percent": round(100 * np.count_nonzero(valid_area) / arr.size, 2) if arr.size else 0.0,
        "unknown_pixel_percent": round(100 * np.count_nonzero(arr == UNKNOWN) / arr.size, 2) if arr.size else 0.0,
    }
