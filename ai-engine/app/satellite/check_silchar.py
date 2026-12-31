"""Live Sentinel-1 availability check for Silchar: python -m app.satellite.check_silchar"""
import json
import sys
from datetime import date
from pathlib import Path
from typing import Any

from app.satellite.earth_engine import EarthEngineError, get_ee_service
from app.satellite.sentinel1 import PointArea, SatelliteDataError, Sentinel1Service

SILCHAR = PointArea(latitude=24.8333, longitude=92.7789, radius_km=10)
PERIODS = {
    "dry_baseline": (date(2022, 2, 1), date(2022, 3, 31)),
    "may_2022": (date(2022, 5, 1), date(2022, 5, 31)),  # includes a first flood wave
    "june_2022": (date(2022, 6, 1), date(2022, 6, 30)),
    "july_2022": (date(2022, 7, 1), date(2022, 7, 31)),
}
OUTPUT = Path("data/processed/silchar_sentinel1.json")


def common_orbits(results: dict[str, Any], first: str, second: str) -> list[tuple[str, int]]:
    """Orbit tracks seen in both periods; change detection should compare like with like."""
    def tracks(name: str) -> set[tuple[str, int]]:
        return {(o["orbit_pass"], o["relative_orbit"]) for o in results[name]["relative_orbits"]}
    return sorted(tracks(first) & tracks(second))


def main() -> int:
    service = Sentinel1Service(get_ee_service())
    results: dict[str, Any] = {}
    try:
        for name, (start, end) in PERIODS.items():
            result = results[name] = service.search(SILCHAR, start, end)
            print(f"\n{name}: {result['image_count']} image(s)")
            for image in result["images"]:
                print(f"  {image['acquisition_time']} {image['platform']} {image['orbit_pass']} "
                      f"orbit={image['relative_orbit']} {'/'.join(image['polarisations'])} "
                      f"coverage={image['aoi_coverage_percent']}%")
    except (EarthEngineError, SatelliteDataError) as exc:
        print(f"FAILED [{exc.code}] {exc}")
        return 1
    print("\nTracks in both dry_baseline and june_2022:",
          common_orbits(results, "dry_baseline", "june_2022") or "none")
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(json.dumps(results, indent=2))
    print(f"Saved {OUTPUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
