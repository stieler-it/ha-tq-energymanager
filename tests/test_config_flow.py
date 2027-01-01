"""Test the tq_energymanager config flow."""

import socket
from dataclasses import replace
from unittest.mock import MagicMock, patch

import pytest
from homeassistant.config_entries import SOURCE_SSDP, SOURCE_USER
from homeassistant.const import CONF_HOST, CONF_MODEL, CONF_PASSWORD, CONF_TOKEN
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers.service_info.ssdp import ATTR_UPNP_SERIAL, SsdpServiceInfo
from homeassistant.loader import async_get_ssdp
from pytest_homeassistant_custom_component.common import MockConfigEntry
from tqenergymanager import (
    TqEnergyManagerAuthenticationError,
    TqEnergyManagerConnectionError,
    TqEnergyManagerResponseError,
)

from custom_components.tq_energymanager.const import CONF_SERIALNUMBER, DOMAIN

from .conftest import MOCK_DATA, MOCK_TOKEN_DATA

SSDP_INFO = SsdpServiceInfo(
    ssdp_usn="mock_usn",
    ssdp_st="upnp:rootdevice",
    ssdp_location="http://192.168.1.20:80/description.xml",
    upnp={ATTR_UPNP_SERIAL: "12345678"},
)


async def start_user_flow(hass: HomeAssistant, device: str) -> str:
    """Start a user flow, choose the device type and return the flow id."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    assert result["type"] is FlowResultType.MENU
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": device}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == device
    return result["flow_id"]


@pytest.mark.parametrize(
    ("device", "model"),
    [
        ("em100", "Energy Manager 100"),
        ("em210", "Energy Manager 210"),
        ("em300", "Energy Manager 300"),
    ],
)
async def test_user_flow(
    hass: HomeAssistant, mock_client: MagicMock, device: str, model: str
) -> None:
    """Test a successful user flow."""
    flow_id = await start_user_flow(hass, device)
    result = await hass.config_entries.flow.async_configure(flow_id, MOCK_DATA)

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == model
    assert result["data"] == {**MOCK_DATA, CONF_MODEL: model}
    assert result["result"].unique_id == MOCK_DATA[CONF_SERIALNUMBER]


@pytest.mark.parametrize(
    ("side_effect", "error"),
    [
        (TqEnergyManagerConnectionError, "cannot_connect"),
        (TqEnergyManagerResponseError, "cannot_connect"),
        (TqEnergyManagerAuthenticationError, "invalid_auth"),
        (RuntimeError, "unknown"),
    ],
)
async def test_user_flow_errors(
    hass: HomeAssistant,
    mock_client: MagicMock,
    caplog: pytest.LogCaptureFixture,
    side_effect: type[Exception],
    error: str,
) -> None:
    """Test errors in the user flow and recovery afterwards."""
    mock_client.fetch_data.side_effect = side_effect

    flow_id = await start_user_flow(hass, "em300")
    result = await hass.config_entries.flow.async_configure(flow_id, MOCK_DATA)
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": error}
    assert "custom_components.tq_energymanager.config_flow" in caplog.text

    mock_client.fetch_data.side_effect = None
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], MOCK_DATA
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY


async def test_user_flow_already_configured(
    hass: HomeAssistant,
    mock_client: MagicMock,
    mock_config_entry: MockConfigEntry,
) -> None:
    """Test the user flow aborts for an already configured device."""
    mock_config_entry.add_to_hass(hass)

    flow_id = await start_user_flow(hass, "em300")
    result = await hass.config_entries.flow.async_configure(flow_id, MOCK_DATA)

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"


async def test_ssdp_flow(hass: HomeAssistant, mock_client: MagicMock) -> None:
    """Test a successful discovery flow."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_SSDP}, data=SSDP_INFO
    )
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "ssdp_user"

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {CONF_PASSWORD: "secret"},
    )

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"] == {
        CONF_HOST: "192.168.1.20",
        CONF_SERIALNUMBER: "12345678",
        CONF_PASSWORD: "secret",
        CONF_MODEL: "Energy Manager 300",
    }
    assert result["result"].unique_id == "12345678"


async def test_ssdp_flow_error_and_recovery(
    hass: HomeAssistant, mock_client: MagicMock
) -> None:
    """Test an error in the discovery flow and recovery afterwards."""
    mock_client.fetch_data.side_effect = TqEnergyManagerAuthenticationError

    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_SSDP}, data=SSDP_INFO
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {CONF_PASSWORD: "wrong"},
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "invalid_auth"}

    mock_client.fetch_data.side_effect = None
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {CONF_PASSWORD: "secret"},
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY


