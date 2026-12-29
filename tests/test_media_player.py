"""Tests for the BenQ Projector media player."""

from collections.abc import Generator
from unittest.mock import MagicMock, patch

from benqprojector import BenQProjector
from benqprojector.benqclasses import BenQPromptTimeoutError
from benqprojector.benqconnection import BenQConnectionError
import pytest
from pytest_homeassistant.common import MockConfigEntry

from homeassistant.components.media_player import (
    DOMAIN as MEDIA_PLAYER_DOMAIN,
    MediaPlayerDeviceClass,
    MediaPlayerEntityCapabilityAttribute,
    MediaPlayerEntityFeature,
    MediaPlayerEntityStateAttribute,
    MediaPlayerService,
    MediaPlayerServiceArgument,
)
from homeassistant.const import (
    ATTR_DEVICE_CLASS,
    ATTR_ENTITY_ID,
    ATTR_SUPPORTED_FEATURES,
    SERVICE_TURN_OFF,
    SERVICE_TURN_ON,
    SERVICE_VOLUME_DOWN,
    SERVICE_VOLUME_MUTE,
    SERVICE_VOLUME_SET,
    SERVICE_VOLUME_UP,
    STATE_OFF,
    STATE_ON,
    STATE_UNAVAILABLE,
    Platform,
)
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError

from . import get_entity_id, push_update, setup_integration


@pytest.fixture(autouse=True)
def mock_media_player_platform() -> Generator[None]:
    """Only set up the media player platform."""
    with patch("custom_components.benqprojector.PLATFORMS", [Platform.MEDIA_PLAYER]):
        yield


@pytest.fixture
async def entity_id(
    hass: HomeAssistant,
    mock_projector_class: MagicMock,
    mock_config_entry: MockConfigEntry,
) -> str:
    """Set up the integration and return the media player entity ID."""
    await setup_integration(hass, mock_config_entry)
    return get_entity_id(hass, MEDIA_PLAYER_DOMAIN, mock_config_entry, "projector")


async def _call(
    hass: HomeAssistant, service: str, entity_id: str, **data: object
) -> None:
    await hass.services.async_call(
        MEDIA_PLAYER_DOMAIN,
        service,
        {ATTR_ENTITY_ID: entity_id, **data},
        blocking=True,
    )


async def test_on(hass: HomeAssistant, entity_id: str) -> None:
    """Test the state of a projector which is on."""
    state = hass.states.get(entity_id)
    assert state is not None
    assert state.state == STATE_ON
    assert state.attributes[ATTR_DEVICE_CLASS] == MediaPlayerDeviceClass.PROJECTOR
    assert state.attributes[MediaPlayerEntityStateAttribute.MEDIA_VOLUME_LEVEL] == 0.5
    assert state.attributes[MediaPlayerEntityStateAttribute.MEDIA_VOLUME_MUTED] is False
    # There are two HDMI sources, so the first is hdmi1
    assert state.attributes[MediaPlayerEntityStateAttribute.INPUT_SOURCE] == "hdmi1"
    assert state.attributes[MediaPlayerEntityCapabilityAttribute.INPUT_SOURCE_LIST] == [
        "hdmi1",
        "hdmi2",
        "rgb",
        "vid",
    ]


@pytest.mark.usefixtures("mock_projector_class")
@pytest.mark.parametrize(
    ("commands", "volume_features"),
    [
        (
            {"vol", "mute"},
            MediaPlayerEntityFeature.VOLUME_SET
            | MediaPlayerEntityFeature.VOLUME_STEP
            | MediaPlayerEntityFeature.VOLUME_MUTE,
        ),
        (
            {"vol"},
            MediaPlayerEntityFeature.VOLUME_SET | MediaPlayerEntityFeature.VOLUME_STEP,
        ),
        ({"mute"}, MediaPlayerEntityFeature.VOLUME_MUTE),
        (set(), MediaPlayerEntityFeature(0)),
    ],
    ids=["volume_and_mute", "volume", "mute", "no_speaker"],
)
async def test_supported_features(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    mock_projector: MagicMock,
    commands: set[str],
    volume_features: MediaPlayerEntityFeature,
) -> None:
    """Test the volume controls are only offered when the projector supports them."""
    mock_projector.supports_command.side_effect = lambda command: command in commands
    await setup_integration(hass, mock_config_entry)
    entity_id = get_entity_id(hass, MEDIA_PLAYER_DOMAIN, mock_config_entry, "projector")

    assert hass.states.get(entity_id).attributes[ATTR_SUPPORTED_FEATURES] == (
        MediaPlayerEntityFeature.TURN_ON
        | MediaPlayerEntityFeature.TURN_OFF
        | MediaPlayerEntityFeature.SELECT_SOURCE
        | volume_features
    )


