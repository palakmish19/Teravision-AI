"""Earth Engine calls are mocked: no network or real credentials are used."""
import logging
from unittest.mock import MagicMock

import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient
from google.auth import exceptions as auth_exceptions

from app.api.deps import require_earth_engine
from app.api.errors import register_error_handlers
from app.config.settings import Settings
from app.main import app
from app.satellite import earth_engine as module
from app.satellite.earth_engine import EarthEngineError, EarthEngineService, get_ee_service

SECRET = "-----BEGIN PRIVATE KEY-----SENTINEL"


def make(**values) -> EarthEngineService:
    base = {"ee_project": "demo-project", "ee_service_account": None, "ee_private_key_file": None}
    return EarthEngineService(Settings(_env_file=None, **{**base, **values}))


@pytest.fixture
def fake_ee(monkeypatch):
    fake = MagicMock()
    monkeypatch.setattr(module, "ee", fake)
    return fake


@pytest.fixture
def key_file(tmp_path):
    path = tmp_path / "key.json"
    path.write_text("{}")
    return path


def test_user_auth_success_initializes_once(fake_ee):
    service = make()
    assert service.status()["status"] == "not_initialized"
    service.initialize()
    service.initialize()
    fake_ee.Initialize.assert_called_once_with(project="demo-project")
    fake_ee.ServiceAccountCredentials.assert_not_called()
    assert service.status() == {
        "status": "ready", "auth_mode": "user", "error_code": None, "message": None
    }


def test_service_account_success(fake_ee, key_file):
    service = make(ee_service_account="bot@x.iam.gserviceaccount.com", ee_private_key_file=key_file)
    service.initialize()
    fake_ee.ServiceAccountCredentials.assert_called_once_with(
        "bot@x.iam.gserviceaccount.com", str(key_file)
    )
    fake_ee.Initialize.assert_called_once_with(
        project="demo-project", credentials=fake_ee.ServiceAccountCredentials.return_value
    )
    assert service.status()["auth_mode"] == "service_account"


@pytest.mark.parametrize("values,code", [
    ({"ee_project": None}, "PROJECT_MISSING"),
    ({"ee_service_account": "bot@x"}, "KEY_FILE_MISSING"),
    ({"ee_private_key_file": "/nonexistent/key.json"}, "KEY_FILE_NOT_FOUND"),
])
def test_missing_configuration(fake_ee, values, code):
    service = make(**values)
    with pytest.raises(EarthEngineError) as caught:
        service.initialize()
    assert caught.value.code == code and not service.configured
    assert service.status()["status"] == "not_configured"
    fake_ee.Initialize.assert_not_called()


def test_corrupt_key_file_with_real_library(key_file):
    key_file.write_text("not json " + SECRET)
    with pytest.raises(EarthEngineError) as caught:
        make(ee_private_key_file=key_file).initialize()
    assert caught.value.code == "KEY_FILE_INVALID" and SECRET not in str(caught.value)


@pytest.mark.parametrize("error,code", [
    (auth_exceptions.RefreshError(f"invalid_grant {SECRET}"), "AUTH_FAILED"),
    (auth_exceptions.TransportError(SECRET), "NETWORK"),
    (Exception(f"Please authorize access {SECRET}"), "CREDENTIALS_MISSING"),
    (Exception(f"Project is not registered {SECRET}"), "NOT_REGISTERED"),
    (Exception(f"API has not been used in project 1 {SECRET}"), "API_DISABLED"),
    (Exception(f"Caller does not have required permission {SECRET}"), "PERMISSION_DENIED"),
    (RuntimeError(SECRET), "UNKNOWN"),
])
def test_failures_are_safe(fake_ee, caplog, error, code):
    fake_ee.Initialize.side_effect = error
    service = make()
    with caplog.at_level(logging.DEBUG), pytest.raises(EarthEngineError) as caught:
        service.initialize()
    assert caught.value.code == code
    assert SECRET not in caplog.text + str(caught.value) + str(service.status())


def test_retry_waits_for_cooldown(fake_ee, monkeypatch):
    clock = [1000.0]
    monkeypatch.setattr(module.time, "monotonic", lambda: clock[0])
    fake_ee.Initialize.side_effect = [auth_exceptions.TransportError("down"), None]
    service = make()
    for _ in range(2):
        with pytest.raises(EarthEngineError):
            service.initialize()
    assert fake_ee.Initialize.call_count == 1
    clock[0] += module.RETRY_AFTER_SECONDS + 1
    service.initialize()
    assert service.status()["status"] == "ready"


def test_app_serves_without_credentials(fake_ee):
    app.dependency_overrides[get_ee_service] = lambda: make(ee_project=None)
    try:
        body = TestClient(app).get("/health").json()["data"]
    finally:
        app.dependency_overrides.clear()
    assert body["status"] == "ok" and body["earth_engine"]["status"] == "not_configured"
    assert body["credentials_configured"]["earth_engine"] is False
    fake_ee.Initialize.assert_not_called()


def test_dependency_returns_503_without_leaking(fake_ee):
    fake_ee.Initialize.side_effect = Exception(SECRET)
    probe = FastAPI()
    register_error_handlers(probe)
    probe.get("/probe", dependencies=[Depends(require_earth_engine)])(lambda: {})
    service = make()
    probe.dependency_overrides[get_ee_service] = lambda: service
    response = TestClient(probe).get("/probe")
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "EARTH_ENGINE_UNAVAILABLE"
    assert SECRET not in response.text


def test_blank_env_values_are_ignored(monkeypatch):
    monkeypatch.setenv("EE_PRIVATE_KEY_FILE", "")
    monkeypatch.setenv("EE_PROJECT", "demo-project")
    service = EarthEngineService(Settings(_env_file=None))
    assert service.configured and service.auth_mode == "user"
