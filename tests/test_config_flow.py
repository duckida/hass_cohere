"""Tests for the Cohere config and options flows."""

import hashlib

from homeassistant import config_entries
from homeassistant.const import CONF_API_KEY
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.cohere_stt.const import (
    CONF_LANGUAGE_MODE,
    CONF_MODEL,
    CONF_TRANSCRIPT_MODE,
    DEFAULT_LANGUAGE_MODE,
    DEFAULT_MODEL,
    DEFAULT_TRANSCRIPT_MODE,
    DOMAIN,
    MODELS_URL,
)

USER_INPUT = {
    CONF_API_KEY: "cohere-test-key",
    CONF_MODEL: DEFAULT_MODEL,
    CONF_LANGUAGE_MODE: DEFAULT_LANGUAGE_MODE,
    CONF_TRANSCRIPT_MODE: DEFAULT_TRANSCRIPT_MODE,
}


def _unique_id(api_key: str) -> str:
    """Match the integration's unique ID derivation."""
    return hashlib.sha256(api_key.strip().encode()).hexdigest()


async def test_user_flow_creates_entry(
    hass: HomeAssistant, aioclient_mock
) -> None:
    """The user flow validates the key and stores the settings."""
    aioclient_mock.get(MODELS_URL, json={"models": []})

    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {}

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], USER_INPUT
    )

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Cohere"
    assert result["data"] == {CONF_API_KEY: "cohere-test-key"}
    assert result["options"] == {
        CONF_MODEL: DEFAULT_MODEL,
        CONF_LANGUAGE_MODE: DEFAULT_LANGUAGE_MODE,
        CONF_TRANSCRIPT_MODE: DEFAULT_TRANSCRIPT_MODE,
    }
    assert result["result"].unique_id == _unique_id("cohere-test-key")


async def test_user_flow_invalid_auth(hass: HomeAssistant, aioclient_mock) -> None:
    """An invalid key is shown as a form error."""
    aioclient_mock.get(MODELS_URL, status=401, json={"message": "invalid"})

    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], USER_INPUT
    )

    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "invalid_auth"}


async def test_user_flow_rate_limited(hass: HomeAssistant, aioclient_mock) -> None:
    """A rate limit during validation is shown as a form error."""
    aioclient_mock.get(MODELS_URL, status=429, json={"message": "slow down"})

    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], USER_INPUT
    )

    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "rate_limited"}


async def test_user_flow_cannot_connect(hass: HomeAssistant, aioclient_mock) -> None:
    """A network error during validation is shown as a form error."""
    aioclient_mock.get(MODELS_URL, exc=OSError("offline"))

    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], USER_INPUT
    )

    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "cannot_connect"}


async def test_duplicate_key_aborts(hass: HomeAssistant, aioclient_mock) -> None:
    """The same API key cannot be configured twice."""
    aioclient_mock.get(MODELS_URL, json={"models": []})
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Cohere",
        data={CONF_API_KEY: "cohere-test-key"},
        options={
            CONF_MODEL: DEFAULT_MODEL,
            CONF_LANGUAGE_MODE: DEFAULT_LANGUAGE_MODE,
            CONF_TRANSCRIPT_MODE: DEFAULT_TRANSCRIPT_MODE,
        },
        unique_id=_unique_id("cohere-test-key"),
    )
    entry.add_to_hass(hass)

    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], USER_INPUT
    )

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"


async def test_options_flow(hass: HomeAssistant) -> None:
    """Options can be changed without re-entering the API key."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Cohere",
        data={CONF_API_KEY: "cohere-test-key"},
        options={
            CONF_MODEL: DEFAULT_MODEL,
            CONF_LANGUAGE_MODE: DEFAULT_LANGUAGE_MODE,
            CONF_TRANSCRIPT_MODE: DEFAULT_TRANSCRIPT_MODE,
        },
        unique_id=_unique_id("cohere-test-key"),
    )
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)

    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] is FlowResultType.FORM

    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {
            CONF_MODEL: "cohere-transcribe-2.0-nano",
            CONF_LANGUAGE_MODE: "pipeline",
            CONF_TRANSCRIPT_MODE: "verbatim",
        },
    )

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options[CONF_MODEL] == "cohere-transcribe-2.0-nano"


async def test_reauth_flow(hass: HomeAssistant, aioclient_mock) -> None:
    """A rejected key can be replaced through reauthentication."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Cohere",
        data={CONF_API_KEY: "old-key"},
        options={
            CONF_MODEL: DEFAULT_MODEL,
            CONF_LANGUAGE_MODE: DEFAULT_LANGUAGE_MODE,
            CONF_TRANSCRIPT_MODE: DEFAULT_TRANSCRIPT_MODE,
        },
        unique_id=_unique_id("old-key"),
    )
    entry.add_to_hass(hass)
    aioclient_mock.get(MODELS_URL, json={"models": []})

    result = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={
            "source": config_entries.SOURCE_REAUTH,
            "entry_id": entry.entry_id,
        },
        data=entry.data,
    )
    assert result["type"] is FlowResultType.FORM

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_API_KEY: "new-key"}
    )

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reauth_successful"
    assert entry.data[CONF_API_KEY] == "new-key"