@pytest.mark.usefixtures("mock_projector_class")
@pytest.mark.parametrize(
    ("power_status", "expected_state"),
    [
        (BenQProjector.POWERSTATUS_OFF, STATE_OFF),
        (BenQProjector.POWERSTATUS_POWERINGOFF, STATE_UNAVAILABLE),
        (BenQProjector.POWERSTATUS_UNKNOWN, STATE_UNAVAILABLE),
        (BenQProjector.POWERSTATUS_POWERINGON, STATE_UNAVAILABLE),
    ],
)
async def test_initial_power_status(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    mock_projector: MagicMock,
    power_status: int,
    expected_state: str,
) -> None:
    """Test the state of the media player when it is added."""
    mock_projector.power_status = power_status
    mock_projector.volume = None

    await setup_integration(hass, mock_config_entry)

    entity_id = get_entity_id(hass, MEDIA_PLAYER_DOMAIN, mock_config_entry, "projector")
    assert hass.states.get(entity_id).state == expected_state


@pytest.mark.parametrize(
    ("power_status", "expected_state"),
    [
        (BenQProjector.POWERSTATUS_OFF, STATE_OFF),
        (BenQProjector.POWERSTATUS_POWERINGOFF, STATE_UNAVAILABLE),
        (BenQProjector.POWERSTATUS_UNKNOWN, STATE_UNAVAILABLE),
        (BenQProjector.POWERSTATUS_POWERINGON, STATE_UNAVAILABLE),
        (BenQProjector.POWERSTATUS_ON, STATE_ON),
    ],
)
async def test_power_status_update(
    hass: HomeAssistant,
    entity_id: str,
    mock_projector: MagicMock,
    power_status: int,
    expected_state: str,
) -> None:
    """Test the state follows the power status the projector reports."""
    mock_projector.power_status = power_status

    await push_update(hass, mock_projector, "pow", power_status)

    assert hass.states.get(entity_id).state == expected_state


@pytest.mark.parametrize(
    ("command", "value", "attribute", "expected"),
    [
        ("vol", 12, MediaPlayerEntityStateAttribute.MEDIA_VOLUME_LEVEL, 0.6),
        ("mute", True, MediaPlayerEntityStateAttribute.MEDIA_VOLUME_MUTED, True),
        ("sour", "hdmi2", MediaPlayerEntityStateAttribute.INPUT_SOURCE, "hdmi2"),
        ("sour", "hdmi", MediaPlayerEntityStateAttribute.INPUT_SOURCE, "hdmi1"),
    ],
)
async def test_update(
    hass: HomeAssistant,
    entity_id: str,
    mock_projector: MagicMock,
    command: str,
    value: object,
    attribute: str,
    expected: object,
) -> None:
    """Test the volume, mute and source the projector reports."""
    await push_update(hass, mock_projector, command, value)

    assert hass.states.get(entity_id).attributes[attribute] == expected


async def test_turn_off(
    hass: HomeAssistant, entity_id: str, mock_projector: MagicMock
) -> None:
    """Test turning the projector off."""
    await _call(hass, SERVICE_TURN_OFF, entity_id)

    mock_projector.turn_off.assert_awaited_once()


@pytest.mark.usefixtures("mock_projector_class")
async def test_turn_off_when_already_off(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry, mock_projector: MagicMock
) -> None:
    """Test turning off a projector that is already off keeps it available."""
    mock_projector.power_status = BenQProjector.POWERSTATUS_OFF
    mock_projector.turn_off.return_value = True
    await setup_integration(hass, mock_config_entry)
    entity_id = get_entity_id(hass, MEDIA_PLAYER_DOMAIN, mock_config_entry, "projector")
    assert hass.states.get(entity_id).state == STATE_OFF

    await _call(hass, SERVICE_TURN_OFF, entity_id)

    mock_projector.turn_off.assert_awaited_once()
    assert hass.states.get(entity_id).state == STATE_OFF


