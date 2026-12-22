"""Tests for the BenQ Projector custom integration."""

from typing import Any
from unittest.mock import MagicMock

from pytest_homeassistant.common import MockConfigEntry

from custom_components.benqprojector.const import DOMAIN
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er

SERIAL_PORT = "/dev/ttyUSB0"
BAUD_RATE = 115200
MODEL = "W1110"
MAC_ADDRESS = "00:11:22:aa:bb:cc"
HOST = "192.0.2.1"
URL = f"socket://{HOST}:8000"


async def setup_integration(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    """Set up the BenQ Projector integration for testing."""
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


async def push_update(
    hass: HomeAssistant, projector: MagicMock, command: str, value: Any
) -> None:
    """Let the projector report a new value to the listener of the coordinator."""
    projector.values[command] = value
    for call in projector.add_listener.call_args_list:
        if call.args and callable(call.args[0]):
            call.args[0](command, value)
    await hass.async_block_till_done()


def get_entity_id(
    hass: HomeAssistant, domain: str, entry: MockConfigEntry, key: str
) -> str:
    """Return the entity ID of an entity of the config entry, by its key."""
    entity_id = er.async_get(hass).async_get_entity_id(
        domain, DOMAIN, f"{entry.entry_id}-{key}"
    )
    assert entity_id, f"No {domain} entity for {key}"
    return entity_id


async def setup_platform_after_update(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    projector: MagicMock,
    platforms: list[Platform],
    platform: Platform,
    command: str,
    value: Any,
) -> None:
    """Set up a platform after the projector reported a value.

    The entities then find the value in the coordinator when they are added. platforms is the
    list which replaces PLATFORMS of the integration.
    """
    platforms.clear()
    await setup_integration(hass, entry)
    await push_update(hass, projector, command, value)

    platforms.append(platform)
    await hass.config_entries.async_forward_entry_setups(entry, [platform])
    await hass.async_block_till_done()
