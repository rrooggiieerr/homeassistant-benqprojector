"""Creates Media Player entities for the BenQ Projector Home Assistant integration."""

import logging

from benqprojector import BenQProjector
from homeassistant.components.media_player import (
    MediaPlayerDeviceClass,
    MediaPlayerEntity,
    MediaPlayerEntityFeature,
    MediaPlayerState,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import BenQProjectorCoordinator
from .entity import BenQEntity, handle_benq_action_errors

_LOGGER = logging.getLogger(__name__)

# The projector handles one command at a time
PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the BenQ Projector media player."""
    coordinator: BenQProjectorCoordinator = config_entry.runtime_data

    async_add_entities([BenQProjectorMediaPlayer(coordinator, config_entry.entry_id)])


class BenQProjectorMediaPlayer(BenQEntity, MediaPlayerEntity):
    """Base BenQ Projector Media Player."""

    _attr_name = None
    _attr_device_class = MediaPlayerDeviceClass.PROJECTOR
    _attr_translation_key = "projector"

    _attr_state = None

    _attr_source_list = None
    _attr_source = None

    _attr_is_volume_muted = None
    _attr_volume_level = None

    def __init__(
        self, coordinator: BenQProjectorCoordinator, config_entry_id: str
    ) -> None:
        """Initialize the media player.

        Not every projector has a speaker, the volume controls are only offered when the
        projector supports them.
        """
        super().__init__(coordinator, config_entry_id)

        self._attr_supported_features = (
            MediaPlayerEntityFeature.TURN_ON
            | MediaPlayerEntityFeature.TURN_OFF
            | MediaPlayerEntityFeature.SELECT_SOURCE
        )
        if coordinator.supports_command("vol"):
            self._attr_supported_features |= (
                MediaPlayerEntityFeature.VOLUME_SET
                | MediaPlayerEntityFeature.VOLUME_STEP
            )
        if coordinator.supports_command("mute"):
            self._attr_supported_features |= MediaPlayerEntityFeature.VOLUME_MUTE

    def _get_source_translation_key(self, source: str) -> str:
        """Get source translation keys.

        Projectors can have 1 or multiple sources for HDMI, RGB and YPBR. In case multiple sources
        of the same kind are present the source translation should include a sequence number, if
        only one source of a kind is present no sequence number is needed in the translation.
        """

        source_translation_key = source
        source_list = self._attr_source_list or []
        if (
            source in ("hdmi", "rgb", "ypbr")
            and len([s for s in source_list if s.startswith(source)]) > 1
        ):
            # More than 1 source of this kind present, add "1" to the source to use the translation
            # with sequence number.
            source_translation_key = source + "1"
        return source_translation_key

    async def async_added_to_hass(self) -> None:
        """Called when media player is added to Home Assistant."""
        await super().async_added_to_hass()

        self._attr_source_list = self.coordinator.video_sources
        source_list = [
            self._get_source_translation_key(source)
            for source in self.coordinator.video_sources or []
        ]
        self._attr_source_list = source_list

        if self.coordinator.power_status == BenQProjector.POWERSTATUS_UNKNOWN:
            _LOGGER.debug("Projector is not available")
            self._attr_available = False
        elif self.coordinator.power_status in [
            BenQProjector.POWERSTATUS_POWERINGON,
            BenQProjector.POWERSTATUS_ON,
        ]:
            self._attr_state = MediaPlayerState.ON

            if self.coordinator.volume is not None:
                self._attr_volume_level = self.coordinator.volume / 20

            self._attr_is_volume_muted = self.coordinator.muted

            self._attr_source = self._get_source_translation_key(
                self.coordinator.video_source
            )

            # The projector can't be controlled while it's warming up
            self._attr_available = (
                self.coordinator.power_status == BenQProjector.POWERSTATUS_ON
            )
        elif self.coordinator.power_status == BenQProjector.POWERSTATUS_POWERINGOFF:
            self._attr_state = MediaPlayerState.OFF
            self._attr_available = False
        elif self.coordinator.power_status == BenQProjector.POWERSTATUS_OFF:
            self._attr_state = MediaPlayerState.OFF
            self._attr_available = True

        self.async_write_ha_state()

    @callback
    def _handle_coordinator_update(self) -> None:
        """Handle updated data from the coordinator."""
        if self.coordinator.power_status == BenQProjector.POWERSTATUS_UNKNOWN:
            self._attr_available = False
        elif self.coordinator.power_status in [
            BenQProjector.POWERSTATUS_POWERINGON,
            BenQProjector.POWERSTATUS_ON,
        ]:
            self._attr_state = MediaPlayerState.ON
            # The projector can't be controlled while it's warming up
            self._attr_available = (
                self.coordinator.power_status == BenQProjector.POWERSTATUS_ON
            )
        elif self.coordinator.power_status == BenQProjector.POWERSTATUS_POWERINGOFF:
            self._attr_state = MediaPlayerState.OFF
            self._attr_available = False
        elif self.coordinator.power_status == BenQProjector.POWERSTATUS_OFF:
            self._attr_state = MediaPlayerState.OFF
            self._attr_available = True

        volume = self.coordinator.data.get("vol")
        if volume is not None:
            self._attr_volume_level = volume / 20.0

        if "mute" in self.coordinator.data:
            self._attr_is_volume_muted = self.coordinator.data.get("mute")

        if "sour" in self.coordinator.data:
            self._attr_source = self._get_source_translation_key(
                self.coordinator.data["sour"]
            )

        self.async_write_ha_state()

    @handle_benq_action_errors("turn_on_failed")
    async def async_turn_on(self) -> bool:
        """Turn projector on."""
        if success := await self.coordinator.async_turn_on():
            self._attr_state = MediaPlayerState.ON
            # Turning on also succeeds when the projector is already on
            self._attr_available = (
                self.coordinator.power_status == BenQProjector.POWERSTATUS_ON
            )
        return success

    @handle_benq_action_errors("turn_off_failed")
    async def async_turn_off(self) -> bool:
        """Turn projector off."""
        if success := await self.coordinator.async_turn_off():
            self._attr_state = MediaPlayerState.OFF
            # Turning off also succeeds when the projector is already off
            self._attr_available = (
                self.coordinator.power_status == BenQProjector.POWERSTATUS_OFF
            )
        return success

    @handle_benq_action_errors("volume_failed")
    async def async_mute_volume(self, mute: bool) -> bool:
        """Mute (true) or unmute (false) media player."""
        if mute:
            success = await self.coordinator.async_mute()
        else:
            success = await self.coordinator.async_unmute()
        self._attr_is_volume_muted = self.coordinator.muted
        return success

    @handle_benq_action_errors("volume_failed")
    async def async_set_volume_level(self, volume: float) -> bool:
        """Set volume level, range 0..1."""
        if success := await self.coordinator.async_volume_level(int(volume * 20.0)):
            self._attr_volume_level = self.coordinator.volume / 20.0
        return success

    @handle_benq_action_errors("volume_failed")
    async def async_volume_up(self) -> bool:
        """Increase volume."""
        if self.coordinator.volume is not None and self.coordinator.volume >= 20:
            # Already at the maximum volume
            return True

        if success := await self.coordinator.async_volume_up():
            self._attr_volume_level = self.coordinator.volume / 20.0
            self._attr_is_volume_muted = False
        return success

    @handle_benq_action_errors("volume_failed")
    async def async_volume_down(self) -> bool:
        """Decrease volume."""
        if self.coordinator.volume is not None and self.coordinator.volume <= 0:
            # Already at the minimum volume
            return True

        if success := await self.coordinator.async_volume_down():
            self._attr_volume_level = self.coordinator.volume / 20.0
            self._attr_is_volume_muted = False
        return success

    @handle_benq_action_errors("source_failed")
    async def async_select_source(self, source: str) -> bool:
        """Set the input video source."""
        video_source = source.rstrip("1")
        if success := await self.coordinator.async_select_video_source(video_source):
            self._attr_source = source
        return success
