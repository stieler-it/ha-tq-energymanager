"""Data update coordinator for the tq_energymanager integration."""

import logging
from datetime import timedelta
from typing import override

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST, CONF_PASSWORD
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from tqenergymanager300 import (
    TqEnergyManagerAuthenticationError,
    TqEnergyManagerError,
    TqEnergyManagerJsonClient,
)

from .const import CONF_SERIALNUMBER, DOMAIN

_LOGGER = logging.getLogger(__name__)

SCAN_INTERVAL = timedelta(seconds=60)

type TqEnergyManagerConfigEntry = ConfigEntry[TqEnergyManagerCoordinator]


class TqEnergyManagerCoordinator(DataUpdateCoordinator[dict[str, float]]):
    """Fetch data from the TQ Energy Manager."""

    config_entry: TqEnergyManagerConfigEntry

    def __init__(
        self, hass: HomeAssistant, config_entry: TqEnergyManagerConfigEntry
    ) -> None:
        """Initialize the coordinator."""
        super().__init__(
            hass,
            _LOGGER,
            config_entry=config_entry,
            name=DOMAIN,
            update_interval=SCAN_INTERVAL,
        )
        self.client = TqEnergyManagerJsonClient(
            config_entry.data[CONF_HOST],
            config_entry.data[CONF_SERIALNUMBER],
            config_entry.data[CONF_PASSWORD],
            session=async_get_clientsession(hass),
        )

    @override
    async def _async_update_data(self) -> dict[str, float]:
        """Fetch data from the device.

        The library logs in on first use and again when the device session expired.
        """
        try:
            return await self.client.fetch_data()
        except TqEnergyManagerAuthenticationError as err:
            raise ConfigEntryAuthFailed("Invalid credentials") from err
        except TqEnergyManagerError as err:
            raise UpdateFailed(f"Error fetching data: {err}") from err
