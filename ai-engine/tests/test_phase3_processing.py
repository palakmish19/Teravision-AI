"""Pure NumPy tests for Phase 3 processing; no Earth Engine credentials required."""
import numpy as np
import pytest

from app.preprocessing.indices import ndvi, ndwi, mndwi, index_summary
from app.preprocessing.image_processing import (
    mask_sentinel2_scl, mask_sentinel2_qa60, mask_landsat_qa_pixel,
    scale_sentinel2_reflectance, scale_landsat_c2_l2_reflectance,
)
from app.preprocessing.sar_processing import db_to_linear, linear_to_db, lee_filter_db
from app.preprocessing.normalization import standardize_optical_bands
from app.flood_detection.change_detection import classify_flood_change
from app.flood_detection.detection import summarize_flood_classes
from app.flood_prediction.feature_extraction import rainfall_features
from app.flood_prediction.risk_scoring import estimate_risk


def test_spectral_indices_known_values_and_zero_denominator():
    a = np.array([[0.8, 0.0], [0.2, np.nan]], dtype=np.float32)
    b = np.array([[0.2, 0.0], [0.2, 0.1]], dtype=np.float32)
    assert ndvi(a, b)[0, 0] == pytest.approx(0.6)
    assert ndwi(b, a)[0, 0] == pytest.approx(-0.6)
    assert mndwi(np.array([[0.4]]), np.array([[0.1]]))[0, 0] == pytest.approx(0.6)
    assert np.isnan(ndvi(a, b)[0, 1])


def test_index_summary_reports_missing_pixels():
    result = index_summary(np.array([[0.2, np.nan], [0.4, 0.6]]))
    assert result["valid_pixel_count"] == 3
    assert result["valid_pixel_percent"] == 75.0
    assert result["mean"] == pytest.approx(0.4)


def test_optical_qa_masks():
    assert mask_sentinel2_scl(np.array([[4, 3, 7, 11]])).tolist() == [[True, False, False, False]]
    assert mask_sentinel2_qa60(np.array([[0, 1 << 10, 1 << 11]])).tolist() == [[True, False, False]]
    assert mask_landsat_qa_pixel(np.array([[0, 1 << 3, 1 << 5]])).tolist() == [[True, False, False]]


def test_reflectance_scaling():
    assert scale_sentinel2_reflectance(np.array([10000]))[0] == pytest.approx(1.0)
    assert scale_landsat_c2_l2_reflectance(np.array([10000]))[0] == pytest.approx(0.075)


def test_sar_db_roundtrip_and_filter():
    db = np.full((9, 9), -12.0, dtype=np.float32)
    assert linear_to_db(db_to_linear(db))[0, 0] == pytest.approx(-12.0)
    noisy = db.copy(); noisy[4, 4] = -2.0
    filtered = lee_filter_db(noisy, 5)
    assert filtered.shape == noisy.shape
    assert np.isfinite(filtered).all()
    assert filtered[4, 4] < noisy[4, 4]
    with pytest.raises(ValueError):
        lee_filter_db(db, 4)


def test_flood_classification_preserves_unknown_and_historical_water():
    pre = np.full((2, 2), -10.0)
    event = np.array([[-15.0, -10.0], [-10.0, np.nan]])
    mndwi = np.array([[0.3, -0.2], [-0.2, np.nan]])
    jrc = np.array([[0.0, 95.0], [0.0, np.nan]])
    classes = classify_flood_change(pre, event, mndwi, None, jrc)
    assert classes[0, 0] == 3  # potential new floodwater
    assert classes[0, 1] == 2  # historical/permanent water
    assert classes[1, 0] == 1  # observed non-water
    assert classes[1, 1] == 0  # missing baseline/observation remains unknown


def test_flood_area_statistics():
    classes = np.array([[3, 2], [1, 0]], dtype=np.uint8)
    result = summarize_flood_classes(classes, 10_000)
    assert result["flood_affected_area_km2"] == pytest.approx(0.01)
    assert result["flood_affected_percent"] == pytest.approx(33.33)
    assert result["valid_pixel_percent"] == 75.0


def test_rainfall_features_require_complete_windows():
    assert rainfall_features([1.0, 2.0, 3.0])["rainfall_3d_mm"] == 6.0
    assert rainfall_features([1.0, None, 3.0])["rainfall_3d_mm"] is None
    assert rainfall_features([1.0, 2.0, 3.0])["rainfall_7d_status"] == "incomplete_or_missing"


def test_risk_score_unknown_and_explainable():
    assert estimate_risk({})["category"] == "Unknown"
    result = estimate_risk({"rainfall_7d_mm": 100, "mean_slope_degrees": 3, "min_elevation_m": 20,
                            "mean_elevation_m": 30}, 10)
    assert result["category"] in {"Low", "Moderate", "High", "Very High"}
    assert "rainfall_7d" in result["components"]
    assert result["method"] == "rule_based_v1"


def test_optical_band_standardization():
    bands = {"B2": np.ones((2, 2)), "B3": np.ones((2, 2)), "B4": np.ones((2, 2)),
             "B8": np.ones((2, 2)), "B11": np.ones((2, 2)), "B12": np.ones((2, 2))}
    result = standardize_optical_bands(bands, "sentinel2")
    assert set(result) == {"blue", "green", "red", "nir", "swir1", "swir2"}
    with pytest.raises(ValueError):
        standardize_optical_bands({"B3": np.ones((2, 2))}, "sentinel2")
