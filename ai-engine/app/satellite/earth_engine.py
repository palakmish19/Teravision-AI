"""Earth Engine initialization. Data retrieval is added in a later part of Phase 2.

Initialization is lazy so the API starts without credentials or network access.
Raw library errors are never logged or returned, since they can echo file paths
or credential material; they are mapped to the fixed messages below.
"""
import logging
import threading
import time
from functools import lru_cache
from typing import Literal

import ee
from google.auth import exceptions as auth_exceptions

from app.config.settings import Settings, get_settings

logger = logging.getLogger(__name__)

REQUEST_TIMEOUT_MS = 60_000
RETRY_AFTER_SECONDS = 60.0

Status = Literal["not_configured", "not_initialized", "ready", "error"]
AuthMode = Literal["service_account", "user"]

MESSAGES = {
    "PROJECT_MISSING": "EE_PROJECT is not set",
    "KEY_FILE_MISSING": "EE_SERVICE_ACCOUNT is set but EE_PRIVATE_KEY_FILE is not",
    "KEY_FILE_NOT_FOUND": "The service account key file was not found",
    "KEY_FILE_INVALID": "The service account key file could not be loaded",
    "CREDENTIALS_MISSING": "No local credentials; run 'earthengine authenticate'",
    "AUTH_FAILED": "Google rejected the credentials (invalid, expired or revoked)",
    "API_DISABLED": "The Earth Engine API is not enabled for the project",
    "NOT_REGISTERED": "The project is not registered for Earth Engine",
    "PERMISSION_DENIED": "The account lacks permission on the project",
    "NETWORK": "Could not reach Google services",
    "UNKNOWN": "Earth Engine initialization failed",
}


class EarthEngineError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(MESSAGES[code])


def classify(exc: Exception) -> str:
    """Map a library exception to a safe error code."""
    if isinstance(exc, auth_exceptions.RefreshError):
        return "AUTH_FAILED"
    if isinstance(exc, (auth_exceptions.TransportError, OSError)):
        return "NETWORK"
    text = str(exc).lower()
    for code, needles in (
        ("NETWORK", ("unable to find the server", "timed out")),
        ("API_DISABLED", ("has not been used in project", "it is disabled")),
        ("NOT_REGISTERED", ("not registered",)),
        ("PERMISSION_DENIED", ("permission",)),
        ("CREDENTIALS_MISSING", ("earthengine authenticate", "please authorize")),
        ("AUTH_FAILED", ("invalid_grant", "invalid authentication", "unauthorized")),
    ):
        if any(needle in text for needle in needles):
            return code
    return "UNKNOWN"


class EarthEngineService:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._lock = threading.Lock()
        self._ready = False
        self._error: str | None = None
        self._failed_at = 0.0

    @property
    def auth_mode(self) -> AuthMode:
        s = self._settings
        return "service_account" if s.ee_service_account or s.ee_private_key_file else "user"

    def _config_error(self) -> str | None:
        s = self._settings
        if not s.ee_project:
            return "PROJECT_MISSING"
        if self.auth_mode == "service_account":
            # Never fall back to personal credentials on a half-configured server.
            if s.ee_private_key_file is None:
                return "KEY_FILE_MISSING"
            if not s.ee_private_key_file.is_file():
                return "KEY_FILE_NOT_FOUND"
        return None

    @property
    def configured(self) -> bool:
        return self._config_error() is None

    def status(self) -> dict[str, str | None]:
        """Current state. Makes no network calls."""
        code = self._config_error() or self._error
        state: Status
        if self._ready:
            state, code = "ready", None
        elif self._config_error():
            state = "not_configured"
        else:
            state = "error" if code else "not_initialized"
        return {
            "status": state,
            "auth_mode": self.auth_mode,
            "error_code": code,
            "message": MESSAGES[code] if code else None,
        }

    def initialize(self) -> None:
        """Initialize once. Raises EarthEngineError; failures are retried after a delay."""
        with self._lock:
            if self._ready:
                return
            if code := self._config_error():
                raise EarthEngineError(code)
            if self._error and time.monotonic() - self._failed_at < RETRY_AFTER_SECONDS:
                raise EarthEngineError(self._error)
            try:
                self._connect()
            except EarthEngineError as exc:
                self._record_failure(exc.code, "key loading")
                raise
            except Exception as exc:
                code = classify(exc)
                self._record_failure(code, type(exc).__name__)
                raise EarthEngineError(code) from None
            self._ready, self._error = True, None
            logger.info("Earth Engine ready (auth_mode=%s)", self.auth_mode)

    def _record_failure(self, code: str, kind: str) -> None:
        self._error, self._failed_at = code, time.monotonic()
        logger.warning("Earth Engine initialization failed: %s (%s)", code, kind)

    def _connect(self) -> None:
        s = self._settings
        kwargs = {"project": s.ee_project}
        if self.auth_mode == "service_account":
            try:
                kwargs["credentials"] = ee.ServiceAccountCredentials(
                    s.ee_service_account, str(s.ee_private_key_file)
                )
            except Exception:
                raise EarthEngineError("KEY_FILE_INVALID") from None
        ee.Initialize(**kwargs)
        ee.data.setDeadline(REQUEST_TIMEOUT_MS)
        ee.Number(1).getInfo()  # proves the project can actually run computations


@lru_cache
def get_ee_service() -> EarthEngineService:
    return EarthEngineService(get_settings())