async def test_turn_off_while_on_is_unavailable_until_off(
    hass: HomeAssistant, entity_id: str, mock_projector: MagicMock
) -> None:
    """Test turning off a projector that is on leaves it unavailable while powering off."""

    async def turn_off() -> bool:
        mock_projector.power_status = BenQProjector.POWERSTATUS_POWERINGOFF
        return True

    mock_projector.turn_off.side_effect = turn_off

    await _call(hass, SERVICE_TURN_OFF, entity_id)

    assert hass.states.get(entity_id).state == STATE_UNAVAILABLE

    mock_projector.power_status = BenQProjector.POWERSTATUS_OFF
    await push_update(hass, mock_projector, "pow", BenQProjector.POWERSTATUS_OFF)

    assert hass.states.get(entity_id).state == STATE_OFF


@pytest.mark.usefixtures("mock_projector_class")
async def test_turn_on(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry, mock_projector: MagicMock
) -> None:
    """Test turning the projector on, it's unavailable until it has warmed up."""

    async def turn_on() -> bool:
        mock_projector.power_status = BenQProjector.POWERSTATUS_POWERINGON
        return True

    mock_projector.power_status = BenQProjector.POWERSTATUS_OFF
    mock_projector.turn_on.side_effect = turn_on
    await setup_integration(hass, mock_config_entry)
    entity_id = get_entity_id(hass, MEDIA_PLAYER_DOMAIN, mock_config_entry, "projector")

    await _call(hass, SERVICE_TURN_ON, entity_id)

    mock_projector.turn_on.assert_awaited_once()
    assert hass.states.get(entity_id).state == STATE_UNAVAILABLE

    mock_projector.power_status = BenQProjector.POWERSTATUS_ON
    await push_update(hass, mock_projector, "pow", BenQProjector.POWERSTATUS_ON)

    assert hass.states.get(entity_id).state == STATE_ON


async def test_turn_on_when_on(
    hass: HomeAssistant, entity_id: str, mock_projector: MagicMock
) -> None:
    """Test the media player stays available when the projector is already on."""
    await _call(hass, SERVICE_TURN_ON, entity_id)

    mock_projector.turn_on.assert_awaited_once()
    assert hass.states.get(entity_id).state == STATE_ON


async def test_mute(
    hass: HomeAssistant, entity_id: str, mock_projector: MagicMock
) -> None:
    """Test muting and unmuting the projector."""
    mock_projector.muted = True
    await _call(
        hass,
        SERVICE_VOLUME_MUTE,
        entity_id,
        **{MediaPlayerServiceArgument.IS_VOLUME_MUTED: True},
    )
    mock_projector.mute.assert_awaited_once()
    assert (
        hass.states.get(entity_id).attributes[
            MediaPlayerEntityStateAttribute.MEDIA_VOLUME_MUTED
        ]
        is True
    )

    mock_projector.muted = False
    await _call(
        hass,
        SERVICE_VOLUME_MUTE,
        entity_id,
        **{MediaPlayerServiceArgument.IS_VOLUME_MUTED: False},
    )
    mock_projector.unmute.assert_awaited_once()
    assert (
        hass.states.get(entity_id).attributes[
            MediaPlayerEntityStateAttribute.MEDIA_VOLUME_MUTED
        ]
        is False
    )


async def test_volume(
    hass: HomeAssistant, entity_id: str, mock_projector: MagicMock
) -> None:
    """Test setting the volume, and turning it up and down."""
    mock_projector.volume = 4
    await _call(
        hass,
        SERVICE_VOLUME_SET,
        entity_id,
        **{MediaPlayerServiceArgument.VOLUME_LEVEL: 0.2},
    )
    mock_projector.volume_level.assert_awaited_once_with(4)
    assert (
        hass.states.get(entity_id).attributes[
            MediaPlayerEntityStateAttribute.MEDIA_VOLUME_LEVEL
        ]
        == 0.2
    )

    mock_projector.volume = 5
    await _call(hass, SERVICE_VOLUME_UP, entity_id)
    mock_projector.volume_up.assert_awaited_once()
    assert (
        hass.states.get(entity_id).attributes[
            MediaPlayerEntityStateAttribute.MEDIA_VOLUME_LEVEL
        ]
        == 0.25
    )

    mock_projector.volume = 4
    await _call(hass, SERVICE_VOLUME_DOWN, entity_id)
    mock_projector.volume_down.assert_awaited_once()
    assert (
        hass.states.get(entity_id).attributes[
            MediaPlayerEntityStateAttribute.MEDIA_VOLUME_LEVEL
        ]
        == 0.2
    )


