"""Config flow for the Cohere Speech-to-Text integration."""

from __future__ import annotations

from collections.abc import Mapping
import hashlib
import logging
from typing import Any

import probatio

from homeassistant.config_entries import (
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.const import CONF_API_KEY
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from . import CohereSTTConfigEntry
from .api import (
    CohereAuthError,
    CohereClient,
    CohereConnectionError,
    CohereError,
    CohereRateLimitError,
)
from .const import (
    CONF_LANGUAGE_MODE,
    CONF_MODEL,
    CONF_TRANSCRIPT_MODE,
    DEFAULT_LANGUAGE_MODE,
    DEFAULT_MODEL,
    DEFAULT_TRANSCRIPT_MODE,
    DOMAIN,
    LANGUAGE_MODES,
    MODELS,
    NAME,
    TRANSCRIPT_MODES,
)

_LOGGER = logging.getLogger(__name__)


def _select_options(options: dict[str, str]) -> list[SelectOptionDict]:
    """Convert a value-to-label mapping into selector options."""
    return [
        SelectOptionDict(value=value, label=label) for value, label in options.items()
    ]


def _unique_id(api_key: str) -> str:
    """Return a stable, non-reversible identifier for a Cohere API key."""
    return hashlib.sha256(api_key.strip().encode()).hexdigest()


def _settings_fields(defaults: Mapping[str, Any]) -> dict[Any, Any]:
    """Return the model and transcription settings fields."""
    return {
        probatio.Required(
            CONF_MODEL, default=defaults.get(CONF_MODEL, DEFAULT_MODEL)
        ): SelectSelector(SelectSelectorConfig(options=_select_options(MODELS))),
        probatio.Required(
            CONF_LANGUAGE_MODE,
            default=defaults.get(CONF_LANGUAGE_MODE, DEFAULT_LANGUAGE_MODE),
        ): SelectSelector(
            SelectSelectorConfig(options=_select_options(LANGUAGE_MODES))
        ),
        probatio.Required(
            CONF_TRANSCRIPT_MODE,
            default=defaults.get(CONF_TRANSCRIPT_MODE, DEFAULT_TRANSCRIPT_MODE),
        ): SelectSelector(
            SelectSelectorConfig(options=_select_options(TRANSCRIPT_MODES))
        ),
    }


def _settings_schema(defaults: Mapping[str, Any]) -> probatio.Schema:
    """Return the model and transcription settings schema."""
    return probatio.Schema(_settings_fields(defaults))


def _api_key_schema() -> probatio.Schema:
    """Return the API key form schema."""
    return probatio.Schema(
        {
            probatio.Required(CONF_API_KEY): TextSelector(
                TextSelectorConfig(type=TextSelectorType.PASSWORD)
            )
        }
    )


class CohereSTTConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Cohere Speech-to-Text."""

    VERSION = 1

    async def _async_validate(self, api_key: str) -> dict[str, str]:
        """Validate the API key and return form errors."""
        client = CohereClient(
            session=async_get_clientsession(self.hass), api_key=api_key
        )
        try:
            await client.async_validate_api_key()
        except CohereAuthError:
            return {"base": "invalid_auth"}
        except CohereRateLimitError:
            return {"base": "rate_limited"}
        except CohereConnectionError:
            return {"base": "cannot_connect"}
        except CohereError:
            _LOGGER.exception("Unexpected error validating the Cohere API key")
            return {"base": "unknown"}
        return {}

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle the initial setup step."""
        errors: dict[str, str] = {}
        defaults: Mapping[str, Any] = {
            CONF_MODEL: DEFAULT_MODEL,
            CONF_LANGUAGE_MODE: DEFAULT_LANGUAGE_MODE,
            CONF_TRANSCRIPT_MODE: DEFAULT_TRANSCRIPT_MODE,
        }

        if user_input is not None:
            defaults = user_input
            api_key = user_input[CONF_API_KEY].strip()
            errors = await self._async_validate(api_key)
            if not errors:
                await self.async_set_unique_id(_unique_id(api_key))
                self._abort_if_unique_id_configured()
                return self.async_create_entry(
                    title="Cohere",
                    data={CONF_API_KEY: api_key},
                    options={
                        CONF_MODEL: user_input[CONF_MODEL],
                        CONF_LANGUAGE_MODE: user_input[CONF_LANGUAGE_MODE],
                        CONF_TRANSCRIPT_MODE: user_input[CONF_TRANSCRIPT_MODE],
                    },
                )

        schema = probatio.Schema(
            {
                probatio.Required(CONF_API_KEY): TextSelector(
                    TextSelectorConfig(type=TextSelectorType.PASSWORD)
                ),
                **_settings_fields(defaults),
            }
        )
        return self.async_show_form(
            step_id="user",
            data_schema=schema,
            errors=errors,
        )

    async def async_step_reauth(
        self, entry_data: Mapping[str, Any]
    ) -> ConfigFlowResult:
        """Handle reauthentication after an API key is rejected."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for a replacement API key."""
        errors: dict[str, str] = {}

        if user_input is not None:
            api_key = user_input[CONF_API_KEY].strip()
            errors = await self._async_validate(api_key)
            if not errors:
                unique_id = _unique_id(api_key)
                await self.async_set_unique_id(unique_id)
                self._abort_if_unique_id_configured()
                return self.async_update_reload_and_abort(
                    self._get_reauth_entry(),
                    unique_id=unique_id,
                    data_updates={CONF_API_KEY: api_key},
                )

        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=_api_key_schema(),
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(
        config_entry: CohereSTTConfigEntry,
    ) -> OptionsFlow:
        """Create the options flow."""
        return CohereSTTOptionsFlow()


class CohereSTTOptionsFlow(OptionsFlow):
    """Handle options for Cohere Speech-to-Text."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Manage the model and transcript settings."""
        if user_input is not None:
            return self.async_create_entry(data=user_input)

        return self.async_show_form(
            step_id="init",
            data_schema=_settings_schema(self.config_entry.options),
        )
