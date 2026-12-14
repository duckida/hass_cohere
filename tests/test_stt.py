"""Tests for the Cohere speech-to-text entity."""

from collections.abc import AsyncIterable
from dataclasses import dataclass, field
import io
import wave

from homeassistant.components.stt import (
    AudioBitRates,
    AudioChannels,
    AudioCodecs,
    AudioFormats,
    AudioSampleRates,
    SpeechMetadata,
    SpeechResultState,
)
from homeassistant.core import HomeAssistant
import pytest

from custom_components.cohere_stt import CohereSTTData
from custom_components.cohere_stt.api import CohereAuthError, CohereRateLimitError
from custom_components.cohere_stt.const import (
    DEFAULT_LANGUAGE_MODE,
    DEFAULT_MODEL,
    DEFAULT_TRANSCRIPT_MODE,
    LANGUAGE_MODE_PIPELINE,
)
from custom_components.cohere_stt.stt import CohereSTTEntity


@dataclass
class FakeClient:
    """Stand-in for the API client."""

    text: str = "turn on the lights"
    error: Exception | None = None
    calls: list[dict[str, object]] = field(default_factory=list)

    async def async_transcribe(self, audio: bytes, **kwargs) -> str:
        """Record the call and return a configured result."""
        self.calls.append({"audio": audio, **kwargs})
        if self.error:
            raise self.error
        return self.text


@dataclass
class FakeEntry:
    """Minimal config entry for entity tests."""

    runtime_data: CohereSTTData
    entry_id: str = "test-entry"
    reauth_started: bool = False

    def async_start_reauth(self, hass: HomeAssistant) -> None:
        """Record that reauthentication was requested."""
        self.reauth_started = True


def _metadata(language: str = "en-US") -> SpeechMetadata:
    """Return Assist satellite audio metadata."""
    return SpeechMetadata(
        language=language,
        format=AudioFormats.WAV,
        codec=AudioCodecs.PCM,
        bit_rate=AudioBitRates.BITRATE_16,
        sample_rate=AudioSampleRates.SAMPLERATE_16000,
        channel=AudioChannels.CHANNEL_MONO,
    )


async def _stream(data: bytes) -> AsyncIterable[bytes]:
    """Yield audio in a couple of chunks."""
    midpoint = len(data) // 2
    yield data[:midpoint]
    yield data[midpoint:]


def _entity(
    client: FakeClient, *, language_mode: str = DEFAULT_LANGUAGE_MODE
) -> tuple[CohereSTTEntity, FakeEntry]:
    """Create an entity and its fake config entry."""
    entry = FakeEntry(
        runtime_data=CohereSTTData(
            client=client,  # type: ignore[arg-type]
            model=DEFAULT_MODEL,
            language_mode=language_mode,
            transcript_mode=DEFAULT_TRANSCRIPT_MODE,
        )
    )
    return CohereSTTEntity(entry), entry  # type: ignore[arg-type]


async def test_transcribe_auto_language(hass: HomeAssistant) -> None:
    """Audio is assembled and auto language detection is requested."""
    client = FakeClient()
    entity, _ = _entity(client)
    entity.hass = hass

    result = await entity.async_process_audio_stream(_metadata(), _stream(b"abcdef"))

    assert result.result is SpeechResultState.SUCCESS
    assert result.text == "turn on the lights"
    assert len(client.calls) == 1
    call = client.calls[0]
    assert call["language"] == "auto"
    assert call["model"] == DEFAULT_MODEL
    assert call["transcript_mode"] == DEFAULT_TRANSCRIPT_MODE
    assert isinstance(call["audio"], bytes)
    with wave.open(io.BytesIO(call["audio"]), "rb") as wav_file:
        assert wav_file.getnchannels() == 1
        assert wav_file.getsampwidth() == 2
        assert wav_file.getframerate() == 16000
        assert wav_file.readframes(wav_file.getnframes()) == b"abcdef"


async def test_transcribe_pipeline_language(hass: HomeAssistant) -> None:
    """The pipeline language is converted to an ISO-639-1 code."""
    client = FakeClient()
    entity, _ = _entity(client, language_mode=LANGUAGE_MODE_PIPELINE)
    entity.hass = hass

    result = await entity.async_process_audio_stream(_metadata("fr-CA"), _stream(b"x"))

    assert result.result is SpeechResultState.SUCCESS
    assert client.calls[0]["language"] == "fr"


async def test_auth_error_starts_reauth(hass: HomeAssistant) -> None:
    """A rejected API key starts the reauthentication flow."""
    client = FakeClient(error=CohereAuthError("bad key"))
    entity, entry = _entity(client)
    entity.hass = hass

    result = await entity.async_process_audio_stream(_metadata(), _stream(b"x"))

    assert result.result is SpeechResultState.ERROR
    assert result.text is None
    assert entry.reauth_started


async def test_rate_limit_returns_error(hass: HomeAssistant) -> None:
    """A rate limit is surfaced as a failed transcription."""
    client = FakeClient(error=CohereRateLimitError("slow down"))
    entity, _ = _entity(client)
    entity.hass = hass

    result = await entity.async_process_audio_stream(_metadata(), _stream(b"x"))

    assert result.result is SpeechResultState.ERROR
    assert result.text is None


async def test_empty_audio_is_rejected(hass: HomeAssistant) -> None:
    """No audio is not sent to Cohere."""
    client = FakeClient()
    entity, _ = _entity(client)
    entity.hass = hass

    result = await entity.async_process_audio_stream(_metadata(), _stream(b""))

    assert result.result is SpeechResultState.ERROR
    assert not client.calls


async def test_unsupported_language_is_rejected(hass: HomeAssistant) -> None:
    """An unexpected language is not sent to Cohere."""
    client = FakeClient()
    entity, _ = _entity(client, language_mode=LANGUAGE_MODE_PIPELINE)
    entity.hass = hass

    result = await entity.async_process_audio_stream(_metadata("sv-SE"), _stream(b"x"))

    assert result.result is SpeechResultState.ERROR
    assert not client.calls
