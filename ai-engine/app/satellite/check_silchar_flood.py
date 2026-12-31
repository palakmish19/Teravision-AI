"""Run a live historical flood-analysis check for Silchar, Assam (June 2022).

Run: python -m app.satellite.check_silchar_flood
Requires configured and authenticated Google Earth Engine access.
"""
from __future__ import annotations
import json
from datetime import date
from pathlib import Path

from app.flood_detection.earth_engine_analysis import FloodAnalysisService
from app.flood_prediction.feature_extraction import rainfall_features, terrain_features
from app.flood_prediction.risk_scoring import estimate_risk
from app.satellite.common import BoxArea
from app.satellite.chirps import RainfallService
from app.satellite.earth_engine import get_ee_service
from app.satellite.srtm import TerrainService

# Approximately a 10 km radius bounding region around central Silchar.
BBOX = {"west": 92.68, "south": 24.743, "east": 92.878, "north": 24.923}


def main() -> None:
    service = get_ee_service()
    result = FloodAnalysisService(service).analyze(
        BBOX, date(2022, 2, 1), date(2022, 3, 31), date(2022, 6, 18), date(2022, 6, 30)
    )
    area = BoxArea(BBOX["west"], BBOX["south"], BBOX["east"], BBOX["north"])
    rainfall = RainfallService(service).history(area, date(2022, 6, 1), date(2022, 6, 30), "rnl", "daily")
    terrain = TerrainService(service).summarize(area)
    features = {**rainfall_features([x.get("rainfall_mm") for x in rainfall.get("daily", [])]),
                **terrain_features(terrain.get("elevation_m"), terrain.get("slope_degrees"))}
    risk = estimate_risk(features, result["flood_extent"].get("affected_percent_of_known_area"))
    report = {"location": "Silchar, Assam, India", "bbox": BBOX,
              "pre_event": {"start": "2022-02-01", "end": "2022-03-31"},
              "event_period": {"start": "2022-06-18", "end": "2022-06-30"},
              "flood_detection": result, "rainfall": rainfall, "terrain": terrain,
              "risk_estimation": risk,
              "verification": {"live_earth_engine": True,
                               "note": "Results are live EE query outputs; review scene counts and coverage before interpretation."}}
    path = Path("data/processed/silchar_flood_analysis.json")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report, indent=2, default=str), encoding="utf-8")
    print(json.dumps(report, indent=2, default=str))
    print(f"\nSaved report: {path}")


if __name__ == "__main__":
    main()
