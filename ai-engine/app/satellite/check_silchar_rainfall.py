"""Live CHIRPS v3 check for Silchar: python -m app.satellite.check_silchar_rainfall"""
import json
import sys
from datetime import date
from pathlib import Path

from app.satellite.chirps import PRODUCTS, RainfallService
from app.satellite.common import PointArea, SatelliteDataError
from app.satellite.earth_engine import EarthEngineError, get_ee_service

SILCHAR = PointArea(latitude=24.8333, longitude=92.7789, radius_km=10)
PERIODS = {
    "may_2022": (date(2022, 5, 1), date(2022, 5, 31)),
    "june_2022": (date(2022, 6, 1), date(2022, 6, 30)),
    "july_2022": (date(2022, 7, 1), date(2022, 7, 31)),
}
OUTPUT = Path("data/processed/silchar_rainfall.json")


def main() -> int:
    service = RainfallService(get_ee_service())
    results: dict[str, dict] = {}
    try:
        for product in PRODUCTS:
            for name, (start, end) in PERIODS.items():
                result = service.history(SILCHAR, start, end, product)
                results.setdefault(product, {})[name] = result
                period = result["period"]
                print(f"{product} {name}: status={period['status']} "
                      f"days={period['observed_days']}/{period['requested_days']} "
                      f"total_mm={period['total_mm']} max_daily_mm={period['max_daily_mm']}")
    except (EarthEngineError, SatelliteDataError) as exc:
        print(f"FAILED [{exc.code}] {exc}")
        return 1
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(json.dumps(results, indent=2))
    print(f"Saved {OUTPUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