async def test_ssdp_flow_missing_information(hass: HomeAssistant) -> None:
    """Test the discovery flow aborts without serial number."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={"source": SOURCE_SSDP},
        data=SsdpServiceInfo(
            ssdp_usn="mock_usn",
            ssdp_st="upnp:rootdevice",
            ssdp_location="http://192.168.1.20:80/description.xml",
            upnp={},
        ),
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "cannot_connect"


async def test_ssdp_flow_updates_host(
    hass: HomeAssistant,
    mock_client: MagicMock,
    mock_config_entry: MockConfigEntry,
) -> None:
    """Test discovery of a configured device updates its host."""
    mock_config_entry.add_to_hass(hass)

    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_SSDP}, data=SSDP_INFO
    )

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"
    assert mock_config_entry.data[CONF_HOST] == "192.168.1.20"


@pytest.mark.parametrize(
    ("side_effect", "error"),
    [
        (TqEnergyManagerResponseError, "cannot_connect"),
        (TqEnergyManagerAuthenticationError, "invalid_auth"),
    ],
)
async def test_reauth_flow(
    hass: HomeAssistant,
    mock_client: MagicMock,
    mock_config_entry: MockConfigEntry,
    side_effect: type[Exception],
    error: str,
) -> None:
    """Test the reauth flow, including an error and the recovery."""
    mock_config_entry.add_to_hass(hass)

    result = await mock_config_entry.start_reauth_flow(hass)
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "reauth_confirm"

    mock_client.fetch_data.side_effect = side_effect
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_PASSWORD: "new"}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": error}

    mock_client.fetch_data.side_effect = None
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_PASSWORD: "new"}
    )

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reauth_successful"
    assert mock_config_entry.data[CONF_PASSWORD] == "new"


async def test_em420_flow(hass: HomeAssistant, mock_client: MagicMock) -> None:
    """Test setting up an EM420, including a rejected token."""
    flow_id = await start_user_flow(hass, "em420")

    mock_client.fetch_data.side_effect = TqEnergyManagerAuthenticationError
    result = await hass.config_entries.flow.async_configure(flow_id, MOCK_TOKEN_DATA)
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "em420"
    assert result["errors"] == {"base": "invalid_auth"}

    mock_client.fetch_data.side_effect = None
    result = await hass.config_entries.flow.async_configure(flow_id, MOCK_TOKEN_DATA)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Energy Manager 420"
    assert result["data"] == {**MOCK_TOKEN_DATA, CONF_MODEL: "Energy Manager 420"}
    assert result["result"].unique_id == MOCK_TOKEN_DATA[CONF_SERIALNUMBER]


async def test_em420_reauth_flow(
    hass: HomeAssistant,
    mock_client: MagicMock,
    mock_token_entry: MockConfigEntry,
) -> None:
    """Test the reauth flow of an EM420 asks for a token."""
    mock_token_entry.add_to_hass(hass)

    result = await mock_token_entry.start_reauth_flow(hass)
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "reauth_token"

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_TOKEN: "new"}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reauth_successful"
    assert mock_token_entry.data == {**MOCK_TOKEN_DATA, CONF_TOKEN: "new"}


# As announced by an EM420 with software 3.5.0
EM420_SSDP_INFO = SsdpServiceInfo(
    ssdp_usn="uuid:mock-uuid::upnp:rootdevice",
    ssdp_st="upnp:rootdevice",
    ssdp_location="http://192.168.1.21:41826/mock-uuid.xml",
    ssdp_server="Linux/6.12.11-em-g8660c1d47f4d UPnP/1.0 GUPnP/1.6.6",
    upnp={
        "deviceType": "urn:schemas-upnp-org:device:Basic:1",
        "friendlyName": "EM420-87654321",
        "manufacturer": "TQ-Systems GmbH",
        "manufacturerURL": "https://www.tq-group.com/",
        "modelName": "Energy Manager 420",
        "UDN": "uuid:mock-uuid",
        "serialNumber": "87654321",
        "presentationURL": "http://192.168.1.21/",
    },
)


async def test_em420_matches_manifest(hass: HomeAssistant) -> None:
    """Test Home Assistant assigns the announcement to this integration."""
    matchers = (await async_get_ssdp(hass))[DOMAIN]
    assert any(EM420_SSDP_INFO.upnp.items() >= matcher.items() for matcher in matchers)


async def test_em420_ssdp_flow(hass: HomeAssistant, mock_client: MagicMock) -> None:
    """Test a discovered EM420 only asks for the token."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_SSDP}, data=EM420_SSDP_INFO
    )
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "ssdp_em420"

    mock_client.fetch_data.side_effect = TqEnergyManagerAuthenticationError
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_TOKEN: "wrong"}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "ssdp_em420"
    assert result["errors"] == {"base": "invalid_auth"}

    mock_client.fetch_data.side_effect = None
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_TOKEN: "eyJ.token"}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Energy Manager 420"
    assert result["data"] == {
        CONF_HOST: "192.168.1.21",
        CONF_SERIALNUMBER: "87654321",
        CONF_TOKEN: "eyJ.token",
        CONF_MODEL: "Energy Manager 420",
    }
    assert result["result"].unique_id == "87654321"


async def test_em420_ssdp_flow_already_configured(
    hass: HomeAssistant,
    mock_client: MagicMock,
    mock_token_entry: MockConfigEntry,
) -> None:
    """Test discovery of an EM420 that was set up by hand updates its host."""
    mock_token_entry.add_to_hass(hass)

    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_SSDP}, data=EM420_SSDP_INFO
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"
    assert mock_token_entry.data[CONF_HOST] == "192.168.1.21"


