"""Config flow for tq_energymanager integration."""

import logging
import socket
from collections.abc import Mapping
from typing import Any, override
from urllib.parse import urlparse

import probatio
from homeassistant.components import ssdp
from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_HOST, CONF_MODEL, CONF_PASSWORD, CONF_TOKEN
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.selector import (
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)
from homeassistant.helpers.service_info.ssdp import (
    ATTR_UPNP_MODEL_NAME,
    ATTR_UPNP_SERIAL,
    SsdpServiceInfo,
)
from tqenergymanager import (
    TqEnergyManagerAuthenticationError,
    TqEnergyManagerError,
)

from .client import create_client
from .const import (
    CONF_SERIALNUMBER,
    DOMAIN,
    MODEL_EM100,
    MODEL_EM210,
    MODEL_EM300,
    MODEL_EM420,
)

_LOGGER = logging.getLogger(__name__)

PASSWORD_SELECTOR = TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD))

STEP_SERIAL_DATA_SCHEMA = probatio.Schema(
    {
        probatio.Required(CONF_HOST): str,
        probatio.Required(CONF_SERIALNUMBER): str,
        probatio.Required(CONF_PASSWORD): PASSWORD_SELECTOR,
    }
)

STEP_EM420_DATA_SCHEMA = probatio.Schema(
    {
        probatio.Required(CONF_HOST): str,
        probatio.Required(CONF_SERIALNUMBER): str,
        probatio.Required(CONF_TOKEN): PASSWORD_SELECTOR,
    }
)

STEP_PASSWORD_DATA_SCHEMA = probatio.Schema(
    {probatio.Required(CONF_PASSWORD): PASSWORD_SELECTOR}
)

RECONFIGURE_PASSWORD_SCHEMA = probatio.Schema(
    {
        probatio.Required(CONF_HOST): str,
        probatio.Optional(CONF_PASSWORD): PASSWORD_SELECTOR,
    }
)

RECONFIGURE_TOKEN_SCHEMA = probatio.Schema(
    {
        probatio.Required(CONF_HOST): str,
        probatio.Optional(CONF_TOKEN): PASSWORD_SELECTOR,
    }
)

STEP_TOKEN_DATA_SCHEMA = probatio.Schema(
    {probatio.Required(CONF_TOKEN): PASSWORD_SELECTOR}
)


async def validate_input(hass: HomeAssistant, data: Mapping[str, Any]) -> None:
    """Validate the user input allows us to read data.

    Raises CannotConnect or InvalidAuth.
    """
    client = create_client(hass, data)

    try:
        await client.fetch_data()
    except TqEnergyManagerAuthenticationError as exc:
        raise InvalidAuth from exc
    except TqEnergyManagerError as exc:
        raise CannotConnect from exc


class TqEnergyManagerConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for tq_energymanager."""

    VERSION = 1

    def __init__(self) -> None:
        """Initialize the config flow."""
        self._ssdp_info: dict[str, str] = {}

    async def _async_validate(self, data: Mapping[str, Any]) -> str | None:
        """Validate the data and return an error key, or None if it is valid."""
        try:
            await validate_input(self.hass, data)
        except CannotConnect as err:
            _LOGGER.warning(
                "Cannot read data from %s: %s", data[CONF_HOST], err.__cause__
            )
            return "cannot_connect"
        except InvalidAuth as err:
            _LOGGER.warning(
                "Authentication failed for %s: %s", data[CONF_HOST], err.__cause__
            )
            return "invalid_auth"
        except Exception:
            _LOGGER.exception("Unexpected exception")
            return "unknown"
        return None

    @override
    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Let the user choose the device type."""
        return self.async_show_menu(
            step_id="user", menu_options=["em100", "em210", "em300", "em420"]
        )

    async def async_step_em100(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Set up an EM100 with its serial number and password."""
        return await self._async_step_device(
            "em100", STEP_SERIAL_DATA_SCHEMA, MODEL_EM100, user_input
        )

    async def async_step_em210(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Set up an EM210 with its serial number and password."""
        return await self._async_step_device(
            "em210", STEP_SERIAL_DATA_SCHEMA, MODEL_EM210, user_input
        )

    async def async_step_em300(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Set up an EM300 with its serial number and password."""
        return await self._async_step_device(
            "em300", STEP_SERIAL_DATA_SCHEMA, MODEL_EM300, user_input
        )

    async def async_step_em420(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Set up an EM420 with an access token."""
        return await self._async_step_device(
            "em420", STEP_EM420_DATA_SCHEMA, MODEL_EM420, user_input
        )

    async def _async_step_device(
        self,
        step_id: str,
        schema: probatio.Schema,
        model: str,
        user_input: dict[str, Any] | None,
    ) -> ConfigFlowResult:
        """Ask for the connection details and create the entry."""
        errors: dict[str, str] = {}

        if user_input is not None:
            await self.async_set_unique_id(user_input[CONF_SERIALNUMBER])
            self._abort_if_unique_id_configured()

            if error := await self._async_validate(user_input):
                errors["base"] = error
            else:
                return self.async_create_entry(
                    title=model, data={**user_input, CONF_MODEL: model}
                )

        return self.async_show_form(
            step_id=step_id,
            data_schema=self.add_suggested_values_to_schema(schema, user_input),
            errors=errors,
        )

    @override
    async def async_step_ssdp(
        self, discovery_info: SsdpServiceInfo
    ) -> ConfigFlowResult:
        """Handle the SSDP discovery step."""
        _LOGGER.debug("async_step_ssdp: discovery_info: %s", discovery_info)

        host = urlparse(discovery_info.ssdp_location).hostname
        serial_number = discovery_info.upnp.get(ATTR_UPNP_SERIAL)
        if host is None or serial_number is None:
            return self.async_abort(reason="cannot_connect")

        await self.async_set_unique_id(serial_number)
        self._abort_if_unique_id_configured(updates={CONF_HOST: host})

        # Remember for next step
        self._ssdp_info = {
            CONF_HOST: str(host),
            CONF_SERIALNUMBER: str(serial_number),
        }

        if discovery_info.upnp.get(ATTR_UPNP_MODEL_NAME) == MODEL_EM420:
            return await self.async_step_ssdp_em420()
        return await self.async_step_ssdp_user()

    async def async_step_ssdp_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for the password of a discovered EM300."""
        return await self._async_step_discovered(
            "ssdp_user", STEP_PASSWORD_DATA_SCHEMA, MODEL_EM300, user_input
        )

    async def async_step_ssdp_em420(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for the access token of a discovered EM420."""
        return await self._async_step_discovered(
            "ssdp_em420", STEP_TOKEN_DATA_SCHEMA, MODEL_EM420, user_input
        )

    async def _async_step_discovered(
        self,
        step_id: str,
        schema: probatio.Schema,
        model: str,
        user_input: dict[str, Any] | None,
    ) -> ConfigFlowResult:
        """Ask for the password or token and create the entry."""
        errors: dict[str, str] = {}

        if user_input is not None:
            config_data = {**self._ssdp_info, **user_input}
            if error := await self._async_validate(config_data):
                errors["base"] = error
            else:
                return self.async_create_entry(
                    title=model, data={**config_data, CONF_MODEL: model}
                )

        return self.async_show_form(
            step_id=step_id,
            data_schema=schema,
            errors=errors,
        )

    async def async_step_reauth(
        self, entry_data: Mapping[str, Any]
    ) -> ConfigFlowResult:
        """Handle re-authentication when the credentials are no longer valid."""
        if CONF_TOKEN in entry_data:
            return await self.async_step_reauth_token()
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for the new password."""
        return await self._async_step_new_secret(
            "reauth_confirm", STEP_PASSWORD_DATA_SCHEMA, user_input
        )

    async def async_step_reauth_token(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for a new access token."""
        return await self._async_step_new_secret(
            "reauth_token", STEP_TOKEN_DATA_SCHEMA, user_input
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Let the user change the host and the password or token."""
        if CONF_TOKEN in self._get_reconfigure_entry().data:
            return await self.async_step_reconfigure_token(user_input)
        return await self.async_step_reconfigure_password(user_input)

    async def async_step_reconfigure_password(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for the host and optionally a new password."""
        return await self._async_step_change_connection(
            "reconfigure_password", RECONFIGURE_PASSWORD_SCHEMA, user_input
        )

    async def async_step_reconfigure_token(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for the host and optionally a new access token."""
        return await self._async_step_change_connection(
            "reconfigure_token", RECONFIGURE_TOKEN_SCHEMA, user_input
        )

    async def _async_is_other_em420(self, host: str, serial_number: str) -> bool:
        """Return whether only EM420 with other serial numbers announced this host.

        The API does not tell the serial number, so this relies on SSDP. Without an
        announcement from the host, the device cannot be checked.
        """
        if "ssdp" not in self.hass.config.components:
            return False
        try:
            addresses = {
                info[4][0]
                for info in await self.hass.loop.getaddrinfo(
                    host, None, family=socket.AF_INET
                )
            }
        except OSError:
            return False
        announced = {
            info.upnp.get(ATTR_UPNP_SERIAL)
            for info in await ssdp.async_get_discovery_info_by_st(
                self.hass, "upnp:rootdevice"
            )
            if info.upnp.get(ATTR_UPNP_MODEL_NAME) == MODEL_EM420
            and urlparse(info.ssdp_location).hostname in addresses
        } - {None}
        return bool(announced) and serial_number not in announced

    async def _async_step_change_connection(
        self,
        step_id: str,
        schema: probatio.Schema,
        user_input: dict[str, Any] | None,
    ) -> ConfigFlowResult:
        """Validate the new connection details and update the entry.

        The serial number cannot be changed, because it identifies the device. A
        secret that is left empty stays as it is.
        """
        errors: dict[str, str] = {}
        entry = self._get_reconfigure_entry()

        if user_input is not None:
            updates = {key: value for key, value in user_input.items() if value}
            if CONF_TOKEN in entry.data and await self._async_is_other_em420(
                user_input[CONF_HOST], entry.data[CONF_SERIALNUMBER]
            ):
                errors["base"] = "different_device"
            elif error := await self._async_validate({**entry.data, **updates}):
                errors["base"] = error
            else:
                return self.async_update_reload_and_abort(entry, data_updates=updates)

        suggested = user_input or {CONF_HOST: entry.data[CONF_HOST]}
        return self.async_show_form(
            step_id=step_id,
            data_schema=self.add_suggested_values_to_schema(schema, suggested),
            errors=errors,
        )

    async def _async_step_new_secret(
        self,
        step_id: str,
        schema: probatio.Schema,
        user_input: dict[str, Any] | None,
    ) -> ConfigFlowResult:
        """Validate the new password or token and update the entry."""
        errors: dict[str, str] = {}
        entry = self._get_reauth_entry()

        if user_input is not None:
            new_data = {**entry.data, **user_input}
            if error := await self._async_validate(new_data):
                errors["base"] = error
            else:
                return self.async_update_reload_and_abort(entry, data=new_data)

        return self.async_show_form(
            step_id=step_id,
            data_schema=schema,
            errors=errors,
        )


class CannotConnect(HomeAssistantError):
    """Error to indicate we cannot connect."""


class InvalidAuth(HomeAssistantError):
    """Error to indicate there is invalid auth."""
