"""Tests for the BenQ Projector config flow."""

from unittest.mock import MagicMock

from benqprojector.benqclasses import BenQPromptTimeoutError
from benqprojector.benqconnection import BenQConnectionError
import pytest
from pytest_homeassistant.common import MockConfigEntry

from custom_components.benqprojector.const import (
    CONF_BAUD_RATE,
    CONF_INTERVAL,
    CONF_MODEL,
    CONF_SERIAL_PORT,
    CONF_TYPE_TELNET,
    DOMAIN,
)
from homeassistant.config_entries import SOURCE_USER
from homeassistant.const import CONF_HOST, CONF_MAC, CONF_PORT, CONF_TYPE
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType

from . import BAUD_RATE, HOST, MAC_ADDRESS, MODEL, SERIAL_PORT, URL

USER_INPUT = {CONF_SERIAL_PORT: SERIAL_PORT, CONF_BAUD_RATE: BAUD_RATE}
NEW_SERIAL_PORT = "/dev/ttyUSB1"


async def _start_user_flow(hass: HomeAssistant) -> str:
    """Start the user flow and return its flow ID."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "user"
    assert result["errors"] == {}
    return result["flow_id"]


# User step


@pytest.mark.usefixtures("mock_setup_entry")
async def test_user(
    hass: HomeAssistant, mock_projector_class: MagicMock, mock_projector: MagicMock
) -> None:
    """Test adding a projector which doesn't report a MAC address."""
    flow_id = await _start_user_flow(hass)

    result = await hass.config_entries.flow.async_configure(flow_id, USER_INPUT)
    await hass.async_block_till_done()

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == f"BenQ {MODEL}"
    assert result["data"] == {
        CONF_MODEL: MODEL,
        CONF_SERIAL_PORT: SERIAL_PORT,
        CONF_BAUD_RATE: BAUD_RATE,
    }
    assert result["result"].unique_id is None
    mock_projector_class.assert_called_once_with(SERIAL_PORT, BAUD_RATE)
    mock_projector.disconnect.assert_awaited_once()


@pytest.mark.usefixtures("mock_setup_entry", "mock_projector_class")
async def test_user_mac_address(hass: HomeAssistant, mock_projector: MagicMock) -> None:
    """Test adding a projector which reports its MAC address, which is its unique ID."""
    mock_projector.unique_id = MAC_ADDRESS
    flow_id = await _start_user_flow(hass)

    result = await hass.config_entries.flow.async_configure(flow_id, USER_INPUT)
    await hass.async_block_till_done()

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"][CONF_MAC] == MAC_ADDRESS
    assert result["result"].unique_id == MAC_ADDRESS


@pytest.mark.usefixtures("mock_setup_entry", "mock_projector_class")
async def test_user_cannot_connect_recovers(
    hass: HomeAssistant, mock_projector: MagicMock
) -> None:
    """Test a connection failure shows an error, and the flow can be retried."""
    mock_projector.connect.return_value = False
    flow_id = await _start_user_flow(hass)

    result = await hass.config_entries.flow.async_configure(flow_id, USER_INPUT)
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "cannot_connect"}
    mock_projector.disconnect.assert_awaited_once()

    mock_projector.connect.return_value = True
    result = await hass.config_entries.flow.async_configure(flow_id, USER_INPUT)
    await hass.async_block_till_done()
    assert result["type"] is FlowResultType.CREATE_ENTRY


@pytest.mark.usefixtures("mock_projector_class")
async def test_user_no_model_when_off(
    hass: HomeAssistant, mock_projector: MagicMock
) -> None:
    """Test a projector which is off and doesn't report its model."""
    mock_projector.model = None
    mock_projector.power_status = mock_projector.POWERSTATUS_OFF
    flow_id = await _start_user_flow(hass)

    result = await hass.config_entries.flow.async_configure(flow_id, USER_INPUT)

    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "cannot_detect_model_when_off"}


