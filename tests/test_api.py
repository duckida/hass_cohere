"""Tests for the Cohere API client."""

from unittest.mock import patch

import aiohttp
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
import pytest

from custom_components.cohere_stt import api
from custom_components.cohere_stt.api import (
    CohereAPIError,
    CohereAuthError,
    CohereClient,
    CohereConnectionError,
    CohereRateLimitError,
)
from custom_components.cohere_stt.const import MODELS_URL, TRANSCRIPTIONS_URL


def _client(hass: HomeAssistant) -> CohereClient:
    """Return a client using Home Assistant's shared session."""
    return CohereClient(async_get_clientsession(hass), "test-key")


async def test_validate_api_key(hass: HomeAssistant, aioclient_mock) -> None:
    """A valid key is accepted without requesting a transcription."""
    aioclient_mock.get(MODELS_URL, json={"models": []})

    await _client(hass).async_validate_api_key()

    assert len(aioclient_mock.mock_calls) == 1
    assert aioclient_mock.mock_calls[0][0] == "GET"


@pytest.mark.parametrize(
    ("status", "error"),
    [
        (401, CohereAuthError),
        (403, CohereAuthError),
        (498, CohereAuthError),
        (429, CohereRateLimitError),
        (500, CohereAPIError),
    ],
)
async def test_validate_api_key_errors(
    hass: HomeAssistant, aioclient_mock, status: int, error: type[Exception]
) -> None:
    """HTTP errors are mapped to typed exceptions."""
    aioclient_mock.get(MODELS_URL, status=status, json={"message": "nope"})

    with pytest.raises(error):
        await _client(hass).async_validate_api_key()


async def test_validate_connection_error(hass: HomeAssistant, aioclient_mock) -> None:
    """Network errors are mapped to a connection error."""
    aioclient_mock.get(MODELS_URL, exc=aiohttp.ClientError("offline"))

    with pytest.raises(CohereConnectionError):
        await _client(hass).async_validate_api_key()


async def test_transcribe(hass: HomeAssistant, aioclient_mock) -> None:
    """A successful transcription returns stripped text."""
    aioclient_mock.post(
        TRANSCRIPTIONS_URL, json={"text": "  turn on the kitchen lights  "}
    )

    text = await _client(hass).async_transcribe(
        b"RIFFfake-wave-data",
        language="auto",
        model="cohere-transcribe-2.0",
        transcript_mode="clean",
    )

    assert text == "turn on the kitchen lights"
    request = aioclient_mock.mock_calls[0]
    assert request[0] == "POST"
    assert request[3]["Authorization"] == "Bearer test-key"


async def test_transcribe_rejects_malformed_response(
    hass: HomeAssistant, aioclient_mock
) -> None:
    """A response without text is treated as an API error."""
    aioclient_mock.post(TRANSCRIPTIONS_URL, json={"text": 42})

    with pytest.raises(CohereAPIError):
        await _client(hass).async_transcribe(
            b"audio", language="en", model="cohere-transcribe-2.0"
        )


async def test_transcribe_rejects_large_audio(
    hass: HomeAssistant, aioclient_mock
) -> None:
    """Audio above the Cohere limit is rejected before it is uploaded."""
    with patch.object(api, "MAX_AUDIO_BYTES", 4):
        with pytest.raises(CohereAPIError):
            await _client(hass).async_transcribe(
                b"12345", language="en", model="cohere-transcribe-2.0"
            )

    assert not aioclient_mock.mock_calls
