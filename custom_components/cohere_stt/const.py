"""Constants for the Cohere Speech-to-Text integration."""

from typing import Final

DOMAIN: Final = "cohere_stt"
NAME: Final = "Cohere Speech-to-Text"

CONF_API_KEY: Final = "api_key"
CONF_LANGUAGE_MODE: Final = "language_mode"
CONF_MODEL: Final = "model"
CONF_TRANSCRIPT_MODE: Final = "transcript_mode"

MODEL_TRANSCRIBE_2: Final = "cohere-transcribe-2.0"
MODEL_TRANSCRIBE_2_NANO: Final = "cohere-transcribe-2.0-nano"

MODELS: Final[dict[str, str]] = {
    MODEL_TRANSCRIBE_2: "Cohere Transcribe 2",
    MODEL_TRANSCRIBE_2_NANO: "Cohere Transcribe 2 Nano",
}
DEFAULT_MODEL: Final = MODEL_TRANSCRIBE_2

LANGUAGE_MODE_AUTO: Final = "auto"
LANGUAGE_MODE_PIPELINE: Final = "pipeline"
LANGUAGE_MODES: Final[dict[str, str]] = {
    LANGUAGE_MODE_AUTO: "Auto-detect language",
    LANGUAGE_MODE_PIPELINE: "Use Assist pipeline language",
}
DEFAULT_LANGUAGE_MODE: Final = LANGUAGE_MODE_AUTO

TRANSCRIPT_MODE_CLEAN: Final = "clean"
TRANSCRIPT_MODE_VERBATIM: Final = "verbatim"
TRANSCRIPT_MODES: Final[dict[str, str]] = {
    TRANSCRIPT_MODE_CLEAN: "Clean (remove filler words and repetitions)",
    TRANSCRIPT_MODE_VERBATIM: "Verbatim (keep every word)",
}
DEFAULT_TRANSCRIPT_MODE: Final = TRANSCRIPT_MODE_CLEAN

API_BASE_URL: Final = "https://api.cohere.com"
MODELS_URL: Final = f"{API_BASE_URL}/v1/models"
TRANSCRIPTIONS_URL: Final = f"{API_BASE_URL}/v2/audio/transcriptions"

REQUEST_TIMEOUT: Final = 60
MAX_AUDIO_BYTES: Final = 25 * 1024 * 1024

# Audio format produced by ESPHome/Assist voice satellites and accepted by Cohere.
SUPPORTED_FORMATS: Final = ("wav",)
SUPPORTED_CODECS: Final = ("pcm",)
SUPPORTED_BIT_RATES: Final = (16,)
SUPPORTED_SAMPLE_RATES: Final = (16000,)
SUPPORTED_CHANNELS: Final = (1,)

# Cohere Transcribe 2 supports 14 languages. Home Assistant uses BCP-47 tags,
# while Cohere expects the ISO-639-1 language code (the part before the dash).
LANGUAGE_BASES: Final[frozenset[str]] = frozenset(
    {
        "ar",  # Arabic
        "de",  # German
        "el",  # Greek
        "en",  # English
        "es",  # Spanish
        "fr",  # French
        "it",  # Italian
        "ja",  # Japanese
        "ko",  # Korean
        "nl",  # Dutch
        "pl",  # Polish
        "pt",  # Portuguese
        "vi",  # Vietnamese
        "zh",  # Mandarin Chinese
    }
)

# Regional variants offered to the Assist pipeline UI. Every base language is
# mapped back to the ISO-639-1 code that the Cohere API expects.
SUPPORTED_LANGUAGES: Final[list[str]] = [
    "ar-SA",
    "ar-AE",
    "ar-EG",
    "de-DE",
    "de-AT",
    "de-CH",
    "el-GR",
    "en-US",
    "en-GB",
    "en-AU",
    "en-CA",
    "en-IN",
    "es-ES",
    "es-MX",
    "es-US",
    "fr-FR",
    "fr-CA",
    "it-IT",
    "ja-JP",
    "ko-KR",
    "nl-NL",
    "nl-BE",
    "pl-PL",
    "pt-PT",
    "pt-BR",
    "vi-VN",
    "zh-CN",
    "zh-TW",
]


def cohere_language(language: str, language_mode: str) -> str:
    """Return the value for Cohere's required ``language`` form field."""
    if language_mode == LANGUAGE_MODE_AUTO:
        return "auto"

    base = language.replace("_", "-").split("-", maxsplit=1)[0].lower()
    if base not in LANGUAGE_BASES:
        raise ValueError(f"Unsupported language: {language}")
    return base
