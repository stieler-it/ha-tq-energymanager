"""Data update coordinator for the tq_energymanager integration."""

import logging
from datetime import timedelta
from typing import override

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.debounce import Debouncer
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from tqenergymanager import (
    TqEnergyManagerAuthenticationError,
    TqEnergyManagerError,
)

from .client import create_client
from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)

SCAN_INTERVAL = timedelta(seconds=60)

# Home Assistant's default of 10 seconds would slow down automations that call
# homeassistant.update_entity every few seconds.
REQUEST_REFRESH_COOLDOWN = 2.0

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
            request_refresh_debouncer=Debouncer(
                hass, _LOGGER, cooldown=REQUEST_REFRESH_COOLDOWN, immediate=True
            ),
        )
        self.client = create_client(hass, config_entry.data)

    @override
    async def _async_update_data(self) -> dict[str, float]:
        """Fetch data from the device.

        The library logs in on first use and again when the device session expired.
        """
        try:
            return await self.client.fetch_data()
        except TqEnergyManagerAuthenticationError as err:
            raise ConfigEntryAuthFailed(
                translation_domain=DOMAIN, translation_key="invalid_auth"
            ) from err
        except TqEnergyManagerError as err:
            raise UpdateFailed(
                translation_domain=DOMAIN,
                translation_key="update_failed",
                translation_placeholders={"error": str(err)},
            ) from err
