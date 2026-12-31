"""Optical QA masking and reflectance scaling helpers for Sentinel-2/Landsat."""
from __future__ import annotations
import numpy as np


def mask_sentinel2_scl(scl: np.ndarray) -> np.ndarray:
    """Valid pixels from Sentinel-2 L2A SCL; reject no-data, shadows, clouds, cirrus, snow."""
    scl = np.asarray(scl)
    return np.isin(scl, [4, 5, 6])  # vegetation, bare soil, water; reject unclassified/cloud classes


def mask_sentinel2_qa60(qa60: np.ndarray) -> np.ndarray:
    qa = np.asarray(qa60, dtype=np.uint16)
    cloud = ((qa & (1 << 10)) != 0) | ((qa & (1 << 11)) != 0)
    return ~cloud


def mask_landsat_qa_pixel(qa_pixel: np.ndarray) -> np.ndarray:
    """Mask fill, dilated cloud, cirrus, cloud, cloud shadow and snow bits."""
    qa = np.asarray(qa_pixel, dtype=np.uint16)
    bad_bits = (1 << 0) | (1 << 1) | (1 << 2) | (1 << 3) | (1 << 4) | (1 << 5)
    return (qa & bad_bits) == 0


def scale_sentinel2_reflectance(dn: np.ndarray) -> np.ndarray:
    """Sentinel-2 harmonized L2A reflectance scale factor 0.0001."""
    arr = np.asarray(dn, dtype=np.float32) * 0.0001
    return np.where(arr >= 0, arr, np.nan)


def scale_landsat_c2_l2_reflectance(dn: np.ndarray) -> np.ndarray:
    """USGS Landsat Collection 2 Level-2 SR: DN * 0.0000275 - 0.2."""
    arr = np.asarray(dn, dtype=np.float32) * 0.0000275 - 0.2
    return np.where(arr >= 0, arr, np.nan)


def apply_mask(values: np.ndarray, valid_mask: np.ndarray) -> np.ndarray:
    values, valid_mask = np.asarray(values, dtype=np.float32), np.asarray(valid_mask, dtype=bool)
    if values.shape != valid_mask.shape:
        raise ValueError("mask and image must have identical shapes")
    return np.where(valid_mask & np.isfinite(values), values, np.nan)
