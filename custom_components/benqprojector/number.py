"""Creates Number entities for the BenQ Projector Home Assistant integration."""

import logging

from benqprojector import BenQProjector
from homeassistant.components.number import NumberEntity, NumberEntityDescription
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers.entity import EntityCategory
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import BenQProjectorCoordinator
from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the BenQ Serial Projector number."""
    coordinator: BenQProjectorCoordinator = config_entry.runtime_data

    entity_descriptions = [
        NumberEntityDescription(key="con", translation_key="con", native_max_value=100),
        NumberEntityDescription(key="bri", translation_key="bri", native_max_value=100),
        NumberEntityDescription(
            key="color", translation_key="color", native_max_value=20
        ),
        NumberEntityDescription(
            key="sharp", translation_key="sharp", native_max_value=20
        ),
        NumberEntityDescription(
            key="micvol", translation_key="micvol", native_max_value=20
        ),
        NumberEntityDescription(
            key="keyst",
            translation_key="keyst",
            native_max_value=20,
            entity_category=EntityCategory.CONFIG,
            entity_registry_enabled_default=False,
        ),
        NumberEntityDescription(
            key="hkeystone",
            translation_key="hkeystone",
            native_max_value=20,
            entity_category=EntityCategory.CONFIG,
            entity_registry_enabled_default=False,
        ),
        NumberEntityDescription(
            key="vkeystone",
            translation_key="vkeystone",
            native_max_value=20,
            entity_category=EntityCategory.CONFIG,
            entity_registry_enabled_default=False,
        ),
        NumberEntityDescription(
            key="rgain",
            translation_key="rgain",
            native_max_value=200,
            entity_category=EntityCategory.CONFIG,
            entity_registry_enabled_default=False,
        ),
        NumberEntityDescription(
            key="ggain",
            translation_key="ggain",
            native_max_value=200,
            entity_category=EntityCategory.CONFIG,
            entity_registry_enabled_default=False,
        ),
        NumberEntityDescription(
            key="bgain",
            translation_key="bgain",
            native_max_value=200,
            entity_category=EntityCategory.CONFIG,
            entity_registry_enabled_default=False,
        ),
        NumberEntityDescription(
            key="roffset",
            translation_key="roffset",
            native_max_value=511,
            entity_category=EntityCategory.CONFIG,
            entity_registry_enabled_default=False,
        ),
        NumberEntityDescription(
            key="goffset",
            translation_key="goffset",
            native_max_value=511,
            entity_category=EntityCategory.CONFIG,
            entity_registry_enabled_default=False,
        ),
        NumberEntityDescription(
            key="boffset",
            translation_key="boffset",
            native_max_value=511,
            entity_category=EntityCategory.CONFIG,
            entity_registry_enabled_default=False,
        ),
        # NumberEntityDescription(key="gamma", translation_key="gamma", native_min_value=1.6, native_max_value=2.8, native_step=0.1, entity_category=EntityCategory.CONFIG, entity_registry_enabled_default=False,),
        NumberEntityDescription(
            key="hdrbri",
            translation_key="hdrbri",
            native_min_value=-2,
            native_max_value=2,
            entity_category=EntityCategory.CONFIG,
            entity_registry_enabled_default=False,
        ),
    ]

    entities = []

    for entity_description in entity_descriptions:
        if coordinator.supports_command(entity_description.key):
            entities.append(
                BenQProjectorNumber(
                    coordinator, entity_description, config_entry.entry_id
                )
            )

    async_add_entities(entities)


class BenQProjectorNumber(CoordinatorEntity, NumberEntity):
    """Base BenQ Projector Number."""

    _attr_has_entity_name = True
    _attr_available = False
    _attr_native_min_value = 0
    _attr_native_step = 1
    _attr_native_value = None

    def __init__(
        self,
        coordinator: BenQProjectorCoordinator,
        entity_description: NumberEntityDescription,
        config_entry_id: str,
    ) -> None:
        """Initialize the number."""
        super().__init__(coordinator, entity_description.key)

        self._attr_device_info = coordinator.device_info
        self._attr_unique_id = f"{config_entry_id}-{entity_description.key}"

        self.entity_description = entity_description

        if value_range := coordinator.projector.value_ranges.get(
            entity_description.key
        ):
            self._attr_native_min_value, self._attr_native_max_value = value_range

    async def async_added_to_hass(self) -> None:
        """Called when number is added to Home Assistant."""
        await super().async_added_to_hass()

        if self.coordinator.data and (
            native_value := self.coordinator.data.get(self.entity_description.key)
        ):
            try:
                self._attr_native_value = float(native_value)
                self._attr_available = True
                self.async_write_ha_state()
            except ValueError as ex:
                _LOGGER.error(
                    "ValueError for %s = %s, %s",
                    self.entity_description.key,
                    self.coordinator.data.get(self.entity_description.key),
                    ex,
                )
            except TypeError as ex:
                _LOGGER.error("TypeError for %s, %s", self.entity_description.key, ex)
        else:
            _LOGGER.debug("%s is not available", self.entity_description.key)

    @property
    def available(self) -> bool:
        """Return if entity is available."""
        if not self._attr_available:
            return self._attr_available

        return self.coordinator.last_update_success

    @callback
    def _handle_coordinator_update(self) -> None:
        """Handle updated data from the coordinator."""
        if self.entity_description.key in self.coordinator.data:
            try:
                self._attr_native_value = float(
                    self.coordinator.data.get(self.entity_description.key)
                )
                self._attr_available = True
            except ValueError:
                _LOGGER.exception(
                    "ValueError for %s = %s",
                    self.entity_description.key,
                    self.coordinator.data.get(self.entity_description.key),
                )
                self._attr_available = False
            except TypeError:
                _LOGGER.exception("TypeError for %s", self.entity_description.key)
                self._attr_available = False
        elif self.coordinator.power_status in [
            BenQProjector.POWERSTATUS_POWERINGON,
            BenQProjector.POWERSTATUS_ON,
        ]:
            self._attr_available = True
        else:
            self._attr_available = False

        self.async_write_ha_state()

    async def _async_set_absolute_value(self, value: float) -> None:
        """Set the value directly, for projectors that accept absolute values."""
        if self.coordinator.power_status != BenQProjector.POWERSTATUS_ON:
            raise HomeAssistantError(
                translation_domain=DOMAIN, translation_key="projector_not_on"
            )
        key = self.entity_description.key
        wanted = int(value)
        current = await self.coordinator.async_set_value(key, wanted)
        if current is not None:
            self._attr_native_value = float(current)
            self.async_write_ha_state()
        if current != wanted:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="value_not_confirmed",
                translation_placeholders={"command": key, "value": str(wanted)},
            )

    async def async_set_native_value(self, value: float) -> None:
        """Set the value, directly where the projector supports it."""
        key = self.entity_description.key
        projector = self.coordinator.projector
        if key in projector.value_ranges and not float(value).is_integer():
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="value_not_whole",
                translation_placeholders={"value": str(value)},
            )

        if projector.supports_absolute_value(key):
            await self._async_set_absolute_value(value)
            return

        if key in projector.unconfirmed_commands:
            # Stepping waits for a response that never comes and stops after one step
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="needs_prompt",
                translation_placeholders={"command": key},
            )

        if self.coordinator.power_status == BenQProjector.POWERSTATUS_ON:
            if self._attr_native_value == value:
                return

            if self._attr_native_value is None:
                raise HomeAssistantError(
                    translation_domain=DOMAIN,
                    translation_key="value_unknown",
                    translation_placeholders={"command": key},
                )

            while self._attr_native_value < value:
                if (
                    await self.coordinator.async_send_command(
                        self.entity_description.key, "+"
                    )
                    == "+"
                ):
                    self._attr_native_value += self._attr_native_step
                else:
                    break

            while self._attr_native_value > value:
                if (
                    await self.coordinator.async_send_command(
                        self.entity_description.key, "-"
                    )
                    == "-"
                ):
                    self._attr_native_value -= self._attr_native_step
                else:
                    break

            self.async_write_ha_state()
        else:
            self._attr_available = False

        self.async_write_ha_state()