@pytest.mark.usefixtures("mock_projector_class")
@pytest.mark.parametrize(
    ("side_effect", "error"),
    [
        (BenQPromptTimeoutError(), "cannot_connect"),
        (BenQConnectionError("Connection refused"), "cannot_connect"),
        (RuntimeError("Boom"), "unknown"),
    ],
)
async def test_user_connect_error(
    hass: HomeAssistant,
    mock_projector: MagicMock,
    side_effect: Exception,
    error: str,
) -> None:
    """Test an error while connecting shows an error and closes the connection."""
    mock_projector.connect.side_effect = side_effect
    flow_id = await _start_user_flow(hass)

    result = await hass.config_entries.flow.async_configure(flow_id, USER_INPUT)

    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": error}
    mock_projector.disconnect.assert_awaited_once()


async def test_user_already_configured_port(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    mock_projector_class: MagicMock,
) -> None:
    """Test a serial port which is already configured aborts without connecting."""
    mock_config_entry.add_to_hass(hass)
    flow_id = await _start_user_flow(hass)

    result = await hass.config_entries.flow.async_configure(flow_id, USER_INPUT)

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"
    mock_projector_class.assert_not_called()


@pytest.mark.usefixtures("mock_projector_class")
async def test_user_already_configured_mac_address(
    hass: HomeAssistant, mock_projector: MagicMock
) -> None:
    """Test a projector which is already configured on another serial port aborts."""
    MockConfigEntry(
        domain=DOMAIN,
        unique_id=MAC_ADDRESS,
        data={
            CONF_MODEL: MODEL,
            CONF_SERIAL_PORT: NEW_SERIAL_PORT,
            CONF_BAUD_RATE: BAUD_RATE,
            CONF_MAC: MAC_ADDRESS,
        },
    ).add_to_hass(hass)
    mock_projector.unique_id = MAC_ADDRESS
    flow_id = await _start_user_flow(hass)

    result = await hass.config_entries.flow.async_configure(flow_id, USER_INPUT)

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"


# Reconfigure step


@pytest.mark.usefixtures("mock_setup_entry")
async def test_reconfigure(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    mock_projector_class: MagicMock,
) -> None:
    """Test changing the serial port and baud rate of a projector."""
    mock_config_entry.add_to_hass(hass)

    result = await mock_config_entry.start_reconfigure_flow(hass)
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "reconfigure"

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_SERIAL_PORT: NEW_SERIAL_PORT, CONF_BAUD_RATE: 9600}
    )
    await hass.async_block_till_done()

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reconfigure_successful"
    assert mock_config_entry.data == {
        CONF_MODEL: MODEL,
        CONF_SERIAL_PORT: NEW_SERIAL_PORT,
        CONF_BAUD_RATE: 9600,
    }
    mock_projector_class.assert_called_once_with(NEW_SERIAL_PORT, 9600)


