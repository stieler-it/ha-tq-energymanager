"""Create the library client for a device."""

from collections.abc import Mapping
from typing import Any

from homeassistant.const import CONF_HOST, CONF_PASSWORD, CONF_TOKEN
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from tqenergymanager import TqEnergyManagerJsonClient, TqEnergyManagerTokenClient

from .const import CONF_SERIALNUMBER

type TqEnergyManagerClient = TqEnergyManagerJsonClient | TqEnergyManagerTokenClient


def create_client(
    hass: HomeAssistant, data: Mapping[str, Any]
) -> TqEnergyManagerClient:
    """Create the client that matches the config entry data.

    The EM420 is set up with an access token, all other models with a password.
    """
    session = async_get_clientsession(hass)
    if CONF_TOKEN in data:
        return TqEnergyManagerTokenClient(
            data[CONF_HOST], data[CONF_TOKEN], session=session
        )
    return TqEnergyManagerJsonClient(
        data[CONF_HOST],
        data[CONF_SERIALNUMBER],
        data[CONF_PASSWORD],
        session=session,
    )
