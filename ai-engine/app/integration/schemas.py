"""Request and response contract shared with the Express backend."""
from datetime import date, datetime, timezone
from typing import Any, Generic, Literal, TypeVar

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.config.settings import get_settings
from app.utils.validation import bbox_area_km2

T = TypeVar("T")


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class Location(Strict):
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)


class BoundingBox(Strict):
    """Antimeridian-crossing boxes are not supported."""

    west: float = Field(ge=-180, le=180)
    south: float = Field(ge=-90, le=90)
    east: float = Field(ge=-180, le=180)
    north: float = Field(ge=-90, le=90)

    @model_validator(mode="after")
    def check_extent(self) -> "BoundingBox":
        if self.west >= self.east or self.south >= self.north:
            raise ValueError("require west < east and south < north")
        area = bbox_area_km2(self.west, self.south, self.east, self.north)
        limit = get_settings().max_bbox_area_km2
        if area > limit:
            raise ValueError(f"bbox area {area:.0f} km2 exceeds limit of {limit:.0f} km2")
        return self


class DateRange(Strict):
    start: date
    end: date

    @model_validator(mode="after")
    def check_order(self) -> "DateRange":
        if self.start > self.end:
            raise ValueError("start must not be after end")
        if self.end > datetime.now(timezone.utc).date():
            raise ValueError("observation dates cannot be in the future")
        return self


class FloodDetectRequest(Strict):
    bbox: BoundingBox
    pre_event: DateRange
    post_event: DateRange

    @model_validator(mode="after")
    def check_sequence(self) -> "FloodDetectRequest":
        if self.pre_event.end >= self.post_event.start:
            raise ValueError("pre_event must end before post_event starts")
        return self


class FloodPredictRequest(Strict):
    location: Location
    target_date: date | None = None


class LandslideRequest(Strict):
    bbox: BoundingBox


class RoadRequest(Strict):
    bbox: BoundingBox
    hazards: dict[str, Any] | None = Field(
        default=None, description="GeoJSON FeatureCollection of hazard polygons"
    )


class DisasterMapRequest(Strict):
    bbox: BoundingBox
    date_range: DateRange
    hazard_types: list[Literal["flood", "landslide", "wildfire"]] = Field(
        default=["flood"], min_length=1
    )


class ErrorInfo(BaseModel):
    code: str
    message: str
    details: list[dict[str, str]] | None = None


class Envelope(BaseModel, Generic[T]):
    success: bool
    data: T | None = None
    error: ErrorInfo | None = None
    timestamp: str = Field(default_factory=utc_now)


class AreaQuery(Strict):
    """Exactly one area form: point (latitude, longitude, radius_km) or bbox."""

    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    radius_km: float | None = Field(default=None, ge=0.1, le=25)
    west: float | None = None
    south: float | None = None
    east: float | None = None
    north: float | None = None

    @model_validator(mode="after")
    def check_area(self) -> "AreaQuery":
        box = (self.west, self.south, self.east, self.north)
        point = (self.latitude, self.longitude)
        has_box = any(v is not None for v in box)
        has_point = any(v is not None for v in (*point, self.radius_km))
        if has_box == has_point:
            raise ValueError("give either latitude/longitude or west/south/east/north")
        if has_point and None in point:
            raise ValueError("latitude and longitude are both required")
        if has_box:
            if None in box:
                raise ValueError("west, south, east and north are all required")
            BoundingBox(west=self.west, south=self.south, east=self.east, north=self.north)
        return self


class SatelliteMetadataQuery(AreaQuery):
    start_date: date
    end_date: date
    source: Literal["sentinel1", "sentinel2", "landsat"] = "sentinel1"
    orbit_pass: Literal["ascending", "descending"] | None = None
    max_cloud_percent: float | None = Field(default=None, ge=0, le=100)

    @model_validator(mode="after")
    def check_query(self) -> "SatelliteMetadataQuery":
        DateRange(start=self.start_date, end=self.end_date)
        if self.orbit_pass and self.source != "sentinel1":
            raise ValueError("orbit_pass applies only to sentinel1")
        if self.max_cloud_percent is not None and self.source == "sentinel1":
            raise ValueError("max_cloud_percent does not apply to radar (sentinel1)")
        if (self.end_date - self.start_date).days > 366:
            raise ValueError("date range cannot exceed 366 days")
        return self


class RainfallQuery(AreaQuery):
    start_date: date
    end_date: date

    @model_validator(mode="after")
    def check_dates(self) -> "RainfallQuery":
        DateRange(start=self.start_date, end=self.end_date)
        if self.start_date < date(1981, 1, 1):
            raise ValueError("CHIRPS starts on 1981-01-01")
        if (self.end_date - self.start_date).days > 366:
            raise ValueError("date range cannot exceed 366 days")
        return self


class FloodAnalysisRequest(Strict):
    """Historical event comparison request; post_event is the observed event window."""
    bbox: BoundingBox
    pre_event: DateRange
    post_event: DateRange

    @model_validator(mode="after")
    def check_sequence(self) -> "FloodAnalysisRequest":
        if self.pre_event.end >= self.post_event.start:
            raise ValueError("pre_event must end before post_event starts")
        if (self.post_event.end - self.post_event.start).days > 45:
            raise ValueError("event period cannot exceed 46 inclusive days")
        if (self.pre_event.end - self.pre_event.start).days > 45:
            raise ValueError("pre-event period cannot exceed 46 inclusive days")
        return self
