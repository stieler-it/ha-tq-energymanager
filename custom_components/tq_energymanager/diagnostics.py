"""Diagnostics support for the tq_energymanager integration."""

from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.const import CONF_HOST, CONF_PASSWORD, CONF_TOKEN
from homeassistant.core import HomeAssistant

from .const import CONF_SERIALNUMBER
from .coordinator import TqEnergyManagerConfigEntry

# The default hostname of a device can contain its serial number.
TO_REDACT = {CONF_HOST, CONF_PASSWORD, CONF_SERIALNUMBER, CONF_TOKEN}


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: TqEnergyManagerConfigEntry
) -> dict[str, Any]:
    """Return diagnostics for a config entry."""
    coordinator = entry.runtime_data
    # Only the type of the error, because its message contains the host.
    cause = coordinator.last_exception and coordinator.last_exception.__cause__
    return {
        "entry_data": async_redact_data(entry.data, TO_REDACT),
        "last_update_success": coordinator.last_update_success,
        "last_error": type(cause).__name__ if cause else None,
        "measurements": coordinator.data,
    }
