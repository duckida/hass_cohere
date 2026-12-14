"""Small async client for Cohere's Audio Transcriptions API."""

from __future__ import annotations

from http import HTTPStatus
import logging
from typing import Any

import aiohttp

from .const import (
    MAX_AUDIO_BYTES,
    MODELS_URL,
    REQUEST_TIMEOUT,
    TRANSCRIPTIONS_URL,
)

_LOGGER = logging.getLogger(__name__)


class CohereError(Exception):
    """Base error for Cohere API failures."""


class CohereAuthError(CohereError):
    """The Cohere API key was rejected."""


class CohereRateLimitError(CohereError):
    """The Cohere API rate limit or monthly quota was reached."""


class CohereConnectionError(CohereError):
    """Cohere could not be reached."""


class CohereAPIError(CohereError):
    """Cohere returned an unexpected response."""


class CohereClient:
    """Client for Cohere authentication checks and audio transcription."""

    def __init__(self, session: aiohttp.ClientSession, api_key: str) -> None:
        """Initialize the client."""
        self._session = session
        self._api_key = api_key.strip()

    @property
    def _headers(self) -> dict[str, str]:
        """Return authorization headers without leaking the key in logs."""
        return {"Authorization": f"Bearer {self._api_key}"}

    @staticmethod
    async def _error_message(response: aiohttp.ClientResponse) -> str:
        """Extract a short error message from a Cohere response."""
        try:
            payload: Any = await response.json(content_type=None)
        except (aiohttp.ContentTypeError, ValueError):
            text = await response.text()
            return text[:300] if text else response.reason or "Unknown error"

        if isinstance(payload, dict):
            message = payload.get("message") or payload.get("error")
            if isinstance(message, str):
                return message
        return str(payload)[:300]

    @classmethod
    async def _raise_for_status(cls, response: aiohttp.ClientResponse) -> None:
        """Translate an HTTP error response into a Cohere exception."""
        if response.status < HTTPStatus.BAD_REQUEST:
            return

        message = await cls._error_message(response)

        if response.status in (
            HTTPStatus.UNAUTHORIZED,
            HTTPStatus.FORBIDDEN,
            498,  # Cohere's invalid/deny-listed token status.
        ):
            raise CohereAuthError(message)

        if response.status == HTTPStatus.TOO_MANY_REQUESTS:
            raise CohereRateLimitError(message)

        raise CohereAPIError(f"HTTP {response.status}: {message}")

    async def async_validate_api_key(self) -> None:
        """Check that the API key is accepted without consuming audio quota."""
        try:
            async with self._session.get(
                MODELS_URL,
                params={"page_size": 1},
                headers=self._headers,
                timeout=aiohttp.ClientTimeout(total=REQUEST_TIMEOUT),
            ) as response:
                await self._raise_for_status(response)
        except CohereError:
            raise
        except (TimeoutError, aiohttp.ClientError) as err:
            raise CohereConnectionError(str(err)) from err

    async def async_transcribe(
        self,
        audio: bytes,
        *,
        language: str,
        model: str,
        transcript_mode: str | None = None,
    ) -> str:
        """Transcribe a WAV file and return the text."""
        if len(audio) > MAX_AUDIO_BYTES:
            raise CohereAPIError("Audio exceeds Cohere's 25 MB limit")

        form = aiohttp.FormData()
        form.add_field("model", model)
        form.add_field("language", language)
        if transcript_mode:
            form.add_field("transcript_mode", transcript_mode)
        form.add_field(
            "file",
            audio,
            filename="assist-audio.wav",
            content_type="audio/wav",
        )

        try:
            async with self._session.post(
                TRANSCRIPTIONS_URL,
                data=form,
                headers=self._headers,
                timeout=aiohttp.ClientTimeout(total=REQUEST_TIMEOUT),
            ) as response:
                await self._raise_for_status(response)
                try:
                    payload: Any = await response.json(content_type=None)
                except (aiohttp.ContentTypeError, ValueError) as err:
                    raise CohereAPIError("Cohere returned invalid JSON") from err
        except CohereError:
            raise
        except (TimeoutError, aiohttp.ClientError) as err:
            raise CohereConnectionError(str(err)) from err

        if not isinstance(payload, dict) or not isinstance(
            text := payload.get("text"), str
        ):
            _LOGGER.debug("Unexpected Cohere transcription response: %s", payload)
            raise CohereAPIError("Cohere response did not contain text")

        return text.strip()
