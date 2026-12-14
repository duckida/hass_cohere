"""The Cohere Speech-to-Text integration."""

from __future__ import annotations

from dataclasses import dataclass

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_API_KEY, Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import CohereClient
from .const import (
    CONF_LANGUAGE_MODE,
    CONF_MODEL,
    CONF_TRANSCRIPT_MODE,
    DEFAULT_LANGUAGE_MODE,
    DEFAULT_MODEL,
    DEFAULT_TRANSCRIPT_MODE,
)

PLATFORMS: list[Platform] = [Platform.STT]


@dataclass(frozen=True, slots=True)
class CohereSTTData:
    """Runtime data for a Cohere Speech-to-Text config entry."""

    client: CohereClient
    model: str
    language_mode: str
    transcript_mode: str


type CohereSTTConfigEntry = ConfigEntry[CohereSTTData]


async def async_setup_entry(hass: HomeAssistant, entry: CohereSTTConfigEntry) -> bool:
    """Set up Cohere Speech-to-Text from a config entry."""
    client = CohereClient(
        session=async_get_clientsession(hass),
        api_key=entry.data[CONF_API_KEY],
    )

    entry.async_on_unload(entry.add_update_listener(_async_update_listener))
    entry.runtime_data = CohereSTTData(
        client=client,
        model=entry.options.get(CONF_MODEL, DEFAULT_MODEL),
        language_mode=entry.options.get(CONF_LANGUAGE_MODE, DEFAULT_LANGUAGE_MODE),
        transcript_mode=entry.options.get(
            CONF_TRANSCRIPT_MODE, DEFAULT_TRANSCRIPT_MODE
        ),
    )

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: CohereSTTConfigEntry) -> bool:
    """Unload a Cohere Speech-to-Text config entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def _async_update_listener(
    hass: HomeAssistant, entry: CohereSTTConfigEntry
) -> None:
    """Reload the entry when its options change."""
    await hass.config_entries.async_reload(entry.entry_id)
