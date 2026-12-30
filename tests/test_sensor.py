"""Tests for the BenQ Projector sensors."""

from collections.abc import Generator
from unittest.mock import MagicMock, patch

import pytest
from pytest_homeassistant.common import MockConfigEntry

from homeassistant.components.sensor import DOMAIN as SENSOR_DOMAIN
from homeassistant.const import (
    REVOLUTIONS_PER_MINUTE,
    STATE_UNAVAILABLE,
    Platform,
    UnitOfTemperature,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er

from . import get_entity_id, push_update, setup_integration, setup_platform_after_update


@pytest.fixture(autouse=True)
def platforms() -> Generator[list[Platform]]:
    """Only set up the sensor platform."""
    platforms = [Platform.SENSOR]
    with patch("custom_components.benqprojector.PLATFORMS", platforms):
        yield platforms


@pytest.fixture
async def entity_id(
    hass: HomeAssistant,
    mock_projector_class: MagicMock,
    mock_config_entry: MockConfigEntry,
) -> str:
    """Set up the integration and return the lamp time entity ID."""
    await setup_integration(hass, mock_config_entry)
    return get_entity_id(hass, SENSOR_DOMAIN, mock_config_entry, "ltim")


async def test_lamp_time(
    hass: HomeAssistant, entity_id: str, mock_projector: MagicMock
) -> None:
    """Test the lamp time, unavailable until the projector reports it."""
    assert hass.states.get(entity_id).state == STATE_UNAVAILABLE

    await push_update(hass, mock_projector, "ltim", "1234")

    assert float(hass.states.get(entity_id).state) == 1234


async def test_invalid_lamp_time(
    hass: HomeAssistant, entity_id: str, mock_projector: MagicMock
) -> None:
    """Test a lamp time which isn't a number makes the sensor unavailable."""
    await push_update(hass, mock_projector, "ltim", "1234")

    await push_update(hass, mock_projector, "ltim", "abc")

    assert hass.states.get(entity_id).state == STATE_UNAVAILABLE


async def test_other_update(
    hass: HomeAssistant, entity_id: str, mock_projector: MagicMock
) -> None:
    """Test an update of another command keeps the lamp time."""
    await push_update(hass, mock_projector, "ltim", "1234")

    await push_update(hass, mock_projector, "pow", mock_projector.POWERSTATUS_OFF)

    assert float(hass.states.get(entity_id).state) == 1234


@pytest.mark.usefixtures("mock_projector_class")
async def test_lamp_time_when_added(
    hass: HomeAssistant,
    platforms: list[Platform],
    mock_config_entry: MockConfigEntry,
    mock_projector: MagicMock,
) -> None:
    """Test the lamp time the projector reported before the sensor was added."""
    await setup_platform_after_update(
        hass,
        mock_config_entry,
        mock_projector,
        platforms,
        Platform.SENSOR,
        "ltim",
        "1234",
    )

    entity_id = get_entity_id(hass, SENSOR_DOMAIN, mock_config_entry, "ltim")
    assert float(hass.states.get(entity_id).state) == 1234


@pytest.mark.usefixtures("mock_projector_class")
async def test_two_lamps(
    hass: HomeAssistant,
    entity_registry: er.EntityRegistry,
    mock_config_entry: MockConfigEntry,
    mock_projector: MagicMock,
) -> None:
    """Test a projector with two lamps has a lamp time sensor for each."""
    mock_projector.supports_command.side_effect = lambda command: (
        command
        in (
            "ltim",
            "ltim2",
        )
    )

    await setup_integration(hass, mock_config_entry)

    entities = er.async_entries_for_config_entry(
        entity_registry, mock_config_entry.entry_id
    )
    assert {entity.unique_id for entity in entities} == {
        f"{mock_config_entry.entry_id}-ltim",
        f"{mock_config_entry.entry_id}-ltim2",
    }


@pytest.mark.usefixtures("mock_projector_class")
async def test_no_lamp_time(
    hass: HomeAssistant,
    entity_registry: er.EntityRegistry,
    mock_config_entry: MockConfigEntry,
    mock_projector: MagicMock,
) -> None:
    """Test a projector which doesn't report its lamp time has no sensor."""
    mock_projector.supports_command.side_effect = lambda command: False

    await setup_integration(hass, mock_config_entry)

    assert not er.async_entries_for_config_entry(
        entity_registry, mock_config_entry.entry_id
    )


@pytest.mark.usefixtures("mock_projector_class")
async def test_cached_readings_when_added(
    hass: HomeAssistant,
    platforms: list[Platform],
    mock_config_entry: MockConfigEntry,
    mock_projector: MagicMock,
) -> None:
    """Only measurements use cached readings after an unrelated update."""
    mock_projector.supports_command.side_effect = lambda key: key in {"ltim", "fan1"}
    mock_projector.values.update({"ltim": "1234", "fan1": "1507"})
    await setup_platform_after_update(
        hass,
        mock_config_entry,
        mock_projector,
        platforms,
        Platform.SENSOR,
        "pow",
        mock_projector.POWERSTATUS_ON,
    )

    lamp = get_entity_id(hass, SENSOR_DOMAIN, mock_config_entry, "ltim")
    fan = get_entity_id(hass, SENSOR_DOMAIN, mock_config_entry, "fan1")
    assert hass.states.get(lamp).state == STATE_UNAVAILABLE
    assert float(hass.states.get(fan).state) == 1507


@pytest.mark.usefixtures("mock_projector_class")
async def test_telemetry(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    mock_projector: MagicMock,
    entity_registry: er.EntityRegistry,
) -> None:
    """Only fan speed and temperature are measurements, and zero is valid."""
    mock_projector.supports_command.side_effect = lambda key: (
        key in {"fan1", "tmp1", "menu", "sysfwversion"}
    )
    mock_projector.values["fan1"] = "0"
    await setup_integration(hass, mock_config_entry)

    fan = get_entity_id(hass, SENSOR_DOMAIN, mock_config_entry, "fan1")
    temperature = get_entity_id(hass, SENSOR_DOMAIN, mock_config_entry, "tmp1")
    assert {
        entry.entity_id
        for entry in er.async_entries_for_config_entry(
            entity_registry, mock_config_entry.entry_id
        )
    } == {fan, temperature}
    mock_projector.add_listener.assert_any_call(command="fan1")
    assert all(
        call.kwargs.get("command") != "menu"
        for call in mock_projector.add_listener.call_args_list
    )
    assert float(hass.states.get(fan).state) == 0
    assert (
        hass.states.get(fan).attributes["unit_of_measurement"] == REVOLUTIONS_PER_MINUTE
    )
    assert hass.states.get(temperature).state == STATE_UNAVAILABLE
    await push_update(hass, mock_projector, "tmp1", 32.1)
    assert float(hass.states.get(temperature).state) == 32.1
    assert (
        hass.states.get(temperature).attributes["unit_of_measurement"]
        == UnitOfTemperature.CELSIUS
    )
    await push_update(hass, mock_projector, "fan1", "1507")
    assert float(hass.states.get(fan).state) == 1507
    await push_update(hass, mock_projector, "fan1", "invalid")
    assert float(hass.states.get(fan).state) == 1507
    assert float(hass.states.get(temperature).state) == 32.1
    mock_projector.power_status = mock_projector.POWERSTATUS_OFF
    await push_update(hass, mock_projector, "pow", mock_projector.power_status)
    assert hass.states.get(fan).state == STATE_UNAVAILABLE
    assert hass.states.get(temperature).state == STATE_UNAVAILABLE
