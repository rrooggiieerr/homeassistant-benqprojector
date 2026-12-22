"""Diagnostics support for the BenQ Projector integration."""

from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_MAC
from homeassistant.core import HomeAssistant

from .coordinator import BenQProjectorCoordinator

# The MAC address is also the unique ID of the config entry
TO_REDACT = {CONF_MAC, "unique_id"}


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: ConfigEntry
) -> dict[str, Any]:
    """Return diagnostics for a config entry."""
    coordinator: BenQProjectorCoordinator = entry.runtime_data
    projector = coordinator.projector

    diagnostics: dict[str, Any] = async_redact_data(
        {
            "entry": entry.as_dict(),
            "projector": {
                "model": projector.model,
                "connected": projector.connected(),
                "supported_commands": projector.supported_commands,
                "video_sources": projector.video_sources,
                "audio_sources": projector.audio_sources,
                "picture_modes": projector.picture_modes,
                "color_temperatures": projector.color_temperatures,
                "aspect_ratios": projector.aspect_ratios,
                "projector_positions": projector.projector_positions,
                "lamp_modes": projector.lamp_modes,
                "threed_modes": projector.threed_modes,
                "menu_positions": projector.menu_positions,
            },
            "state": {
                "power_status": projector.power_status,
                "volume": projector.volume,
                "muted": projector.muted,
                "video_source": projector.video_source,
                "audio_source": projector.audio_source,
                "picture_mode": projector.picture_mode,
                "color_temperature": projector.color_temperature,
                "aspect_ratio": projector.aspect_ratio,
                "projector_position": projector.projector_position,
                "lamp_mode": projector.lamp_mode,
                "threed_mode": projector.threed_mode,
                "lamp_time": projector.lamp_time,
            },
            # The latest value the projector reported of every command
            "values": projector.values,
        },
        TO_REDACT,
    )
    if mac := entry.data.get(CONF_MAC):
        # Keep the manufacturer part of the MAC address, the first 3 bytes.
        # Older entries can have a MAC address like 0:17:ca:e4:8d:30, so
        # split instead of slicing.
        diagnostics["entry"]["data"][CONF_MAC] = ":".join(
            [*mac.split(":")[:3], "**", "**", "**"]
        )

    return diagnostics
