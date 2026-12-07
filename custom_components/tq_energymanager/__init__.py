"""The TQ-Automation Energy Manager integration."""

from homeassistant.core import HomeAssistant

from .coordinator import TqEnergyManagerConfigEntry, TqEnergyManagerCoordinator

PLATFORMS = ["sensor"]


async def async_setup_entry(
    hass: HomeAssistant, entry: TqEnergyManagerConfigEntry
) -> bool:
    """Set up tq_energymanager from a config entry."""
    coordinator = TqEnergyManagerCoordinator(hass, entry)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(
    hass: HomeAssistant, entry: TqEnergyManagerConfigEntry
) -> bool:
    """Unload a config entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
