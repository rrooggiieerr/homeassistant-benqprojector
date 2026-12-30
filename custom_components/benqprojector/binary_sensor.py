"""Menu status for BenQ projectors."""

from benqprojector import BenQProjector
from homeassistant.components.binary_sensor import (
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import BenQProjectorCoordinator
from .entity import BenQEntity

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the menus reported by the projector."""
    coordinator: BenQProjectorCoordinator = config_entry.runtime_data
    entity_descriptions = [
        BinarySensorEntityDescription(
            key="menu",
            translation_key="menu",
            entity_category=EntityCategory.DIAGNOSTIC,
            entity_registry_enabled_default=False,
        ),
        BinarySensorEntityDescription(
            key="sourmenu",
            translation_key="sourmenu",
            entity_category=EntityCategory.DIAGNOSTIC,
            entity_registry_enabled_default=False,
        ),
    ]
    async_add_entities(
        BenQProjectorBinarySensor(coordinator, config_entry.entry_id, description)
        for description in entity_descriptions
        if coordinator.supports_command(description.key)
    )


class BenQProjectorBinarySensor(BenQEntity, BinarySensorEntity):
    """Whether a projector menu is open."""

    async def async_added_to_hass(self) -> None:
        """Pick up the current menu status at setup."""
        await super().async_added_to_hass()
        if self.coordinator.power_status == BenQProjector.POWERSTATUS_ON:
            self._set_state(
                self.coordinator.projector.values.get(self.entity_description.key)
            )

    def _set_state(self, value: str | None) -> None:
        """Only report an explicit on or off state."""
        self._attr_available = value in ("on", "off")
        self._attr_is_on = value == "on" if self._attr_available else None

    @callback
    def _handle_coordinator_update(self) -> None:
        """Clear menu status when the projector is no longer on."""
        key = self.entity_description.key
        if self.coordinator.power_status != BenQProjector.POWERSTATUS_ON:
            self._set_state(None)
        elif key in self.coordinator.data:
            self._set_state(self.coordinator.data[key])
        else:
            return
        self.async_write_ha_state()
