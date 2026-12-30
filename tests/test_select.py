"""Tests for the BenQ Projector selects."""

from collections.abc import Generator
from unittest.mock import MagicMock, patch

from benqprojector import BenQProjector
import pytest
from pytest_homeassistant.common import MockConfigEntry

from homeassistant.components.select import (
    DOMAIN as SELECT_DOMAIN,
    SelectEntityCapabilityAttribute,
    SelectService,
    SelectServiceArgument,
)
from homeassistant.const import (
    ATTR_ENTITY_ID,
    STATE_UNAVAILABLE,
    STATE_UNKNOWN,
    Platform,
)
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er

from . import get_entity_id, push_update, setup_integration, setup_platform_after_update

pytestmark = pytest.mark.usefixtures("entity_registry_enabled_by_default")


@pytest.fixture(autouse=True)
def platforms() -> Generator[list[Platform]]:
    """Only set up the select platform."""
    platforms = [Platform.SELECT]
    with patch("custom_components.benqprojector.PLATFORMS", platforms):
        yield platforms


@pytest.fixture
async def entity_id(
    hass: HomeAssistant,
    mock_projector_class: MagicMock,
    mock_projector: MagicMock,
    mock_config_entry: MockConfigEntry,
) -> str:
    """Set up the integration and return the picture mode entity ID, in cinema mode."""
    await setup_integration(hass, mock_config_entry)
    entity_id = get_entity_id(hass, SELECT_DOMAIN, mock_config_entry, "appmod")
    await push_update(hass, mock_projector, "appmod", "cine")
    return entity_id


async def _select(hass: HomeAssistant, entity_id: str, option: str) -> None:
    await hass.services.async_call(
        SELECT_DOMAIN,
        SelectService.SELECT_OPTION,
        {ATTR_ENTITY_ID: entity_id, SelectServiceArgument.OPTION: option},
        blocking=True,
    )


@pytest.mark.usefixtures("mock_projector_class")
async def test_primary_color(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    mock_projector: MagicMock,
) -> None:
    """Select the color to which hue, saturation and gain apply."""
    mock_projector.supports_command.side_effect = lambda key: key == "primcr"
    await setup_integration(hass, mock_config_entry)
    color = get_entity_id(hass, SELECT_DOMAIN, mock_config_entry, "primcr")
    await push_update(hass, mock_projector, "primcr", "red")
    assert hass.states.get(color).state == "red"
    mock_projector.send_command.return_value = "cyan"
    await _select(hass, color, "cyan")
    mock_projector.send_command.assert_awaited_once_with("primcr", "cyan")
    assert hass.states.get(color).state == "cyan"


@pytest.mark.usefixtures("mock_projector_class")
async def test_entities(
    hass: HomeAssistant,
    entity_registry: er.EntityRegistry,
    mock_config_entry: MockConfigEntry,
) -> None:
    """Test only the selects of supported commands are added, unavailable until read."""
    await setup_integration(hass, mock_config_entry)

    entities = er.async_entries_for_config_entry(
        entity_registry, mock_config_entry.entry_id
    )
    assert {entity.unique_id for entity in entities} == {
        f"{mock_config_entry.entry_id}-appmod",
        f"{mock_config_entry.entry_id}-asp",
    }
    entity_id = get_entity_id(hass, SELECT_DOMAIN, mock_config_entry, "appmod")
    assert hass.states.get(entity_id).state == STATE_UNAVAILABLE


async def test_options(hass: HomeAssistant, entity_id: str) -> None:
    """Test the options are translation keys, dci-p3 is dci_p3."""
    state = hass.states.get(entity_id)
    assert state.state == "cine"
    assert state.attributes[SelectEntityCapabilityAttribute.OPTIONS] == [
        "cine",
        "dynamic",
        "dci_p3",
    ]


@pytest.mark.usefixtures("mock_projector_class")
async def test_option_when_added(
    hass: HomeAssistant,
    platforms: list[Platform],
    mock_config_entry: MockConfigEntry,
    mock_projector: MagicMock,
) -> None:
    """Test the option the projector reported before the select was added."""
    await setup_platform_after_update(
        hass,
        mock_config_entry,
        mock_projector,
        platforms,
        Platform.SELECT,
        "asp",
        "16:9",
    )

    entity_id = get_entity_id(hass, SELECT_DOMAIN, mock_config_entry, "asp")
    assert hass.states.get(entity_id).state == "16_9"


@pytest.mark.parametrize(
    ("value", "expected_state"),
    [("dci-p3", "dci_p3"), ("dynamic", "dynamic"), ("unlisted", STATE_UNKNOWN)],
)
async def test_update(
    hass: HomeAssistant,
    entity_id: str,
    mock_projector: MagicMock,
    value: str,
    expected_state: str,
) -> None:
    """Test the option the projector reports, a value not in the options is unknown."""
    await push_update(hass, mock_projector, "appmod", value)

    assert hass.states.get(entity_id).state == expected_state


@pytest.mark.parametrize(
    ("power_status", "expected_state"),
    [
        (BenQProjector.POWERSTATUS_ON, "cine"),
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
    """Test an update of another command, the select is only available when on."""
    mock_projector.power_status = power_status

    await push_update(hass, mock_projector, "pow", power_status)

    assert hass.states.get(entity_id).state == expected_state


async def test_select_option(
    hass: HomeAssistant, entity_id: str, mock_projector: MagicMock
) -> None:
    """Test selecting an option sends the projector's value."""
    mock_projector.send_command.return_value = "dci-p3"

    await _select(hass, entity_id, "dci_p3")

    mock_projector.send_command.assert_awaited_once_with("appmod", "dci-p3")
    assert hass.states.get(entity_id).state == "dci_p3"


async def test_select_option_refused(
    hass: HomeAssistant, entity_id: str, mock_projector: MagicMock
) -> None:
    """Test an option the projector refuses raises an error and keeps the option."""
    mock_projector.send_command.return_value = None

    with pytest.raises(HomeAssistantError) as exc_info:
        await _select(hass, entity_id, "dynamic")

    assert exc_info.value.translation_key == "set_failed"
    assert exc_info.value.translation_placeholders == {"entity": entity_id}
    assert hass.states.get(entity_id).state == "cine"
