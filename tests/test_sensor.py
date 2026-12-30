"""Test the tq_energymanager sensors."""

from unittest.mock import MagicMock

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr, entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.tq_energymanager.const import DOMAIN


@pytest.mark.parametrize(
    ("entity_id", "key", "state", "unit"),
    [
        ("purchase_active_power", "active_power_purchase", "123.4", "W"),
        ("purchase_active_energy", "active_energy_purchase", "5000.0", "Wh"),
        ("feed_in_active_power", "active_power_feedin", "0.0", "W"),
        ("feed_in_active_energy", "active_energy_feedin", "250.5", "Wh"),
        ("supply_frequency", "supply_frequency", "50.01", "Hz"),
    ],
)
async def test_sensors(
    hass: HomeAssistant,
    entity_registry: er.EntityRegistry,
    device_registry: dr.DeviceRegistry,
    mock_client: MagicMock,
    mock_config_entry: MockConfigEntry,
    entity_id: str,
    key: str,
    state: str,
    unit: str,
) -> None:
    """Test the sensor states, unique ids and the device."""
    mock_config_entry.add_to_hass(hass)
    await hass.config_entries.async_setup(mock_config_entry.entry_id)
    await hass.async_block_till_done()

    entity_id = f"sensor.energy_manager_300_{entity_id}"
    sensor = hass.states.get(entity_id)
    assert sensor is not None
    assert sensor.state == state
    assert sensor.attributes["unit_of_measurement"] == unit

    entry = entity_registry.async_get(entity_id)
    assert entry.unique_id == f"12345678_{key}"

    device = device_registry.async_get_device_by_identifier(
        (DOMAIN, "12345678"), mock_config_entry.entry_id
    )
    assert device is not None
    assert device.manufacturer == "TQ-Automation"
    assert device.serial_number == "12345678"


async def test_frequency_display_precision(
    hass: HomeAssistant,
    entity_registry: er.EntityRegistry,
    mock_client: MagicMock,
    mock_config_entry: MockConfigEntry,
) -> None:
    """Test the frequency suggests three decimal places."""
    mock_config_entry.add_to_hass(hass)
    await hass.config_entries.async_setup(mock_config_entry.entry_id)
    await hass.async_block_till_done()

    entry = entity_registry.async_get("sensor.energy_manager_300_supply_frequency")
    assert entry.options["sensor"]["suggested_display_precision"] == 3


async def test_em420_device(
    hass: HomeAssistant,
    device_registry: dr.DeviceRegistry,
    mock_client: MagicMock,
    mock_token_entry: MockConfigEntry,
) -> None:
    """Test the sensors and the device of an EM420."""
    mock_token_entry.add_to_hass(hass)
    await hass.config_entries.async_setup(mock_token_entry.entry_id)
    await hass.async_block_till_done()

    sensor = hass.states.get("sensor.energy_manager_420_purchase_active_power")
    assert sensor.state == "123.4"

    device = device_registry.async_get_device_by_identifier(
        (DOMAIN, "87654321"), mock_token_entry.entry_id
    )
    assert device.model == "Energy Manager 420"


async def test_em100_has_no_feed_in_sensors(
    hass: HomeAssistant,
    device_registry: dr.DeviceRegistry,
    mock_client: MagicMock,
    mock_em100_entry: MockConfigEntry,
) -> None:
    """Test an EM100 only gets sensors for the values it measures."""
    mock_client.fetch_data.return_value = {
        "active_power_purchase": 123.4,
        "active_energy_purchase": 5000.0,
        "supply_frequency": 50.01,
    }
    mock_em100_entry.add_to_hass(hass)
    await hass.config_entries.async_setup(mock_em100_entry.entry_id)
    await hass.async_block_till_done()

    assert set(hass.states.async_entity_ids("sensor")) == {
        "sensor.energy_manager_100_purchase_active_power",
        "sensor.energy_manager_100_purchase_active_energy",
        "sensor.energy_manager_100_supply_frequency",
    }

    device = device_registry.async_get_device_by_identifier(
        (DOMAIN, "12345678"), mock_em100_entry.entry_id
    )
    assert device.model == "Energy Manager 100"
