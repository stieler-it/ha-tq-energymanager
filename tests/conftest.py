"""Fixtures for the tq_energymanager tests."""

from collections.abc import Generator
from unittest.mock import MagicMock, patch

import pytest
from homeassistant.const import CONF_HOST, CONF_MODEL, CONF_PASSWORD, CONF_TOKEN
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.tq_energymanager.const import CONF_SERIALNUMBER, DOMAIN


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations: None) -> None:
    """Enable loading the custom integration in every test."""


MOCK_DATA = {
    CONF_HOST: "192.168.1.10",
    CONF_SERIALNUMBER: "12345678",
    CONF_PASSWORD: "secret",
}

MOCK_TOKEN_DATA = {
    CONF_HOST: "192.168.1.11",
    CONF_SERIALNUMBER: "87654321",
    CONF_TOKEN: "eyJ.token",
}

MOCK_MEASUREMENTS = {
    "active_power_purchase": 123.4,
    "active_energy_purchase": 5000.0,
    "active_power_feedin": 0.0,
    "active_energy_feedin": 250.5,
    "supply_frequency": 50.01,
}


@pytest.fixture
def mock_config_entry() -> MockConfigEntry:
    """Return a mocked config entry."""
    return MockConfigEntry(
        domain=DOMAIN,
        title="Energy Manager 300",
        data=MOCK_DATA,
        unique_id=MOCK_DATA[CONF_SERIALNUMBER],
    )


@pytest.fixture
def mock_em100_entry() -> MockConfigEntry:
    """Return a mocked config entry of an EM100."""
    return MockConfigEntry(
        domain=DOMAIN,
        title="Energy Manager 100",
        data={**MOCK_DATA, CONF_MODEL: "Energy Manager 100"},
        unique_id=MOCK_DATA[CONF_SERIALNUMBER],
    )


@pytest.fixture
def mock_token_entry() -> MockConfigEntry:
    """Return a mocked config entry of an EM420."""
    return MockConfigEntry(
        domain=DOMAIN,
        title="Energy Manager 420",
        data=MOCK_TOKEN_DATA,
        unique_id=MOCK_TOKEN_DATA[CONF_SERIALNUMBER],
    )


@pytest.fixture
def mock_client() -> Generator[MagicMock]:
    """Mock the library clients of both device types."""
    with (
        patch(
            "custom_components.tq_energymanager.client.TqEnergyManagerJsonClient",
            autospec=True,
        ) as mock_class,
        patch(
            "custom_components.tq_energymanager.client.TqEnergyManagerTokenClient",
            autospec=True,
        ) as mock_token_class,
    ):
        # Both clients have the same methods, so one mock stands in for both.
        client = mock_class.return_value
        mock_token_class.return_value = client
        client.login.return_value = None
        client.fetch_data.return_value = dict(MOCK_MEASUREMENTS)
        yield client
