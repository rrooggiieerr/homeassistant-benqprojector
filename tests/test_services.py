"""Tests for the BenQ Projector services."""

from unittest.mock import MagicMock

from benqprojector.benqclasses import BenQTooBusyError
import pytest
from pytest_homeassistant.common import MockConfigEntry

from custom_components.benqprojector.const import DOMAIN
from homeassistant.const import CONF_DEVICE_ID
from homeassistant.core import HomeAssistant, ServiceResponse
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import device_registry as dr

from . import setup_integration


@pytest.fixture
async def device_id(
    hass: HomeAssistant,
    device_registry: dr.DeviceRegistry,
    mock_config_entry: MockConfigEntry,
) -> str:
    """Set up the integration and return the device ID of the projector."""
    await setup_integration(hass, mock_config_entry)
    device = device_registry.async_get_or_create(
        config_entry_id=mock_config_entry.entry_id,
        identifiers={(DOMAIN, mock_config_entry.entry_id)},
    )
    return device.id


async def _call(hass: HomeAssistant, service: str, **data: str) -> ServiceResponse:
    return await hass.services.async_call(
        DOMAIN, service, data, blocking=True, return_response=True
    )


@pytest.mark.usefixtures("mock_projector_class", "mock_no_platforms")
@pytest.mark.parametrize(
    ("data", "expected_action"),
    [({}, "?"), ({"action": "on"}, "on")],
    ids=["query", "action"],
)
async def test_send(
    hass: HomeAssistant,
    device_id: str,
    mock_projector: MagicMock,
    data: dict[str, str],
    expected_action: str,
) -> None:
    """Test sending a command, without an action the state is queried."""
    mock_projector.send_command.return_value = "on"

    response = await _call(hass, "send", device_id=device_id, command="pow", **data)

    assert response == {"response": "on"}
    mock_projector.send_command.assert_awaited_once_with("pow", expected_action, False)


@pytest.mark.usefixtures("mock_projector_class", "mock_no_platforms")
async def test_send_raw(
    hass: HomeAssistant, device_id: str, mock_projector: MagicMock
) -> None:
    """Test sending a raw command."""
    mock_projector.send_raw_command.return_value = "*POW=ON#"

    response = await _call(hass, "send_raw", device_id=device_id, command="*pow=?#")

    assert response == {"response": "*POW=ON#"}
    mock_projector.send_raw_command.assert_awaited_once_with("*pow=?#")


@pytest.mark.usefixtures("mock_projector_class", "mock_no_platforms")
async def test_send_raw_error(
    hass: HomeAssistant, device_id: str, mock_projector: MagicMock
) -> None:
    """Test an error while sending a raw command raises an error."""
    mock_projector.send_raw_command.side_effect = BenQTooBusyError()

    with pytest.raises(HomeAssistantError) as exc_info:
        await _call(hass, "send_raw", device_id=device_id, command="*pow=?#")

    assert exc_info.value.translation_key == "communication_error"


@pytest.mark.usefixtures("mock_projector_class", "mock_no_platforms")
async def test_unknown_device(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry
) -> None:
    """Test a device which doesn't exist is refused."""
    await setup_integration(hass, mock_config_entry)

    with pytest.raises(ServiceValidationError) as exc_info:
        await _call(hass, "send", **{CONF_DEVICE_ID: "unknown", "command": "pow"})

    assert exc_info.value.translation_key == "unknown_device"
    assert exc_info.value.translation_placeholders == {"device_id": "unknown"}


@pytest.mark.usefixtures("mock_projector_class", "mock_no_platforms")
async def test_device_not_loaded(
    hass: HomeAssistant, device_id: str, mock_config_entry: MockConfigEntry
) -> None:
    """Test a projector which isn't loaded is refused."""
    assert await hass.config_entries.async_unload(mock_config_entry.entry_id)
    await hass.async_block_till_done()

    with pytest.raises(ServiceValidationError) as exc_info:
        await _call(hass, "send_raw", device_id=device_id, command="*pow=?#")

    assert exc_info.value.translation_key == "device_not_loaded"
    assert exc_info.value.translation_placeholders == {"device_id": device_id}