async def test_select_source(
    hass: HomeAssistant, entity_id: str, mock_projector: MagicMock
) -> None:
    """Test selecting a source, hdmi1 is the source hdmi of the projector."""
    await _call(
        hass,
        MediaPlayerService.SELECT_SOURCE,
        entity_id,
        **{MediaPlayerServiceArgument.SOURCE: "hdmi2"},
    )
    mock_projector.select_video_source.assert_awaited_with("hdmi2")
    assert (
        hass.states.get(entity_id).attributes[
            MediaPlayerEntityStateAttribute.INPUT_SOURCE
        ]
        == "hdmi2"
    )

    await _call(
        hass,
        MediaPlayerService.SELECT_SOURCE,
        entity_id,
        **{MediaPlayerServiceArgument.SOURCE: "hdmi1"},
    )
    mock_projector.select_video_source.assert_awaited_with("hdmi")
    assert (
        hass.states.get(entity_id).attributes[
            MediaPlayerEntityStateAttribute.INPUT_SOURCE
        ]
        == "hdmi1"
    )


@pytest.mark.parametrize(
    ("method", "service", "data", "translation_key"),
    [
        ("turn_on", SERVICE_TURN_ON, {}, "turn_on_failed"),
        ("turn_off", SERVICE_TURN_OFF, {}, "turn_off_failed"),
        (
            "mute",
            SERVICE_VOLUME_MUTE,
            {MediaPlayerServiceArgument.IS_VOLUME_MUTED: True},
            "volume_failed",
        ),
        (
            "unmute",
            SERVICE_VOLUME_MUTE,
            {MediaPlayerServiceArgument.IS_VOLUME_MUTED: False},
            "volume_failed",
        ),
        (
            "volume_level",
            SERVICE_VOLUME_SET,
            {MediaPlayerServiceArgument.VOLUME_LEVEL: 0.2},
            "volume_failed",
        ),
        ("volume_up", SERVICE_VOLUME_UP, {}, "volume_failed"),
        ("volume_down", SERVICE_VOLUME_DOWN, {}, "volume_failed"),
        (
            "select_video_source",
            MediaPlayerService.SELECT_SOURCE,
            {MediaPlayerServiceArgument.SOURCE: "hdmi2"},
            "source_failed",
        ),
    ],
)
async def test_action_failed(
    hass: HomeAssistant,
    entity_id: str,
    mock_projector: MagicMock,
    method: str,
    service: str,
    data: dict[str, object],
    translation_key: str,
) -> None:
    """Test an action the projector doesn't carry out raises an error."""
    getattr(mock_projector, method).return_value = False

    with pytest.raises(HomeAssistantError) as exc_info:
        await _call(hass, service, entity_id, **data)

    assert exc_info.value.translation_key == translation_key


@pytest.mark.parametrize(
    "side_effect",
    [BenQPromptTimeoutError(), BenQConnectionError("Connection refused")],
)
async def test_action_communication_error(
    hass: HomeAssistant,
    entity_id: str,
    mock_projector: MagicMock,
    side_effect: Exception,
) -> None:
    """Test an error while communicating with the projector raises an error."""
    mock_projector.turn_off.side_effect = side_effect

    with pytest.raises(HomeAssistantError) as exc_info:
        await _call(hass, SERVICE_TURN_OFF, entity_id)

    assert exc_info.value.translation_key == "communication_error"
    assert exc_info.value.translation_placeholders == {
        "entity": entity_id,
        "error": str(side_effect),
    }


@pytest.mark.parametrize(
    ("volume", "method", "service"),
    [(20, "volume_up", SERVICE_VOLUME_UP), (0, "volume_down", SERVICE_VOLUME_DOWN)],
)
async def test_volume_limit(
    hass: HomeAssistant,
    entity_id: str,
    mock_projector: MagicMock,
    volume: int,
    method: str,
    service: str,
) -> None:
    """Test turning the volume up or down at its limit sends nothing."""
    mock_projector.volume = volume

    await _call(hass, service, entity_id)

    getattr(mock_projector, method).assert_not_awaited()


async def test_coordinator_update_failed(
    hass: HomeAssistant, entity_id: str, mock_config_entry: MockConfigEntry
) -> None:
    """Test the media player is unavailable when the coordinator's last update failed."""
    coordinator = mock_config_entry.runtime_data
    coordinator.data = {}
    coordinator.last_update_success = False
    coordinator.async_update_listeners()
    await hass.async_block_till_done()

    assert hass.states.get(entity_id).state == STATE_UNAVAILABLE
