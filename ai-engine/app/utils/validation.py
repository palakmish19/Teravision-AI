"""Geographic input validation."""
import math

EARTH_RADIUS_KM = 6371.0088


def bbox_area_km2(west: float, south: float, east: float, north: float) -> float:
    """Area of a lon/lat rectangle on a sphere."""
    band = math.sin(math.radians(north)) - math.sin(math.radians(south))
    return EARTH_RADIUS_KM**2 * band * math.radians(east - west)
