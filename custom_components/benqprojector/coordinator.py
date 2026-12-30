"""Data update coordinator for the BenQ Projector integration."""

from collections.abc import Callable
import logging
from typing import Any

from benqprojector import BenQProjector
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_MAC
from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.device_registry import CONNECTION_NETWORK_MAC, DeviceInfo
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator

from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)


class BenQProjectorCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """BenQ Projector Data Update Coordinator."""

    model: str | None = None
    device_info: DeviceInfo

    def __init__(
        self, hass: HomeAssistant, entry: ConfigEntry, projector: BenQProjector
    ) -> None:
        """Initialize BenQ Projector Data Update Coordinator."""
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            # Name of the data. For logging purposes.
            name=__name__,
        )

        self.projector = projector

        # To log once when the projector can't be reached and once when it's back
        self._reachable = True

        self.model = self.projector.model

        # The MAC address if the projector reports it, else the config entry
        self.unique_id = entry.unique_id or entry.entry_id
        mac = entry.data.get(CONF_MAC)
        self.device_info = DeviceInfo(
            identifiers={(DOMAIN, self.unique_id)},
            connections={(CONNECTION_NETWORK_MAC, mac)} if mac else set(),
            name=f"BenQ {self.model}",
            model=self.model,
            manufacturer="BenQ",
        )
        # Firmware is read once per power cycle. Component versions are included
        # in the diagnostic values without creating entities for them.
        for key in (
            "sysfwversion",
            "mcufwversion",
            "lanfwversion",
            "scalerfwversion",
            "formatfwversion",
        ):
            if self.supports_command(key):
                self.projector.add_listener(command=key)
        self.projector.add_listener(self._listener)

    @property
    def power_status(self) -> Any:
        """Return the power status of the projector."""
        return self.projector.power_status

    @property
    def volume(self) -> Any:
        """Return the current volume level."""
        return self.projector.volume

    @property
    def muted(self) -> Any:
        """Return whether the projector is muted."""
        return self.projector.muted

    @property
    def video_source(self) -> Any:
        """Return the current video source."""
        return self.projector.video_source

    @property
    def video_sources(self) -> Any:
        """Return the available video sources."""
        return self.projector.video_sources

    @callback
    def _listener(self, command: str, data: Any) -> None:
        if command == "sysfwversion" and data:
            self.device_info.sw_version = data
            registry = dr.async_get(self.hass)
            assert self.config_entry is not None
            device = registry.async_get_device_by_identifier(
                (DOMAIN, self.unique_id), self.config_entry.entry_id
            )
            if device and device.sw_version != data:
                registry.async_update_device(device.id, sw_version=data)

        if command == "pow":
            if data == BenQProjector.POWERSTATUS_UNKNOWN:
                if self._reachable:
                    _LOGGER.info(
                        "BenQ %s on %s is unavailable",
                        self.model,
                        self.projector.connection,
                    )
                    self._reachable = False
            elif not self._reachable:
                _LOGGER.info(
                    "BenQ %s on %s is available again",
                    self.model,
                    self.projector.connection,
                )
                self._reachable = True

        self.async_set_updated_data({command: data})

    # async def async_connect(self):
    #     try:
    #         if not await self.projector.connect():
    #             raise ConfigEntryNotReady(
    #                 f"Unable to connect to BenQ projector on {self.projector.connection}"
    #             )
    #     except TimeoutError as ex:
    #         raise ConfigEntryNotReady(
    #             f"Unable to connect to BenQ projector on {self.projector.connection}", ex
    #         )
    #
    #     _LOGGER.debug("Connected to BenQ projector on %s", self.projector.connection)
    #
    #     self.unique_id = self.projector.unique_id
    #     model = self.projector.model
    #
    #     self.device_info = DeviceInfo(
    #         identifiers={(DOMAIN, self.unique_id)},
    #         name=f"BenQ {model}",
    #         model=model,
    #         manufacturer="BenQ",
    #     )

    async def async_disconnect(self) -> None:
        """Disconnect from the projector."""
        await self.projector.disconnect()
        _LOGGER.debug(
            "Disconnected from BenQ projector on %s", self.projector.connection
        )

    @callback
    def async_add_listener(
        self, update_callback: CALLBACK_TYPE, context: Any = None
    ) -> Callable[[], None]:
        """Register a listener for a projector command."""
        self.projector.add_listener(command=context)

        return super().async_add_listener(update_callback, context)

    def supports_command(self, command: str) -> Any:
        """Return whether the projector supports a command."""
        return self.projector.supports_command(command)

    async def async_send_command(
        self, command: str, action: str | None = None
    ) -> str | None:
        """Send a command to the projector."""
        if action:
            return await self.projector.send_command(command, action)
        return await self.projector.send_command(command)

    async def async_send_raw_command(self, command: str) -> Any:
        """Send a raw command to the projector."""
        return await self.projector.send_raw_command(command)

    async def async_turn_on(self) -> bool:
        """Turn the projector on."""
        return await self.projector.turn_on()

    async def async_turn_off(self) -> bool:
        """Turn the projector off."""
        return await self.projector.turn_off()

    async def async_mute(self) -> bool:
        """Mute the projector."""
        return bool(await self.projector.mute())

    async def async_unmute(self) -> bool:
        """Unmute the projector."""
        return bool(await self.projector.unmute())

    async def async_volume_level(self, volume: int) -> bool:
        """Set the projector volume level."""
        return await self.projector.volume_level(volume)

    async def async_volume_up(self) -> bool:
        """Increase the projector volume."""
        return await self.projector.volume_up()

    async def async_volume_down(self) -> bool:
        """Decrease the projector volume."""
        return await self.projector.volume_down()

    async def async_select_video_source(self, source: str) -> bool:
        """Select the projector video source."""
        return await self.projector.select_video_source(source)
