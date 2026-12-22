"""Tests for the BenQ Projector diagnostics."""

from unittest.mock import MagicMock

from benqprojector import BenQProjector
import pytest
from pytest_homeassistant.common import MockConfigEntry
from pytest_homeassistant.components.diagnostics import get_diagnostics_for_config_entry
from pytest_homeassistant.typing import ClientSessionGenerator

from custom_components.benqprojector.const import CONF_SERIAL_PORT
from homeassistant.components.diagnostics import REDACTED
from homeassistant.const import CONF_MAC
from homeassistant.core import HomeAssistant

from . import MAC_ADDRESS, MODEL, SERIAL_PORT, push_update, setup_integration
from .conftest import COMMANDS


@pytest.mark.usefixtures("mock_projector_class", "mock_no_platforms")
async def test_diagnostics(
    hass: HomeAssistant,
    hass_client: ClientSessionGenerator,
    mock_config_entry: MockConfigEntry,
    mock_projector: MagicMock,
) -> None:
    """Test the diagnostics, with the MAC address redacted.

    Of the MAC address the first 3 bytes, of the manufacturer, are kept.
    """
    mock_projector.unique_id = MAC_ADDRESS
    mock_projector.connected.return_value = True
    mock_projector.supported_commands = sorted(COMMANDS)
    mock_projector.audio_source = "hdmi"
    mock_projector.picture_mode = "cine"
    mock_projector.color_temperature = "normal"
    mock_projector.aspect_ratio = "16:9"
    mock_projector.projector_position = "ft"
    mock_projector.lamp_mode = "eco"
    mock_projector.threed_mode = "off"
    mock_projector.lamp_time = 1234
    await setup_integration(hass, mock_config_entry)
    await push_update(hass, mock_projector, "appmod", "cine")

    diagnostics = await get_diagnostics_for_config_entry(
        hass, hass_client, mock_config_entry
    )

    assert diagnostics["entry"]["unique_id"] == REDACTED
    assert diagnostics["entry"]["data"][CONF_MAC] == "00:11:22:**:**:**"
    assert diagnostics["entry"]["data"][CONF_SERIAL_PORT] == SERIAL_PORT
    assert diagnostics["projector"] == {
        "model": MODEL,
        "connected": True,
        "supported_commands": sorted(COMMANDS),
        "video_sources": ["hdmi", "hdmi2", "rgb", "vid"],
        "audio_sources": ["hdmi", "rgb"],
        "picture_modes": ["cine", "dynamic", "dci-p3"],
        "color_temperatures": ["warm", "normal", "cool"],
        "aspect_ratios": ["4:3", "16:9", "auto"],
        "projector_positions": ["ft", "re", "rc", "fc"],
        "lamp_modes": ["lnor", "eco"],
        "threed_modes": ["off", "auto"],
        "menu_positions": ["cen", "tl"],
    }
    assert diagnostics["state"] == {
        "power_status": BenQProjector.POWERSTATUS_ON,
        "volume": 10,
        "muted": False,
        "video_source": "hdmi",
        "audio_source": "hdmi",
        "picture_mode": "cine",
        "color_temperature": "normal",
        "aspect_ratio": "16:9",
        "projector_position": "ft",
        "lamp_mode": "eco",
        "threed_mode": "off",
        "lamp_time": 1234,
    }
    assert diagnostics["values"] == {"appmod": "cine"}
