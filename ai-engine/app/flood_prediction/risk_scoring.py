"""Transparent baseline flood-risk score. This is not a trained ML model."""
from __future__ import annotations


def estimate_risk(features: dict, flood_affected_percent: float | None = None) -> dict:
    """Score only available evidence; return UNKNOWN when no useful evidence exists."""
    components = {}
    # Rainfall bands are deliberately configurable/transparent prototype defaults.
    rain = features.get("rainfall_7d_mm")
    if rain is not None:
        components["rainfall_7d"] = min(35.0, max(0.0, float(rain) / 5.0))
    slope = features.get("mean_slope_degrees")
    if slope is not None:
        components["terrain_slope"] = max(0.0, min(20.0, (15.0 - float(slope)) * 1.2))
    elevation = features.get("min_elevation_m")
    mean_elevation = features.get("mean_elevation_m")
    if elevation is not None and mean_elevation is not None:
        relief = max(0.0, float(mean_elevation) - float(elevation))
        components["low_lying_terrain"] = min(15.0, relief / 2.0)
    if flood_affected_percent is not None:
        components["observed_flood_extent"] = min(30.0, max(0.0, float(flood_affected_percent) * 1.5))
    if not components:
        return {"score": None, "category": "Unknown", "method": "rule_based_v1", "components": {},
                "warning": "Insufficient observed rainfall, terrain or flood evidence."}
    score = round(min(100.0, sum(components.values())), 1)
    category = "Low" if score < 20 else "Moderate" if score < 40 else "High" if score < 65 else "Very High"
    return {"score": score, "category": category, "method": "rule_based_v1", "components": components,
            "warning": "Prototype heuristic, not a calibrated forecast or trained ML model."}