@pytest.mark.usefixtures("mock_setup_entry", "mock_projector_class")
async def test_reconfigure_network_entry(hass: HomeAssistant) -> None:
    """Test an older entry with a host and port gets a socket url."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={
            CONF_TYPE: CONF_TYPE_TELNET,
            CONF_HOST: HOST,
            CONF_PORT: 8000,
            CONF_MODEL: MODEL,
        },
    )
    entry.add_to_hass(hass)

    result = await entry.start_reconfigure_flow(hass)
    assert result["type"] is FlowResultType.FORM
    schema_keys = {str(key): key for key in result["data_schema"].schema}
    suggested = schema_keys[CONF_SERIAL_PORT].description["suggested_value"]
    assert suggested == URL

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_SERIAL_PORT: URL, CONF_BAUD_RATE: BAUD_RATE}
    )
    await hass.async_block_till_done()

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reconfigure_successful"
    assert entry.data == {
        CONF_MODEL: MODEL,
        CONF_SERIAL_PORT: URL,
        CONF_BAUD_RATE: BAUD_RATE,
    }


async def test_reconfigure_already_configured(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    mock_projector_class: MagicMock,
) -> None:
    """Test a serial port of another entry aborts without connecting."""
    mock_config_entry.add_to_hass(hass)
    MockConfigEntry(
        domain=DOMAIN,
        data={
            CONF_MODEL: MODEL,
            CONF_SERIAL_PORT: NEW_SERIAL_PORT,
            CONF_BAUD_RATE: BAUD_RATE,
        },
    ).add_to_hass(hass)

    result = await mock_config_entry.start_reconfigure_flow(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {CONF_SERIAL_PORT: NEW_SERIAL_PORT, CONF_BAUD_RATE: BAUD_RATE},
    )

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"
    mock_projector_class.assert_not_called()


@pytest.mark.usefixtures("mock_projector_class")
@pytest.mark.parametrize(
    ("connect", "side_effect", "error"),
    [
        (False, None, "cannot_connect"),
        (True, BenQPromptTimeoutError(), "cannot_connect"),
        (True, BenQConnectionError("Connection refused"), "cannot_connect"),
        (True, RuntimeError("Boom"), "unknown"),
    ],
)
async def test_reconfigure_errors(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    mock_projector: MagicMock,
    connect: bool,
    side_effect: Exception | None,
    error: str,
) -> None:
    """Test a connection failure or unexpected error shows an error."""
    mock_config_entry.add_to_hass(hass)
    mock_projector.connect.return_value = connect
    mock_projector.connect.side_effect = side_effect

    result = await mock_config_entry.start_reconfigure_flow(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {CONF_SERIAL_PORT: NEW_SERIAL_PORT, CONF_BAUD_RATE: BAUD_RATE},
    )

    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": error}
    assert mock_config_entry.data[CONF_SERIAL_PORT] == SERIAL_PORT
    mock_projector.disconnect.assert_awaited_once()


@pytest.mark.usefixtures("mock_projector_class")
async def test_reconfigure_other_mac_address(
    hass: HomeAssistant, mock_projector: MagicMock
) -> None:
    """Test a projector with another MAC address is refused."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id=MAC_ADDRESS,
        data={
            CONF_MODEL: MODEL,
            CONF_SERIAL_PORT: SERIAL_PORT,
            CONF_BAUD_RATE: BAUD_RATE,
            CONF_MAC: MAC_ADDRESS,
        },
    )
    entry.add_to_hass(hass)
    mock_projector.unique_id = "00:11:22:dd:ee:ff"

    result = await entry.start_reconfigure_flow(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {CONF_SERIAL_PORT: NEW_SERIAL_PORT, CONF_BAUD_RATE: BAUD_RATE},
    )

    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "not_same_device"}


@pytest.mark.usefixtures("mock_setup_entry", "mock_projector_class")
@pytest.mark.parametrize(
    ("power_status", "reason", "errors"),
    [
        ("POWERSTATUS_ON", None, {"base": "not_same_device"}),
        # Some projectors report another model when off, the W2000 reports W1110
        ("POWERSTATUS_OFF", "reconfigure_successful", None),
    ],
)
async def test_reconfigure_other_model(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    mock_projector: MagicMock,
    power_status: str,
    reason: str | None,
    errors: dict[str, str] | None,
) -> None:
    """Test a projector of another model is refused, but only when it is on."""
    mock_config_entry.add_to_hass(hass)
    mock_projector.model = "W2000"
    mock_projector.power_status = getattr(mock_projector, power_status)

    result = await mock_config_entry.start_reconfigure_flow(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {CONF_SERIAL_PORT: NEW_SERIAL_PORT, CONF_BAUD_RATE: BAUD_RATE},
    )
    await hass.async_block_till_done()

    if errors:
        assert result["type"] is FlowResultType.FORM
        assert result["errors"] == errors
    else:
        assert result["type"] is FlowResultType.ABORT
        assert result["reason"] == reason


# Options


@pytest.mark.usefixtures("mock_setup_entry")
async def test_options(hass: HomeAssistant, mock_config_entry: MockConfigEntry) -> None:
    """Test changing the polling interval."""
    mock_config_entry.add_to_hass(hass)

    result = await hass.config_entries.options.async_init(mock_config_entry.entry_id)
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "init"

    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {CONF_INTERVAL: 10}
    )
    await hass.async_block_till_done()

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert mock_config_entry.options == {CONF_INTERVAL: 10}
