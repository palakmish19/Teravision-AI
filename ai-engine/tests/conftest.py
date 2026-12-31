"""Keep tests independent of the developer's .env and real credentials."""
import pytest

from app.config.settings import Settings, get_settings
from app.satellite.earth_engine import get_ee_service


@pytest.fixture(autouse=True)
def isolated_config(monkeypatch):
    monkeypatch.setitem(Settings.model_config, "env_file", None)
    for name in Settings.model_fields:
        monkeypatch.delenv(name.upper(), raising=False)
    get_settings.cache_clear()
    get_ee_service.cache_clear()
    yield
    get_settings.cache_clear()
    get_ee_service.cache_clear()