@pytest.mark.parametrize(
    ("entry_fixture", "step_id", "secret_key"),
    [
        ("mock_config_entry", "reconfigure_password", CONF_PASSWORD),
        ("mock_token_entry", "reconfigure_token", CONF_TOKEN),
    ],
)
@pytest.mark.parametrize("secret", [{}, {"secret": ""}, {"secret": "new"}])
async def test_reconfigure_flow(
    hass: HomeAssistant,
    mock_client: MagicMock,
    request: pytest.FixtureRequest,
    entry_fixture: str,
    step_id: str,
    secret_key: str,
    secret: dict[str, str],
) -> None:
    """Test changing the host, with and without a new password or token."""
    entry: MockConfigEntry = request.getfixturevalue(entry_fixture)
    old_data = dict(entry.data)
    entry.add_to_hass(hass)

    result = await entry.start_reconfigure_flow(hass)
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == step_id
    suggested = {
        str(key): key.description["suggested_value"]
        for key in result["data_schema"].schema
        if key.description
    }
    assert suggested == {CONF_HOST: old_data[CONF_HOST]}

    user_input = {CONF_HOST: "192.168.1.99"}
    if "secret" in secret:
        user_input[secret_key] = secret["secret"]
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], user_input
    )
    await hass.async_block_till_done()

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reconfigure_successful"
    assert entry.data == {
        **old_data,
        CONF_HOST: "192.168.1.99",
        secret_key: secret.get("secret") or old_data[secret_key],
    }


@pytest.mark.parametrize(
    ("side_effect", "error"),
    [
        (TqEnergyManagerConnectionError, "cannot_connect"),
        (TqEnergyManagerAuthenticationError, "invalid_auth"),
        (RuntimeError, "unknown"),
    ],
)
async def test_reconfigure_flow_errors(
    hass: HomeAssistant,
    mock_client: MagicMock,
    mock_config_entry: MockConfigEntry,
    side_effect: type[Exception],
    error: str,
) -> None:
    """Test a failed reconfiguration keeps the entry, and the recovery."""
    mock_config_entry.add_to_hass(hass)
    result = await mock_config_entry.start_reconfigure_flow(hass)

    mock_client.fetch_data.side_effect = side_effect
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_HOST: "192.168.1.99"}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": error}
    assert mock_config_entry.data == MOCK_DATA

    mock_client.fetch_data.side_effect = None
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_HOST: "192.168.1.99"}
    )
    await hass.async_block_till_done()
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reconfigure_successful"
    assert mock_config_entry.data == {**MOCK_DATA, CONF_HOST: "192.168.1.99"}


@pytest.mark.parametrize(
    ("host", "announcements", "different"),
    [
        ("192.168.1.21", [("192.168.1.21", "11111111")], True),
        ("em420.local", [("192.168.1.21", "11111111")], True),
        ("192.168.1.21", [("192.168.1.21", "87654321")], False),
        # The announcement of a device that had the address before
        (
            "192.168.1.21",
            [("192.168.1.21", "11111111"), ("192.168.1.21", "87654321")],
            False,
        ),
        # Nothing known about the new host
        ("192.168.1.21", [("192.168.1.50", "11111111")], False),
        ("192.168.1.21", [], False),
        ("unknown.local", [("192.168.1.21", "11111111")], False),
    ],
)
async def test_reconfigure_em420_checks_serial_number(
    hass: HomeAssistant,
    mock_client: MagicMock,
    mock_token_entry: MockConfigEntry,
    host: str,
    announcements: list[tuple[str, str]],
    different: bool,
) -> None:
    """Test a different EM420 is refused if its announcement is known."""
    hass.config.components.add("ssdp")
    mock_token_entry.add_to_hass(hass)
    infos = [
        replace(
            EM420_SSDP_INFO,
            ssdp_location=f"http://{address}:41826/mock-uuid.xml",
            upnp={**EM420_SSDP_INFO.upnp, ATTR_UPNP_SERIAL: serial},
        )
        for address, serial in announcements
    ]

    async def getaddrinfo(name: str, *args: object, **kwargs: object) -> list[tuple]:
        if name == "unknown.local":
            raise socket.gaierror
        address = "192.168.1.21" if name == "em420.local" else name
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (address, 0))]

    result = await mock_token_entry.start_reconfigure_flow(hass)
    with (
        patch.object(hass.loop, "getaddrinfo", getaddrinfo),
        patch(
            "custom_components.tq_energymanager.config_flow.ssdp"
            ".async_get_discovery_info_by_st",
            return_value=infos,
        ),
    ):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {CONF_HOST: host, CONF_TOKEN: "new"}
        )

        if different:
            assert result["type"] is FlowResultType.FORM
            assert result["errors"] == {"base": "different_device"}
            assert mock_token_entry.data == MOCK_TOKEN_DATA

            # Recover by entering another host
            result = await hass.config_entries.flow.async_configure(
                result["flow_id"], {CONF_HOST: "192.168.1.11"}
            )
    await hass.async_block_till_done()

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reconfigure_successful"
