"""Tests for the BenQ Projector numbers."""

from collections.abc import Generator
from typing import Any
from unittest.mock import MagicMock, call, patch

from benqprojector import BenQProjector
import pytest
from pytest_homeassistant.common import MockConfigEntry

from homeassistant.components.number import (
    DOMAIN as NUMBER_DOMAIN,
    NumberEntityCapabilityAttribute,
    NumberService,
    NumberServiceArgument,
)
from homeassistant.const import ATTR_ENTITY_ID, STATE_UNAVAILABLE, Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er

from . import get_entity_id, push_update, setup_integration, setup_platform_after_update

pytestmark = pytest.mark.usefixtures("entity_registry_enabled_by_default")


@pytest.fixture(autouse=True)
def platforms() -> Generator[list[Platform]]:
    """Only set up the number platform."""
    platforms = [Platform.NUMBER]
    with patch("custom_components.benqprojector.PLATFORMS", platforms):
        yield platforms


@pytest.fixture
async def entity_id(
    hass: HomeAssistant,
    mock_projector_class: MagicMock,
    mock_projector: MagicMock,
    mock_config_entry: MockConfigEntry,
) -> str:
    """Set up the integration and return the contrast entity ID, with contrast 50."""
    await setup_integration(hass, mock_config_entry)
    entity_id = get_entity_id(hass, NUMBER_DOMAIN, mock_config_entry, "con")
    await push_update(hass, mock_projector, "con", "50")
    return entity_id


async def _set_value(hass: HomeAssistant, entity_id: str, value: float) -> None:
    await hass.services.async_call(
        NUMBER_DOMAIN,
        NumberService.SET_VALUE,
        {ATTR_ENTITY_ID: entity_id, NumberServiceArgument.VALUE: value},
        blocking=True,
    )


@pytest.mark.usefixtures("mock_projector_class")
@pytest.mark.parametrize(
    ("key", "current", "value", "action", "step"),
    [
        ("tint", "50", 55, "55", 1),
        ("fleshtone", "0", -2, "-2", 1),
        ("gamma", "2.2", 2.4, "2.4", 0.1),
        ("gamma", "2.2", 2, "2.0", 0.1),
        ("lampcustom", "100", 75, "75", 1),
        ("hue", "232", 210, "210", 1),
        ("saturation", "195", 200, "200", 1),
        ("gain", "211", 201, "201", 1),
    ],
)
async def test_picture_setting(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    mock_projector: MagicMock,
    key: str,
    current: str,
    value: float,
    action: str,
    step: float,
) -> None:
    """Set each calibration value in one command, including fractional gamma."""
    mock_projector.supports_command.side_effect = lambda command: command == key
    await setup_integration(hass, mock_config_entry)
    number = get_entity_id(hass, NUMBER_DOMAIN, mock_config_entry, key)
    await push_update(hass, mock_projector, key, current)
    state = hass.states.get(number)
    assert float(state.state) == float(current)
    assert state.attributes[NumberEntityCapabilityAttribute.STEP] == step
    mock_projector.send_command.return_value = action
    await _set_value(hass, number, value)
    mock_projector.send_command.assert_awaited_once_with(key, action)
    assert float(hass.states.get(number).state) == value


@pytest.mark.usefixtures("mock_projector_class")
@pytest.mark.parametrize("response", [None, "invalid", "2.2"])
async def test_gamma_refused(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    mock_projector: MagicMock,
    response: str | None,
) -> None:
    """A refused change does not overwrite the previous gamma."""
    mock_projector.supports_command.side_effect = lambda key: key == "gamma"
    await setup_integration(hass, mock_config_entry)
    gamma = get_entity_id(hass, NUMBER_DOMAIN, mock_config_entry, "gamma")
    await push_update(hass, mock_projector, "gamma", "2.2")
    mock_projector.send_command.return_value = response
    with pytest.raises(HomeAssistantError):
        await _set_value(hass, gamma, 1.9)
    mock_projector.send_command.assert_not_awaited()
    with pytest.raises(HomeAssistantError):
        await _set_value(hass, gamma, 2.4)
    assert float(hass.states.get(gamma).state) == 2.2


@pytest.mark.usefixtures("mock_projector_class")
async def test_entities(
    hass: HomeAssistant,
    entity_registry: er.EntityRegistry,
    mock_config_entry: MockConfigEntry,
) -> None:
    """Test only the numbers of supported commands are added, unavailable until read."""
    await setup_integration(hass, mock_config_entry)

    entities = er.async_entries_for_config_entry(
        entity_registry, mock_config_entry.entry_id
    )
    assert {entity.unique_id for entity in entities} == {
        f"{mock_config_entry.entry_id}-con",
        f"{mock_config_entry.entry_id}-bri",
    }
    entity_id = get_entity_id(hass, NUMBER_DOMAIN, mock_config_entry, "con")
    assert hass.states.get(entity_id).state == STATE_UNAVAILABLE


