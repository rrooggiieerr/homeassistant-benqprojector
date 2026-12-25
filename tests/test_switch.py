"""Tests for the BenQ Projector switches."""

from collections.abc import Generator
from unittest.mock import MagicMock, patch

from benqprojector import BenQProjector
import pytest
from pytest_homeassistant.common import MockConfigEntry

from homeassistant.components.switch import DOMAIN as SWITCH_DOMAIN
from homeassistant.const import (
    ATTR_ENTITY_ID,
    SERVICE_TURN_OFF,
    SERVICE_TURN_ON,
    STATE_OFF,
    STATE_ON,
    STATE_UNAVAILABLE,
    Platform,
)
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er

from . import get_entity_id, push_update, setup_integration, setup_platform_after_update


@pytest.fixture(autouse=True)
def platforms() -> Generator[list[Platform]]:
    """Only set up the switch platform."""
    platforms = [Platform.SWITCH]
    with patch("custom_components.benqprojector.PLATFORMS", platforms):
        yield platforms


@pytest.fixture
async def entity_id(
    hass: HomeAssistant,
    mock_projector_class: MagicMock,
    mock_projector: MagicMock,
    mock_config_entry: MockConfigEntry,
) -> str:
    """Set up the integration and return the blank entity ID, with blank off."""
    await setup_integration(hass, mock_config_entry)
    entity_id = get_entity_id(hass, SWITCH_DOMAIN, mock_config_entry, "blank")
    await push_update(hass, mock_projector, "blank", "off")
    return entity_id


async def _call(hass: HomeAssistant, service: str, entity_id: str) -> None:
    await hass.services.async_call(
        SWITCH_DOMAIN, service, {ATTR_ENTITY_ID: entity_id}, blocking=True
    )


@pytest.mark.usefixtures("mock_projector_class")
async def test_entities(
    hass: HomeAssistant,
    entity_registry: er.EntityRegistry,
    mock_config_entry: MockConfigEntry,
) -> None:
    """Test only the switches of supported commands are added, unavailable until read."""
    await setup_integration(hass, mock_config_entry)

    entities = er.async_entries_for_config_entry(
        entity_registry, mock_config_entry.entry_id
    )
    assert {entity.unique_id for entity in entities} == {
        f"{mock_config_entry.entry_id}-blank"
    }
    entity_id = get_entity_id(hass, SWITCH_DOMAIN, mock_config_entry, "blank")
    assert hass.states.get(entity_id).state == STATE_UNAVAILABLE


@pytest.mark.usefixtures("mock_projector_class")
async def test_read_only_led(
    hass: HomeAssistant,
    entity_registry: er.EntityRegistry,
    mock_config_entry: MockConfigEntry,
    mock_projector: MagicMock,
) -> None:
    """A projector that reports LED status as telemetry gets no LED switch."""
    mock_projector.supports_command.side_effect = lambda key: key == "led"
    mock_projector.telemetry_commands = frozenset({"led"})
    await setup_integration(hass, mock_config_entry)
    assert not er.async_entries_for_config_entry(
        entity_registry, mock_config_entry.entry_id
    )


@pytest.mark.usefixtures("mock_projector_class")
async def test_state_when_added(
    hass: HomeAssistant,
    platforms: list[Platform],
    mock_config_entry: MockConfigEntry,
    mock_projector: MagicMock,
) -> None:
    """Test the state the projector reported before the switch was added."""
    await setup_platform_after_update(
        hass,
        mock_config_entry,
        mock_projector,
        platforms,
        Platform.SWITCH,
        "blank",
        "on",
    )

    entity_id = get_entity_id(hass, SWITCH_DOMAIN, mock_config_entry, "blank")
    assert hass.states.get(entity_id).state == STATE_ON


@pytest.mark.parametrize(
    ("value", "expected_state"),
    [("on", STATE_ON), ("off", STATE_OFF), ("unexpected", STATE_UNAVAILABLE)],
)
async def test_update(
    hass: HomeAssistant,
    entity_id: str,
    mock_projector: MagicMock,
    value: str,
    expected_state: str,
) -> None:
    """Test the state the projector reports."""
    await push_update(hass, mock_projector, "blank", value)

    assert hass.states.get(entity_id).state == expected_state


@pytest.mark.parametrize(
    ("power_status", "expected_state"),
    [
        (BenQProjector.POWERSTATUS_ON, STATE_OFF),
        (BenQProjector.POWERSTATUS_OFF, STATE_UNAVAILABLE),
        (BenQProjector.POWERSTATUS_POWERINGON, STATE_UNAVAILABLE),
    ],
)
async def test_other_update(
    hass: HomeAssistant,
    entity_id: str,
    mock_projector: MagicMock,
    power_status: int,
    expected_state: str,
) -> None:
    """Test an update of another command, the switch is only available when on."""
    mock_projector.power_status = power_status

    await push_update(hass, mock_projector, "pow", power_status)

    assert hass.states.get(entity_id).state == expected_state


async def test_turn_on_off(
    hass: HomeAssistant, entity_id: str, mock_projector: MagicMock
) -> None:
    """Test turning the switch on and off."""
    mock_projector.send_command.return_value = "on"
    await _call(hass, SERVICE_TURN_ON, entity_id)
    mock_projector.send_command.assert_awaited_with("blank", "on")
    assert hass.states.get(entity_id).state == STATE_ON

    mock_projector.send_command.return_value = "off"
    await _call(hass, SERVICE_TURN_OFF, entity_id)
    mock_projector.send_command.assert_awaited_with("blank", "off")
    assert hass.states.get(entity_id).state == STATE_OFF


async def test_turn_on_off_refused(
    hass: HomeAssistant, entity_id: str, mock_projector: MagicMock
) -> None:
    """Test a refused change raises an error and keeps the state."""
    mock_projector.send_command.return_value = None

    with pytest.raises(HomeAssistantError) as exc_info:
        await _call(hass, SERVICE_TURN_ON, entity_id)
    assert exc_info.value.translation_key == "set_failed"
    assert exc_info.value.translation_placeholders == {"entity": entity_id}
    assert hass.states.get(entity_id).state == STATE_OFF

    await push_update(hass, mock_projector, "blank", "on")
    with pytest.raises(HomeAssistantError) as exc_info:
        await _call(hass, SERVICE_TURN_OFF, entity_id)
    assert exc_info.value.translation_key == "set_failed"
    assert hass.states.get(entity_id).state == STATE_ON
