"""Fixtures for the BenQ Projector integration tests."""

from collections.abc import Generator
from unittest.mock import AsyncMock, MagicMock, patch

from benqprojector import BenQProjector
import pytest
from pytest_homeassistant.common import MockConfigEntry

from custom_components.benqprojector.const import (
    CONF_BAUD_RATE,
    CONF_MODEL,
    CONF_SERIAL_PORT,
    DOMAIN,
)
from homeassistant.core import HomeAssistant

from . import BAUD_RATE, MODEL, SERIAL_PORT

# The commands the mocked projector supports
COMMANDS = {
    "pow",
    "sour",
    "vol",
    "mute",
    "con",
    "bri",
    "appmod",
    "asp",
    "ltim",
    "blank",
}


@pytest.fixture(autouse=True)
def mock_usb(hass: HomeAssistant) -> None:
    """Mock the USB component to prevent setup failures."""
    hass.config.components.add("usb")


@pytest.fixture
def mock_setup_entry() -> Generator[AsyncMock]:
    """Prevent the config entry from being set up."""
    with patch(
        "custom_components.benqprojector.async_setup_entry", return_value=True
    ) as mock_setup:
        yield mock_setup


@pytest.fixture
def mock_config_entry() -> MockConfigEntry:
    """Return an existing BenQ Projector config entry, of a projector without MAC address."""
    return MockConfigEntry(
        domain=DOMAIN,
        title=f"BenQ {MODEL}",
        data={
            CONF_MODEL: MODEL,
            CONF_SERIAL_PORT: SERIAL_PORT,
            CONF_BAUD_RATE: BAUD_RATE,
        },
    )


@pytest.fixture
def mock_projector() -> MagicMock:
    """Return a mocked projector, which is on."""
    projector = MagicMock()
    for name in (
        "POWERSTATUS_UNKNOWN",
        "POWERSTATUS_OFF",
        "POWERSTATUS_POWERINGON",
        "POWERSTATUS_ON",
        "POWERSTATUS_POWERINGOFF",
    ):
        setattr(projector, name, getattr(BenQProjector, name))

    # The library uses the MAC address as unique ID when it knows it, else the serial port
    projector.unique_id = SERIAL_PORT
    projector.connection = SERIAL_PORT
    projector.model = MODEL
    projector.power_status = BenQProjector.POWERSTATUS_ON

    projector.volume = 10
    projector.muted = False
    projector.video_source = "hdmi"
    projector.video_sources = ["hdmi", "hdmi2", "rgb", "vid"]
    projector.audio_sources = ["hdmi", "rgb"]
    projector.picture_modes = ["cine", "dynamic", "dci-p3"]
    projector.color_temperatures = ["warm", "normal", "cool"]
    projector.aspect_ratios = ["4:3", "16:9", "auto"]
    projector.lamp_modes = ["lnor", "eco"]
    projector.threed_modes = ["off", "auto"]
    projector.projector_positions = ["ft", "re", "rc", "fc"]
    projector.menu_positions = ["cen", "tl"]

    projector.supports_command.side_effect = lambda command: command in COMMANDS
    # The latest value of every command the projector reported
    projector.values = {}

    projector.connect = AsyncMock(return_value=True)
    projector.disconnect = AsyncMock()
    projector.send_command = AsyncMock()
    projector.send_raw_command = AsyncMock()
    for method in (
        "turn_on",
        "turn_off",
        "mute",
        "unmute",
        "volume_level",
        "volume_up",
        "volume_down",
        "select_video_source",
    ):
        setattr(projector, method, AsyncMock(return_value=True))

    return projector


@pytest.fixture
def mock_projector_class(mock_projector: MagicMock) -> Generator[MagicMock]:
    """Patch BenQProjectorSerial, used by both the config flow and setup."""
    with (
        patch(
            "custom_components.benqprojector.BenQProjectorSerial",
            return_value=mock_projector,
        ) as mock_class,
        patch(
            "custom_components.benqprojector.config_flow.BenQProjectorSerial",
            new=mock_class,
        ),
    ):
        yield mock_class


@pytest.fixture
def mock_no_platforms() -> Generator[None]:
    """Set up the config entry without loading any platforms."""
    with patch("custom_components.benqprojector.PLATFORMS", []):
        yield