@pytest.mark.usefixtures("mock_projector_class")
@pytest.mark.parametrize(
    ("key", "minimum", "maximum"), [("con", 0, 100), ("hdrbri", -2, 2)]
)
async def test_range(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    mock_projector: MagicMock,
    key: str,
    minimum: int,
    maximum: int,
) -> None:
    """Test the range of a number is the range of its description.

    HDR brightness goes below 0, the minimum of the other numbers.
    """
    mock_projector.supports_command.side_effect = lambda command: command == key
    await setup_integration(hass, mock_config_entry)
    await push_update(hass, mock_projector, key, "0")

    state = hass.states.get(get_entity_id(hass, NUMBER_DOMAIN, mock_config_entry, key))
    assert state.attributes[NumberEntityCapabilityAttribute.MIN] == minimum
    assert state.attributes[NumberEntityCapabilityAttribute.MAX] == maximum


@pytest.mark.usefixtures("mock_projector_class")
@pytest.mark.parametrize(
    ("value", "expected_state"),
    [("50", "50.0"), ("abc", STATE_UNAVAILABLE), (["50"], STATE_UNAVAILABLE)],
    ids=["number", "not_a_number", "wrong_type"],
)
async def test_value_when_added(
    hass: HomeAssistant,
    platforms: list[Platform],
    mock_config_entry: MockConfigEntry,
    mock_projector: MagicMock,
    value: Any,
    expected_state: str,
) -> None:
    """Test the value the projector reported before the number was added."""
    await setup_platform_after_update(
        hass,
        mock_config_entry,
        mock_projector,
        platforms,
        Platform.NUMBER,
        "con",
        value,
    )

    entity_id = get_entity_id(hass, NUMBER_DOMAIN, mock_config_entry, "con")
    assert hass.states.get(entity_id).state == expected_state


async def test_value(hass: HomeAssistant, entity_id: str) -> None:
    """Test the value the projector reports."""
    assert float(hass.states.get(entity_id).state) == 50


@pytest.mark.parametrize("value", ["abc", ["52"]], ids=["not_a_number", "wrong_type"])
async def test_invalid_value(
    hass: HomeAssistant, entity_id: str, mock_projector: MagicMock, value: Any
) -> None:
    """Test a value which isn't a number makes the number unavailable."""
    await push_update(hass, mock_projector, "con", value)

    assert hass.states.get(entity_id).state == STATE_UNAVAILABLE


@pytest.mark.parametrize(
    ("power_status", "expected_state"),
    [
        (BenQProjector.POWERSTATUS_ON, "50.0"),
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
    """Test an update of another command, the number is only available when on."""
    mock_projector.power_status = power_status

    await push_update(hass, mock_projector, "pow", power_status)

    assert hass.states.get(entity_id).state == expected_state


@pytest.mark.parametrize(
    ("value", "action"), [(52, "+"), (48, "-")], ids=["up", "down"]
)
async def test_set_value(
    hass: HomeAssistant,
    entity_id: str,
    mock_projector: MagicMock,
    value: float,
    action: str,
) -> None:
    """Test a value is set in steps, the projector only accepts + and -."""
    mock_projector.send_command.return_value = action

    await _set_value(hass, entity_id, value)

    assert mock_projector.send_command.await_args_list == [
        call("con", action),
        call("con", action),
    ]
    assert float(hass.states.get(entity_id).state) == value


async def test_set_value_refused(
    hass: HomeAssistant, entity_id: str, mock_projector: MagicMock
) -> None:
    """Test setting a value stops and raises an error when the projector refuses a step."""
    mock_projector.send_command.return_value = None

    with pytest.raises(HomeAssistantError) as exc_info:
        await _set_value(hass, entity_id, 52)

    assert exc_info.value.translation_key == "set_failed"
    assert exc_info.value.translation_placeholders == {"entity": entity_id}
    mock_projector.send_command.assert_awaited_once_with("con", "+")
    assert float(hass.states.get(entity_id).state) == 50


async def test_set_same_value(
    hass: HomeAssistant, entity_id: str, mock_projector: MagicMock
) -> None:
    """Test setting the current value sends nothing."""
    await _set_value(hass, entity_id, 50)

    mock_projector.send_command.assert_not_awaited()


async def test_set_value_when_off(
    hass: HomeAssistant, entity_id: str, mock_projector: MagicMock
) -> None:
    """Test setting a value while the projector is off sends nothing."""
    mock_projector.power_status = BenQProjector.POWERSTATUS_OFF

    await _set_value(hass, entity_id, 52)

    mock_projector.send_command.assert_not_awaited()
    assert hass.states.get(entity_id).state == STATE_UNAVAILABLE


@pytest.mark.usefixtures("mock_projector_class")
async def test_set_value_unknown(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry, mock_projector: MagicMock
) -> None:
    """Test setting a value while the current value is unknown raises an error."""
    await setup_integration(hass, mock_config_entry)
    entity_id = get_entity_id(hass, NUMBER_DOMAIN, mock_config_entry, "con")
    # Available, as the projector is on, but the value isn't known yet
    await push_update(hass, mock_projector, "pow", BenQProjector.POWERSTATUS_ON)

    with pytest.raises(HomeAssistantError) as exc_info:
        await _set_value(hass, entity_id, 52)

    assert exc_info.value.translation_key == "value_unknown"
    assert exc_info.value.translation_placeholders == {"entity": entity_id}
    mock_projector.send_command.assert_not_awaited()
