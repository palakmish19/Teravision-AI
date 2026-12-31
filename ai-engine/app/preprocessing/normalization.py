"""Standardise optical band names across supported satellite sensors.

This module maps existing arrays; it deliberately does not resample them. Callers
must align grids/resolutions before combining arrays from different sensors.
"""
from __future__ import annotations
import numpy as np

SENTINEL2_BANDS = {"blue": "B2", "green": "B3", "red": "B4", "nir": "B8", "swir1": "B11", "swir2": "B12"}
LANDSAT_8_9_BANDS = {"blue": "SR_B2", "green": "SR_B3", "red": "SR_B4", "nir": "SR_B5", "swir1": "SR_B6", "swir2": "SR_B7"}
LANDSAT_4_5_7_BANDS = {"blue": "SR_B1", "green": "SR_B2", "red": "SR_B3", "nir": "SR_B4", "swir1": "SR_B5", "swir2": "SR_B7"}


def standardize_optical_bands(bands: dict[str, np.ndarray], sensor: str) -> dict[str, np.ndarray]:
    """Return canonical blue/green/red/nir/swir1/swir2 arrays for a sensor.

    Supported sensor values: sentinel2, landsat8, landsat9, landsat4, landsat5,
    landsat7. Missing source bands raise ValueError instead of being fabricated.
    """
    key = sensor.lower().replace("-", "").replace("_", "")
    mapping = SENTINEL2_BANDS if key in {"sentinel2", "s2"} else (
        LANDSAT_8_9_BANDS if key in {"landsat8", "landsat9", "l8", "l9"} else
        LANDSAT_4_5_7_BANDS if key in {"landsat4", "landsat5", "landsat7", "l4", "l5", "l7"} else None
    )
    if mapping is None:
        raise ValueError(f"unsupported optical sensor: {sensor}")
    missing = [source for source in mapping.values() if source not in bands]
    if missing:
        raise ValueError(f"missing required source bands: {', '.join(missing)}")
    result = {name: np.asarray(bands[source], dtype=np.float32) for name, source in mapping.items()}
    shapes = {array.shape for array in result.values()}
    if len(shapes) != 1:
        raise ValueError("optical bands must be spatially aligned before standardization")
    return result
