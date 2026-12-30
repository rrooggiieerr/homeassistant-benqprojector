"""Tests for the BenQ projector menus."""

from unittest.mock import MagicMock, patch

import pytest
from pytest_homeassistant.common import MockConfigEntry

from homeassistant.components.binary_sensor import DOMAIN as BINARY_SENSOR_DOMAIN
from homeassistant.const import STATE_OFF, STATE_ON, STATE_UNAVAILABLE, Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er

from . import get_entity_id, push_update, setup_integration


@pytest.mark.usefixtures("mock_projector_class")
async def test_optional_menu(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    mock_projector: MagicMock,
    entity_registry: er.EntityRegistry,
) -> None:
    """Only supported menus are added and they aren't polled by default."""
    mock_projector.supports_command.side_effect = lambda key: key == "menu"
    with patch("custom_components.benqprojector.PLATFORMS", [Platform.BINARY_SENSOR]):
        await setup_integration(hass, mock_config_entry)
    entries = er.async_entries_for_config_entry(
        entity_registry, mock_config_entry.entry_id
    )
    assert len(entries) == 1
    assert entries[0].unique_id == f"{mock_config_entry.entry_id}-menu"
    assert entries[0].disabled
    assert all(
        call.kwargs.get("command") != "menu"
        for call in mock_projector.add_listener.call_args_list
    )


@pytest.mark.usefixtures("mock_projector_class", "entity_registry_enabled_by_default")
@pytest.mark.parametrize("key", ["menu", "sourmenu"])
async def test_menu(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    mock_projector: MagicMock,
    key: str,
) -> None:
    """Menu status follows the projector and becomes unavailable in standby."""
    mock_projector.supports_command.side_effect = lambda command: command == key
    mock_projector.values[key] = "off"
    with patch("custom_components.benqprojector.PLATFORMS", [Platform.BINARY_SENSOR]):
        await setup_integration(hass, mock_config_entry)
    menu = get_entity_id(hass, BINARY_SENSOR_DOMAIN, mock_config_entry, key)
    assert hass.states.get(menu).state == STATE_OFF
    await push_update(hass, mock_projector, key, "on")
    await push_update(hass, mock_projector, "fan1", "1507")
    assert hass.states.get(menu).state == STATE_ON
    await push_update(hass, mock_projector, key, "invalid")
    assert hass.states.get(menu).state == STATE_UNAVAILABLE
    await push_update(hass, mock_projector, key, "off")
    assert hass.states.get(menu).state == STATE_OFF
    mock_projector.power_status = mock_projector.POWERSTATUS_OFF
    await push_update(hass, mock_projector, "pow", mock_projector.power_status)
    assert hass.states.get(menu).state == STATE_UNAVAILABLE
