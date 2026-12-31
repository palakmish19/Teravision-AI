"""Vectorised optical spectral indices. Inputs are surface reflectance arrays."""
from __future__ import annotations
import numpy as np


def _ratio(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    a, b = np.asarray(a, dtype=np.float32), np.asarray(b, dtype=np.float32)
    if a.shape != b.shape:
        raise ValueError("index bands must have identical shapes")
    denominator = a + b
    out = np.full(a.shape, np.nan, dtype=np.float32)
    valid = np.isfinite(a) & np.isfinite(b) & (np.abs(denominator) > 1e-8)
    np.divide(a - b, denominator, out=out, where=valid)
    return np.clip(out, -1.0, 1.0)


def ndvi(nir: np.ndarray, red: np.ndarray) -> np.ndarray:
    """Normalized Difference Vegetation Index: (NIR - red)/(NIR + red)."""
    return _ratio(nir, red)


def ndwi(green: np.ndarray, nir: np.ndarray) -> np.ndarray:
    """McFeeters NDWI: (green - NIR)/(green + NIR)."""
    return _ratio(green, nir)


def mndwi(green: np.ndarray, swir1: np.ndarray) -> np.ndarray:
    """Modified NDWI: (green - SWIR1)/(green + SWIR1)."""
    return _ratio(green, swir1)


def index_summary(values: np.ndarray) -> dict:
    arr = np.asarray(values, dtype=np.float32)
    valid = arr[np.isfinite(arr)]
    return {
        "valid_pixel_count": int(valid.size),
        "valid_pixel_percent": round(float(valid.size / arr.size * 100), 2) if arr.size else 0.0,
        "min": round(float(valid.min()), 4) if valid.size else None,
        "max": round(float(valid.max()), 4) if valid.size else None,
        "mean": round(float(valid.mean()), 4) if valid.size else None,
    }
