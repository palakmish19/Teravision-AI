"""Verify Earth Engine access: python -m app.satellite.check_ee"""
import sys

from app.satellite.earth_engine import EarthEngineError, get_ee_service


def main() -> int:
    service = get_ee_service()
    try:
        service.initialize()
    except EarthEngineError as exc:
        print(f"FAILED [{exc.code}] {exc} (auth_mode={service.auth_mode})")
        return 1
    print(f"OK: Earth Engine is ready (auth_mode={service.auth_mode})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
