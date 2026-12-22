"""Creates Switch entities for the BenQ Projector Home Assistant integration."""

import logging
from typing import Any

from benqprojector import BenQProjector
from homeassistant.components.switch import (
    SwitchDeviceClass,
    SwitchEntity,
    SwitchEntityDescription,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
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
    """Set up the BenQ Projector switch."""
    coordinator: BenQProjectorCoordinator = config_entry.runtime_data

    entity_descriptions = [
        SwitchEntityDescription(
            key="bc",
            translation_key="bc",
        ),
        SwitchEntityDescription(
            key="qas",
            translation_key="qas",
            entity_category=EntityCategory.CONFIG,
            entity_registry_enabled_default=False,
        ),
        SwitchEntityDescription(
            key="directpower",
            translation_key="directpower",
            entity_category=EntityCategory.CONFIG,
            entity_registry_enabled_default=False,
        ),
        SwitchEntityDescription(
            key="autopower",
            translation_key="autopower",
            entity_category=EntityCategory.CONFIG,
            entity_registry_enabled_default=False,
        ),
        SwitchEntityDescription(
            key="standbynet",
            translation_key="standbynet",
            entity_category=EntityCategory.CONFIG,
            entity_registry_enabled_default=False,
        ),
        SwitchEntityDescription(
            key="standbymic",
            translation_key="standbymic",
            entity_category=EntityCategory.CONFIG,
            entity_registry_enabled_default=False,
        ),
        SwitchEntityDescription(
            key="standbymnt",
            translation_key="standbymnt",
            entity_category=EntityCategory.CONFIG,
            entity_registry_enabled_default=False,
        ),
        SwitchEntityDescription(key="blank", translation_key="blank"),
        SwitchEntityDescription(key="freeze", translation_key="freeze"),
        SwitchEntityDescription(
            key="ins",
            translation_key="ins",
            entity_category=EntityCategory.CONFIG,
            entity_registry_enabled_default=False,
        ),
        SwitchEntityDescription(
            key="lpsaver",
            translation_key="lpsaver",
            entity_category=EntityCategory.CONFIG,
            entity_registry_enabled_default=False,
        ),
        SwitchEntityDescription(
            key="prjlogincode",
            translation_key="prjlogincode",
            entity_category=EntityCategory.CONFIG,
            entity_registry_enabled_default=False,
        ),
        SwitchEntityDescription(
            key="broadcasting",
            translation_key="broadcasting",
            entity_category=EntityCategory.CONFIG,
            entity_registry_enabled_default=False,
        ),
        SwitchEntityDescription(
            key="amxdd",
            translation_key="amxdd",
            entity_category=EntityCategory.CONFIG,
            entity_registry_enabled_default=False,
        ),
        SwitchEntityDescription(
            key="highaltitude",
            translation_key="highaltitude",
            entity_category=EntityCategory.CONFIG,
            entity_registry_enabled_default=False,
        ),
        SwitchEntityDescription(
            key="led",
            translation_key="led",
            entity_category=EntityCategory.CONFIG,
            entity_registry_enabled_default=False,
        ),
    ]

    entities = [
        BenQProjectorSwitch(coordinator, config_entry.entry_id, entity_description)
        for entity_description in entity_descriptions
        if coordinator.supports_command(entity_description.key)
    ]

    async_add_entities(entities)


class BenQProjectorSwitch(BenQEntity, SwitchEntity):
    """Base BenQ Projector Switch."""

    _attr_device_class = SwitchDeviceClass.SWITCH
    # _attr_should_poll = False

    _attr_is_on = None

    async def async_added_to_hass(self) -> None:
        """Called when switch is added to Home Assistant."""
        await super().async_added_to_hass()

        if self.coordinator.data and (
            new_state := self.coordinator.data.get(self.entity_description.key)
        ):
            self._attr_is_on = new_state == "on"
            self._attr_available = True
        else:
            _LOGGER.debug("%s is not available", self.entity_description.key)
            self._attr_available = False

        self.async_write_ha_state()

    @callback
    def _handle_coordinator_update(self) -> None:
        """Handle updated data from the coordinator."""
        if self.entity_description.key in self.coordinator.data:
            if self.coordinator.data.get(self.entity_description.key) == "on":
                self._attr_is_on = True
                self._attr_available = True
            elif self.coordinator.data.get(self.entity_description.key) == "off":
                self._attr_is_on = False
                self._attr_available = True
            else:
                self._attr_available = False
        elif self.coordinator.power_status in [
            BenQProjector.POWERSTATUS_POWERINGON,
            BenQProjector.POWERSTATUS_ON,
        ]:
            self._attr_available = True
        else:
            self._attr_available = False

        self.async_write_ha_state()

    @handle_benq_action_errors("set_failed")
    async def async_turn_on(self, **kwargs: Any) -> bool:
        """Turn the entity on."""
        _LOGGER.debug("Turning on %s", self.name)
        response = await self.coordinator.async_send_command(
            self.entity_description.key, "on"
        )
        if success := response == "on":
            self._attr_is_on = True
        return success

    @handle_benq_action_errors("set_failed")
    async def async_turn_off(self, **kwargs: Any) -> bool:
        """Turn the entity off."""
        _LOGGER.debug("Turning off %s", self.name)
        response = await self.coordinator.async_send_command(
            self.entity_description.key, "off"
        )
        if success := response == "off":
            self._attr_is_on = False
        return success
