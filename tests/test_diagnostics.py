"""Test the tq_energymanager diagnostics."""

import json
from unittest.mock import MagicMock

import pytest
from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.components.diagnostics import (
    get_diagnostics_for_config_entry,
)
from pytest_homeassistant_custom_component.typing import ClientSessionGenerator
from tqenergymanager import TqEnergyManagerConnectionError

from .conftest import MOCK_MEASUREMENTS


@pytest.mark.parametrize("entry_fixture", ["mock_config_entry", "mock_token_entry"])
async def test_diagnostics(
    hass: HomeAssistant,
    hass_client: ClientSessionGenerator,
    mock_client: MagicMock,
    request: pytest.FixtureRequest,
    entry_fixture: str,
) -> None:
    """Test the diagnostics contain the measurements but no private data."""
    entry: MockConfigEntry = request.getfixturevalue(entry_fixture)
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    result = await get_diagnostics_for_config_entry(hass, hass_client, entry)
    assert result == {
        "entry_data": dict.fromkeys(entry.data, "**REDACTED**"),
        "last_update_success": True,
        "last_error": None,
        "measurements": MOCK_MEASUREMENTS,
    }

    mock_client.fetch_data.side_effect = TqEnergyManagerConnectionError(
        f"Error communicating with {entry.data['host']}"
    )
    await entry.runtime_data.async_refresh()

    result = await get_diagnostics_for_config_entry(hass, hass_client, entry)
    assert result["last_update_success"] is False
    assert result["last_error"] == "TqEnergyManagerConnectionError"
    for value in entry.data.values():
        assert value not in json.dumps(result)
