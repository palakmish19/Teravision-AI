"""Sentinel-1 SAR array preprocessing helpers.

Sentinel-1 GRD in COPERNICUS/S1_GRD is calibrated terrain-corrected backscatter
in dB. Filtering is performed in linear power, then converted back to dB.
"""
from __future__ import annotations
import numpy as np


def db_to_linear(db: np.ndarray) -> np.ndarray:
    return np.power(10.0, np.asarray(db, dtype=np.float32) / 10.0)


def linear_to_db(power: np.ndarray) -> np.ndarray:
    power = np.asarray(power, dtype=np.float32)
    out = np.full(power.shape, np.nan, dtype=np.float32)
    valid = np.isfinite(power) & (power > 0)
    out[valid] = 10.0 * np.log10(power[valid])
    return out


def _box_mean(values: np.ndarray, size: int) -> np.ndarray:
    """NaN-aware box mean using an integral image; odd window size required."""
    pad = size // 2
    valid = np.isfinite(values)
    x = np.where(valid, values, 0.0).astype(np.float64)
    m = valid.astype(np.float64)
    def integral(a):
        p = np.pad(a, ((1, 0), (1, 0)), mode="constant")
        return p.cumsum(0).cumsum(1)
    def window_sum(a):
        ii = integral(np.pad(a, ((pad, pad), (pad, pad)), mode="reflect"))
        return ii[size:, size:] - ii[:-size, size:] - ii[size:, :-size] + ii[:-size, :-size]
    sx, count = window_sum(x), window_sum(m)
    return np.divide(sx, count, out=np.full(values.shape, np.nan), where=count > 0).astype(np.float32)


def lee_filter_db(backscatter_db: np.ndarray, window_size: int = 5) -> np.ndarray:
    """Apply a basic local-statistics Lee filter in linear power space.

    This is a pragmatic single-look local filter, not a terrain/edge model.
    Input and output are dB; invalid pixels remain NaN.
    """
    if window_size < 3 or window_size % 2 == 0:
        raise ValueError("window_size must be an odd integer >= 3")
    db = np.asarray(backscatter_db, dtype=np.float32)
    if db.ndim != 2:
        raise ValueError("SAR input must be a 2-D array")
    power = db_to_linear(db)
    mean = _box_mean(power, window_size)
    mean_sq = _box_mean(power * power, window_size)
    variance = np.maximum(mean_sq - mean * mean, 0.0)
    # Estimate speckle noise variance from the AOI-wide mean local variance.
    # This is a practical approximation; homogeneous-region calibration is preferable.
    finite_variance = variance[np.isfinite(variance)]
    noise_var = float(np.mean(finite_variance)) if finite_variance.size else 0.0
    weight = np.divide(np.maximum(variance - noise_var, 0.0), variance,
                       out=np.zeros_like(variance), where=variance > 1e-12)
    filtered = mean + weight * (power - mean)
    filtered[~np.isfinite(db)] = np.nan
    return linear_to_db(filtered)


def preprocess_polarisation(backscatter_db: np.ndarray, window_size: int = 5) -> dict:
    values = np.asarray(backscatter_db, dtype=np.float32)
    valid = np.isfinite(values)
    return {
        "backscatter_db": lee_filter_db(values, window_size),
        "valid_mask": valid,
        "method": "Lee local-statistics filter in linear power space",
        "window_size": window_size,
        "input_units": "dB",
        "output_units": "dB",
    }
