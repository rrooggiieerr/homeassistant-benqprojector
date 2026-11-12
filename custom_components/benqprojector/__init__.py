"""The BenQ Projector integration."""

import logging
from typing import Any

import probatio

from benqprojector import BenQProjectorSerial
from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.const import (
    CONF_DEVICE_ID,
    CONF_HOST,
    CONF_PORT,
    CONF_TYPE,
    Platform,
)
from homeassistant.core import HomeAssistant, ServiceCall, SupportsResponse, callback
from homeassistant.exceptions import ConfigEntryNotReady, ServiceValidationError
from homeassistant.helpers import device_registry as dr, entity_registry as er
import homeassistant.helpers.config_validation as cv
from homeassistant.helpers.typing import ConfigType

from .const import (
    CONF_BAUD_RATE,
    CONF_DEFAULT_INTERVAL,
    CONF_INTERVAL,
    CONF_MODEL,
    CONF_SERIAL_PORT,
    CONF_TYPE_TELNET,
    DOMAIN,
)
from .coordinator import BenQProjectorCoordinator

_LOGGER = logging.getLogger(__name__)

PLATFORMS: list[Platform] = [
    Platform.MEDIA_PLAYER,
    Platform.NUMBER,
    Platform.SELECT,
    Platform.SENSOR,
    Platform.SWITCH,
]

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

CONF_SERVICE_COMMAND = "command"
CONF_SERVICE_ACTION = "action"

SERVICE_SEND_SCHEMA = probatio.Schema(
    {
        probatio.Required(CONF_DEVICE_ID): cv.string,
        probatio.Required(CONF_SERVICE_COMMAND): cv.string,
        probatio.Optional(CONF_SERVICE_ACTION): cv.string,
    }
)
SERVICE_SEND_RAW_SCHEMA = probatio.Schema(
    {
        probatio.Required(CONF_DEVICE_ID): cv.string,
        probatio.Required(CONF_SERVICE_COMMAND): cv.string,
    }
)


@callback
def _async_get_coordinator(
    hass: HomeAssistant, device_id: str
) -> BenQProjectorCoordinator:
    """Return the coordinator of the loaded config entry for the given device."""
    device = dr.async_get(hass).async_get(device_id)
    if device is None:
        raise ServiceValidationError(f"Unknown device {device_id}")

    for entry_id in device.config_entries:
        entry = hass.config_entries.async_get_entry(entry_id)
        if (
            entry is not None
            and entry.domain == DOMAIN
            and entry.state is ConfigEntryState.LOADED
        ):
            coordinator: BenQProjectorCoordinator = entry.runtime_data
            return coordinator

    raise ServiceValidationError(f"Device {device_id} is not a loaded BenQ projector")


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Set up the BenQ Projector services."""

    async def async_handle_send(call: ServiceCall) -> dict[str, Any]:
        """Handle the send service call."""
        coordinator = _async_get_coordinator(hass, call.data[CONF_DEVICE_ID])
        command: str = call.data[CONF_SERVICE_COMMAND]
        action: str | None = call.data.get(CONF_SERVICE_ACTION)

        # A missing action sends a state-only command ("*cmd#"). The library supports
        # this at runtime but declares action as str in send_command's signature.
        response = await coordinator.projector.send_command(command, action, False)  # type: ignore[arg-type]

        return {"response": response}

    async def async_handle_send_raw(call: ServiceCall) -> dict[str, Any]:
        """Handle the send_raw service call."""
        coordinator = _async_get_coordinator(hass, call.data[CONF_DEVICE_ID])
        command: str = call.data[CONF_SERVICE_COMMAND]

        response = await coordinator.async_send_raw_command(command)

        return {"response": response}

    hass.services.async_register(
        DOMAIN,
        "send",
        async_handle_send,
        schema=SERVICE_SEND_SCHEMA,
        supports_response=SupportsResponse.ONLY,
    )

    hass.services.async_register(
        DOMAIN,
        "send_raw",
        async_handle_send_raw,
        schema=SERVICE_SEND_RAW_SCHEMA,
        supports_response=SupportsResponse.ONLY,
    )

    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up BenQ Projector from a config entry."""
    model = entry.data.get(CONF_MODEL)
    conf_type = entry.data.get(CONF_TYPE)
    interval = entry.options.get(CONF_INTERVAL, CONF_DEFAULT_INTERVAL)

    if conf_type == CONF_TYPE_TELNET:
        serial_port = f"socket://{entry.data[CONF_HOST]}:{entry.data[CONF_PORT]}"
        baud_rate = 2400
    else:
        serial_port = entry.data[CONF_SERIAL_PORT]
        baud_rate = entry.data[CONF_BAUD_RATE]

    projector = BenQProjectorSerial(serial_port, baud_rate, model)

    @callback
    def _async_migrate_entity_entry(
        registry_entry: er.RegistryEntry,
    ) -> dict[str, Any] | None:
        """Migrates old unique ID to the new unique ID."""
        if registry_entry.entity_id.startswith(
            "media_player."
        ) and registry_entry.unique_id.endswith("-mediaplayer"):
            _LOGGER.debug("Migrating media_player entity unique id")
            return {"new_unique_id": f"{registry_entry.config_entry_id}-projector"}

        if registry_entry.unique_id.startswith(f"{projector.unique_id}-"):
            new_unique_id = registry_entry.unique_id.replace(
                f"{projector.unique_id}-", f"{registry_entry.config_entry_id}-"
            )
            _LOGGER.debug("Migrating entity unique id")
            return {"new_unique_id": new_unique_id}

        # No migration needed
        return None

    await er.async_migrate_entries(hass, entry.entry_id, _async_migrate_entity_entry)

    # Open the connection.
    if not await projector.connect(interval=interval):
        raise ConfigEntryNotReady(f"Unable to connect to device {projector.unique_id}")

    _LOGGER.info("Device %s is available", projector.unique_id)

    coordinator = BenQProjectorCoordinator(hass, projector)

    entry.runtime_data = coordinator

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    entry.async_on_unload(entry.add_update_listener(update_listener))

    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a config entry."""
    if unload_ok := await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        await entry.runtime_data.async_disconnect()

    return unload_ok


async def update_listener(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Handle options update."""
    hass.config_entries.async_schedule_reload(entry.entry_id)
