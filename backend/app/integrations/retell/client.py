"""Retell AI REST client adapter.

Business logic remains independent of Retell AI. This module handles HTTP
transport, timeouts, safe retries, and payload adaptation when configured.
"""

from dataclasses import dataclass
from typing import Any

import httpx

from app.core.config import Settings
from app.core.exceptions import ConfigurationError, ExternalIntegrationError
from app.core.logging import get_logger
from app.core.security import mask_phone_number

logger = get_logger(__name__)


@dataclass(frozen=True)
class RetellConfigStatus:
    """Reports whether Retell credentials are configured without exposing secrets."""

    configured: bool
    agent_id_set: bool
    from_number_set: bool


@dataclass(frozen=True)
class RetellOutboundCallResult:
    """Normalized response from Retell's create-phone-call API."""

    call_id: str
    call_status: str
    agent_id: str


_PLACEHOLDER_PREFIXES = ("your_retell_", "changeme")


class RetellClient:
    """Thin HTTP adapter for Retell AI API interactions."""

    def __init__(
        self,
        settings: Settings,
        *,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self._api_key = settings.retell_api_key
        self._agent_id = settings.retell_agent_id
        self._from_number = settings.retell_from_number
        self._base_url = settings.retell_base_url.rstrip("/")
        self._timeout = settings.retell_request_timeout_seconds
        self._transport = transport

    @staticmethod
    def _is_set(value: str) -> bool:
        v = value.strip()
        return bool(v) and not v.startswith(_PLACEHOLDER_PREFIXES) and v != "+910000000000"

    def config_status(self) -> RetellConfigStatus:
        """Return non-sensitive configuration status."""
        return RetellConfigStatus(
            configured=self._is_set(self._api_key),
            agent_id_set=self._is_set(self._agent_id),
            from_number_set=self._is_set(self._from_number),
        )

    def require_configured(self) -> None:
        """Raise ConfigurationError if required Retell API settings are missing or placeholders."""
        missing: list[str] = []
        if not self._is_set(self._api_key):
            missing.append("RETELL_API_KEY")
        if not self._is_set(self._agent_id):
            missing.append("RETELL_AGENT_ID")
        if not self._is_set(self._from_number):
            missing.append("RETELL_FROM_NUMBER")
        if missing:
            raise ConfigurationError(
                "Retell AI is not configured with real credentials. "
                f"Set {', '.join(missing)} in .env to place real voice calls."
            )

    def create_phone_call(
        self,
        *,
        to_number: str,
        dynamic_variables: dict[str, str],
        metadata: dict[str, Any] | None = None,
    ) -> RetellOutboundCallResult:
        """Initiate an outbound phone call via Retell's v2 create-phone-call endpoint."""
        self.require_configured()

        payload: dict[str, Any] = {
            "from_number": self._from_number,
            "to_number": to_number,
            "override_agent_id": self._agent_id,
            "retell_llm_dynamic_variables": dynamic_variables,
            "metadata": metadata or {},
        }

        headers = {
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json",
        }

        last_error: Exception | None = None
        for attempt in range(2):
            try:
                with httpx.Client(
                    base_url=self._base_url,
                    timeout=self._timeout,
                    transport=self._transport,
                ) as client:
                    response = client.post(
                        "/v2/create-phone-call",
                        json=payload,
                        headers=headers,
                    )
                if response.status_code >= 500 and attempt == 0:
                    continue
                if response.status_code >= 400:
                    error_detail = response.text[:300]
                    logger.warning(
                        "retell.create_phone_call_rejected",
                        status_code=response.status_code,
                        detail=error_detail,
                        to_masked=mask_phone_number(to_number),
                    )
                    raise ExternalIntegrationError(
                        f"Retell API returned status {response.status_code}: {error_detail}"
                    )
                data = response.json()
                call_id = data.get("call_id")
                if not call_id:
                    raise ExternalIntegrationError(
                        "Retell API response missing call_id."
                    )
                logger.info(
                    "retell.create_phone_call_ok",
                    call_id=call_id,
                    to_masked=mask_phone_number(to_number),
                )
                return RetellOutboundCallResult(
                    call_id=call_id,
                    call_status=data.get("call_status", "registered"),
                    agent_id=data.get("agent_id", self._agent_id),
                )
            except httpx.HTTPError as exc:
                last_error = exc
                logger.warning(
                    "retell.create_phone_call_http_error",
                    attempt=attempt + 1,
                    error=type(exc).__name__,
                )
                if attempt == 0:
                    continue

        raise ExternalIntegrationError(
            f"Retell API request failed: {type(last_error).__name__ if last_error else 'unknown'}"
        )

    def get_call(self, call_id: str) -> dict[str, Any]:
        """Retrieve call details (recording_url, transcript, status) from Retell AI."""
        if not self._api_key:
            raise ConfigurationError("RETELL_API_KEY is not configured.")
        return self._get_json(f"/v2/get-call/{call_id}")

    def get_agent(self, agent_id: str | None = None) -> dict[str, Any]:
        """Retrieve the configured Retell agent definition."""
        if not self._api_key:
            raise ConfigurationError("RETELL_API_KEY is not configured.")
        target_id = agent_id or self._agent_id
        if not target_id:
            raise ConfigurationError("RETELL_AGENT_ID is not configured.")
        return self._get_json(f"/get-agent/{target_id}")

    def download_recording(self, recording_url: str) -> tuple[bytes, str | None]:
        """Download call recording bytes with bounded retries without logging private URLs."""
        last_error: Exception | None = None
        for attempt in range(2):
            try:
                with httpx.Client(
                    timeout=self._timeout,
                    transport=self._transport,
                    follow_redirects=True,
                ) as client:
                    response = client.get(recording_url)
                if response.status_code >= 500 and attempt == 0:
                    continue
                if response.status_code >= 400:
                    raise ExternalIntegrationError(
                        f"Recording download failed with status {response.status_code}."
                    )
                return response.content, response.headers.get("content-type")
            except httpx.HTTPError as exc:
                last_error = exc
                if attempt == 0:
                    continue
        raise ExternalIntegrationError(
            f"Recording download failed: {type(last_error).__name__ if last_error else 'unknown'}"
        )

    def _get_json(self, path: str) -> dict[str, Any]:
        headers = {"Authorization": f"Bearer {self._api_key}"}
        last_error: Exception | None = None
        for attempt in range(2):
            try:
                with httpx.Client(
                    base_url=self._base_url,
                    timeout=self._timeout,
                    transport=self._transport,
                ) as client:
                    response = client.get(path, headers=headers)
                if response.status_code >= 500 and attempt == 0:
                    continue
                if response.status_code >= 400:
                    raise ExternalIntegrationError(
                        f"Retell GET {path} failed with status {response.status_code}."
                    )
                return response.json()
            except httpx.HTTPError as exc:
                last_error = exc
                if attempt == 0:
                    continue
        raise ExternalIntegrationError(
            f"Retell GET {path} failed: {type(last_error).__name__ if last_error else 'unknown'}"
        )
