"""Cohere speech-to-text platform."""

from __future__ import annotations

from collections.abc import AsyncIterable
import io
import logging
import wave

from homeassistant.components.stt import (
    AudioBitRates,
    AudioChannels,
    AudioCodecs,
    AudioFormats,
    AudioSampleRates,
    SpeechMetadata,
    SpeechResult,
    SpeechResultState,
    SpeechToTextEntity,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import CohereSTTConfigEntry
from .api import CohereAuthError, CohereError, CohereRateLimitError
from .const import (
    DOMAIN,
    MAX_AUDIO_BYTES,
    MODELS,
    SUPPORTED_LANGUAGES,
    cohere_language,
)

_LOGGER = logging.getLogger(__name__)
PARALLEL_UPDATES = 2


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: CohereSTTConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the Cohere speech-to-text entity."""
    async_add_entities([CohereSTTEntity(config_entry)])


class CohereSTTEntity(SpeechToTextEntity):
    """Cohere Transcribe speech-to-text entity for Assist."""

    _attr_has_entity_name = True
    _attr_translation_key = "stt"

    def __init__(self, entry: CohereSTTConfigEntry) -> None:
        """Initialize the entity."""
        self._entry = entry
        self._attr_unique_id = entry.entry_id
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            manufacturer="Cohere",
            model=MODELS.get(entry.runtime_data.model, entry.runtime_data.model),
            name="Cohere",
            entry_type=DeviceEntryType.SERVICE,
            configuration_url="https://dashboard.cohere.com/api-keys",
        )

    @property
    def supported_languages(self) -> list[str]:
        """Return the languages supported by Cohere Transcribe 2."""
        return SUPPORTED_LANGUAGES

    @property
    def supported_formats(self) -> list[AudioFormats]:
        """Return the supported audio container formats."""
        return [AudioFormats.WAV]

    @property
    def supported_codecs(self) -> list[AudioCodecs]:
        """Return the supported audio codecs."""
        return [AudioCodecs.PCM]

    @property
    def supported_bit_rates(self) -> list[AudioBitRates]:
        """Return the supported bit rates."""
        return [AudioBitRates.BITRATE_16]

    @property
    def supported_sample_rates(self) -> list[AudioSampleRates]:
        """Return the supported sample rates."""
        return [AudioSampleRates.SAMPLERATE_16000]

    @property
    def supported_channels(self) -> list[AudioChannels]:
        """Return the supported channel layouts."""
        return [AudioChannels.CHANNEL_MONO]

    async def async_process_audio_stream(
        self, metadata: SpeechMetadata, stream: AsyncIterable[bytes]
    ) -> SpeechResult:
        """Send the complete Assist utterance to Cohere for transcription."""
        data = self._entry.runtime_data

        audio = bytearray()
        async for chunk in stream:
            audio.extend(chunk)
            if len(audio) > MAX_AUDIO_BYTES:
                _LOGGER.warning(
                    "Audio stream exceeds Cohere's 25 MB limit; aborting transcription"
                )
                return SpeechResult(None, SpeechResultState.ERROR)

        if not audio:
            _LOGGER.warning("No audio received from Assist pipeline")
            return SpeechResult(None, SpeechResultState.ERROR)

        try:
            language = cohere_language(metadata.language, data.language_mode)
        except ValueError:
            _LOGGER.warning("Unsupported Assist language: %s", metadata.language)
            return SpeechResult(None, SpeechResultState.ERROR)

        wav_buffer = io.BytesIO()
        with wave.open(wav_buffer, "wb") as wav_file:
            wav_file.setnchannels(metadata.channel.value)
            wav_file.setsampwidth(metadata.bit_rate.value // 8)
            wav_file.setframerate(metadata.sample_rate.value)
            wav_file.writeframes(audio)

        wav_data = wav_buffer.getvalue()
        if len(wav_data) > MAX_AUDIO_BYTES:
            _LOGGER.warning(
                "Audio file exceeds Cohere's 25 MB limit; aborting transcription"
            )
            return SpeechResult(None, SpeechResultState.ERROR)

        _LOGGER.debug(
            "Sending %d bytes to Cohere (model=%s, language=%s, transcript_mode=%s)",
            len(audio),
            data.model,
            language,
            data.transcript_mode,
        )

        try:
            text = await data.client.async_transcribe(
                wav_data,
                language=language,
                model=data.model,
                transcript_mode=data.transcript_mode,
            )
        except CohereAuthError as err:
            _LOGGER.error("Cohere rejected the configured API key: %s", err)
            self._entry.async_start_reauth(self.hass)
            return SpeechResult(None, SpeechResultState.ERROR)
        except CohereRateLimitError as err:
            _LOGGER.warning("Cohere rate limit or quota reached: %s", err)
            return SpeechResult(None, SpeechResultState.ERROR)
        except CohereError as err:
            _LOGGER.error("Cohere transcription failed: %s", err)
            return SpeechResult(None, SpeechResultState.ERROR)

        return SpeechResult(text, SpeechResultState.SUCCESS)
