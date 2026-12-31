"""Environment-driven configuration. No secrets are stored in code."""
from functools import lru_cache
from pathlib import Path

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_ignore_empty=True, extra="ignore")

    app_env: str = "development"
    log_level: str = "INFO"
    ai_engine_api_key: SecretStr | None = None
    cors_origins: str = ""
    max_bbox_area_km2: float = Field(default=2500.0, gt=0)
    flood_sar_drop_db: float = Field(default=-3.0, ge=-20, le=0)
    flood_water_index_threshold: float = Field(default=0.1, ge=-1, le=1)
    flood_jrc_occurrence_threshold: float = Field(default=50.0, ge=0, le=100)
    flood_max_slope_degrees: float = Field(default=5.0, ge=0, le=90)
    flood_sar_filter_radius_pixels: int = Field(default=2, ge=1, le=5)

    ee_project: str | None = None
    ee_service_account: str | None = None
    ee_private_key_file: Path | None = None
    firms_map_key: SecretStr | None = None
    opentopography_api_key: SecretStr | None = None

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
