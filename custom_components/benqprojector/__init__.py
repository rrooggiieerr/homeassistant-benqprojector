"""The BenQ Projector integration."""

import logging
import re
from typing import Any

import probatio

from benqprojector import BenQProjectorSerial
from benqprojector.benqclasses import BenQProjectorError
from benqprojector.benqconnection import BenQConnectionError
from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.const import (
    CONF_DEVICE_ID,
    CONF_HOST,
    CONF_MAC,
    CONF_PORT,
    CONF_TYPE,
    Platform,
)
from homeassistant.core import HomeAssistant, ServiceCall, SupportsResponse, callback
from homeassistant.exceptions import (
    ConfigEntryNotReady,
    HomeAssistantError,
    ServiceValidationError,
)
from homeassistant.helpers import device_registry as dr, entity_registry as er
import homeassistant.helpers.config_validation as cv
from homeassistant.helpers.device_registry import format_mac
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
    Platform.BINARY_SENSOR,
    Platform.MEDIA_PLAYER,
    Platform.NUMBER,
    Platform.SELECT,
    Platform.SENSOR,
    Platform.SWITCH,
]

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

# The unique ID of older entries can be a MAC address, like 0:17:ca:e4:8d:30
MAC_RE = re.compile(r"^[0-9a-f]{1,2}(:[0-9a-f]{1,2}){5}$")

CONF_SERVICE_COMMAND = "command"
CONF_SERVICE_ACTION = "action"

SERVICE_SEND_SCHEMA = probatio.Schema(
    {
        probatio.Required(CONF_DEVICE_ID): cv.string,
        probatio.Required(CONF_SERVICE_COMMAND): cv.string,
        probatio.Optional(CONF_SERVICE_ACTION, default="?"): cv.string,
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
    device, entry = dr.async_get_device_and_config_entry_for_domain(
        hass, device_id, domain=DOMAIN
    )
    if device is None:
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="unknown_device",
            translation_placeholders={"device_id": device_id},
        )

    if entry is None or entry.state is not ConfigEntryState.LOADED:
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="device_not_loaded",
            translation_placeholders={"device_id": device_id},
        )

    coordinator: BenQProjectorCoordinator = entry.runtime_data
    return coordinator


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Set up the BenQ Projector services."""

    async def async_handle_send(call: ServiceCall) -> dict[str, Any]:
        """Handle the send service call."""
        coordinator = _async_get_coordinator(hass, call.data[CONF_DEVICE_ID])
        command: str = call.data[CONF_SERVICE_COMMAND]
        action: str = call.data[CONF_SERVICE_ACTION]

        response = await coordinator.projector.send_command(command, action, False)

        return {"response": response}

    async def async_handle_send_raw(call: ServiceCall) -> dict[str, Any]:
        """Handle the send_raw service call."""
        coordinator = _async_get_coordinator(hass, call.data[CONF_DEVICE_ID])
        command: str = call.data[CONF_SERVICE_COMMAND]

        try:
            response = await coordinator.async_send_raw_command(command)
        except BenQProjectorError as ex:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="communication_error",
                translation_placeholders={"error": str(ex)},
            ) from ex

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
    # Older versions accepted an interval of 0, which the library refuses
    interval = entry.options.get(CONF_INTERVAL) or CONF_DEFAULT_INTERVAL

    if conf_type == CONF_TYPE_TELNET:
        serial_port = f"socket://{entry.data[CONF_HOST]}:{entry.data[CONF_PORT]}"
        baud_rate = 2400
    else:
        serial_port = entry.data[CONF_SERIAL_PORT]
        baud_rate = entry.data[CONF_BAUD_RATE]

    projector = BenQProjectorSerial(serial_port, baud_rate, model)

    entity_registry = er.async_get(hass)

    @callback
    def _async_migrate_entity_entry(
        registry_entry: er.RegistryEntry,
    ) -> dict[str, Any] | None:
        """Migrate an old unique ID to <config entry id>-<key>.

        Old unique IDs start with the unique ID of the projector, which was its serial port,
        host:port or MAC address.
        """
        prefix = f"{registry_entry.config_entry_id}-"
        if registry_entry.unique_id.startswith(prefix):
            # Already migrated
            return None
        if "-" not in registry_entry.unique_id:
            # Not <prefix>-<key>, the integration never made such an ID, keep it for sanity
            return None

        key = registry_entry.unique_id.rsplit("-", 1)[1]
        if registry_entry.domain == Platform.MEDIA_PLAYER and key == "mediaplayer":
            key = "projector"
        new_unique_id = f"{prefix}{key}"

        if entity_registry.async_get_entity_id(
            registry_entry.domain, DOMAIN, new_unique_id
        ):
            _LOGGER.warning(
                "Unable to migrate %s to unique ID %s, it is already in use",
                registry_entry.entity_id,
                new_unique_id,
            )
            return None

        _LOGGER.debug(
            "Migrating %s from unique ID %s to %s",
            registry_entry.entity_id,
            registry_entry.unique_id,
            new_unique_id,
        )
        return {"new_unique_id": new_unique_id}

    await er.async_migrate_entries(hass, entry.entry_id, _async_migrate_entity_entry)

    # Open the connection. A serial to network bridge can accept only one client, so the
    # connection is closed again when the setup doesn't complete, else Home Assistant can't
    # connect when it retries.
    try:
        connected = await projector.connect(interval=interval)
    except (BenQProjectorError, BenQConnectionError) as ex:
        await projector.disconnect()
        raise ConfigEntryNotReady(
            translation_domain=DOMAIN,
            translation_key="cannot_connect",
            translation_placeholders={"serial_port": serial_port},
        ) from ex
    if not connected:
        await projector.disconnect()
        raise ConfigEntryNotReady(
            translation_domain=DOMAIN,
            translation_key="cannot_connect",
            translation_placeholders={"serial_port": serial_port},
        )

    _LOGGER.info("Device %s is available", projector.unique_id)

    # The projector's MAC address is the only stable unique ID, not every projector reports it.
    # The library uses the MAC address as unique ID when it knows it, else the serial port.
    mac = (
        format_mac(projector.unique_id) if projector.unique_id != serial_port else None
    )
    if mac is None:
        # Not reported now, the projector can be off, so keep a MAC address known before
        mac = entry.data.get(CONF_MAC)
    if mac is None and entry.unique_id and MAC_RE.match(entry.unique_id):
        mac = entry.unique_id
    if entry.unique_id != mac or entry.data.get(CONF_MAC) != mac:
        # Older entries have the serial port as unique ID, which can change
        data = {key: value for key, value in entry.data.items() if key != CONF_MAC}
        if mac:
            data[CONF_MAC] = mac
        hass.config_entries.async_update_entry(entry, unique_id=mac, data=data)

    # Older devices have the serial port or MAC address as identifier
    device_id = entry.unique_id or entry.entry_id
    device_registry = dr.async_get(hass)
    for device in dr.async_entries_for_config_entry(device_registry, entry.entry_id):
        if (DOMAIN, device_id) not in device.identifiers:
            _LOGGER.debug(
                "Migrating device %s to identifier %s", device.name, device_id
            )
            device_registry.async_update_device(
                device.id,
                new_identifiers={
                    identifier
                    for identifier in device.identifiers
                    if identifier[0] != DOMAIN
                }
                | {(DOMAIN, device_id)},
            )

    coordinator = BenQProjectorCoordinator(hass, entry, projector)

    entry.runtime_data = coordinator

    try:
        await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    except Exception:
        await projector.disconnect()
        raise

    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a config entry."""
    if unload_ok := await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        await entry.runtime_data.async_disconnect()

    return unload_ok
