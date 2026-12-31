"""Evidence-based flood-change classification on aligned raster arrays."""
from __future__ import annotations
import numpy as np

UNKNOWN, NON_WATER, HISTORICAL_WATER, POTENTIAL_FLOOD = 0, 1, 2, 3
CLASS_NAMES = {UNKNOWN: "unknown", NON_WATER: "non_water", HISTORICAL_WATER: "historical_water", POTENTIAL_FLOOD: "potential_floodwater"}


def classify_flood_change(
    pre_sar_db: np.ndarray | None = None,
    event_sar_db: np.ndarray | None = None,
    event_mndwi: np.ndarray | None = None,
    event_ndwi: np.ndarray | None = None,
    historical_occurrence: np.ndarray | None = None,
    *, sar_drop_db: float = -3.0, water_index_threshold: float = 0.1,
    permanent_occurrence_percent: float = 90.0,
) -> np.ndarray:
    """Return uint8 classes: 0 unknown, 1 non-water, 2 historical, 3 potential flood.

    Inputs must already be aligned to the same grid. A pixel is unknown unless
    at least one usable current water observation and a historical baseline exist.
    """
    arrays = [x for x in (pre_sar_db, event_sar_db, event_mndwi, event_ndwi, historical_occurrence) if x is not None]
    if not arrays:
        raise ValueError("at least one observation array is required")
    shape = np.asarray(arrays[0]).shape
    if len(shape) != 2 or any(np.asarray(x).shape != shape for x in arrays):
        raise ValueError("all observation arrays must be aligned 2-D arrays")
    sar_valid = pre_sar_db is not None and event_sar_db is not None
    optical_valid = event_mndwi is not None or event_ndwi is not None
    if sar_valid:
        pre, event = np.asarray(pre_sar_db), np.asarray(event_sar_db)
        sar_valid_mask = np.isfinite(pre) & np.isfinite(event)
        sar_water = (event - pre) <= sar_drop_db
    else:
        sar_valid_mask = np.zeros(shape, dtype=bool); sar_water = np.zeros(shape, dtype=bool)
    if optical_valid:
        optical_masks = []
        for index in (event_mndwi, event_ndwi):
            if index is not None:
                index = np.asarray(index)
                optical_masks.append(np.isfinite(index) & (index > water_index_threshold))
        optical_valid_mask = np.logical_or.reduce([np.isfinite(np.asarray(x)) for x in (event_mndwi, event_ndwi) if x is not None])
        optical_water = np.logical_or.reduce(optical_masks)
    else:
        optical_valid_mask = np.zeros(shape, dtype=bool); optical_water = np.zeros(shape, dtype=bool)
    current_valid = sar_valid_mask | optical_valid_mask
    current_water = (sar_water & sar_valid_mask) | (optical_water & optical_valid_mask)
    if historical_occurrence is None:
        baseline_valid = np.zeros(shape, dtype=bool)
        historical = np.zeros(shape, dtype=bool)
    else:
        occurrence = np.asarray(historical_occurrence, dtype=np.float32)
        baseline_valid = np.isfinite(occurrence)
        historical = baseline_valid & (occurrence >= permanent_occurrence_percent)
    out = np.full(shape, UNKNOWN, dtype=np.uint8)
    valid = current_valid & baseline_valid
    out[valid & ~current_water & ~historical] = NON_WATER
    out[valid & historical] = HISTORICAL_WATER
    out[valid & current_water & ~historical] = POTENTIAL_FLOOD
    return out
