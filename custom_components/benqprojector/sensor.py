"""Creates Sensor entities for the BenQ Projector Home Assistant integration."""

import logging

from benqprojector import BenQProjector
from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import (
    PERCENTAGE,
    REVOLUTIONS_PER_MINUTE,
    EntityCategory,
    UnitOfTemperature,
    UnitOfTime,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import BenQProjectorCoordinator
from .entity import BenQEntity

_LOGGER = logging.getLogger(__name__)

# The coordinator updates the sensors, they don't send commands
PARALLEL_UPDATES = 0

TELEMETRY_SENSORS = (
    *(
        SensorEntityDescription(
            key=key,
            translation_key=key,
            entity_category=EntityCategory.DIAGNOSTIC,
            native_unit_of_measurement=REVOLUTIONS_PER_MINUTE,
            state_class=SensorStateClass.MEASUREMENT,
            suggested_display_precision=0,
        )
        for key in ("fan1", "fan2", "fan3")
    ),
    SensorEntityDescription(
        key="tmp1",
        translation_key="tmp1",
        entity_category=EntityCategory.DIAGNOSTIC,
        device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
    ),
    *(
        SensorEntityDescription(
            key=key, translation_key=key, entity_category=EntityCategory.DIAGNOSTIC
        )
        for key in (
            "sysfwversion",
            "mcufwversion",
            "lanfwversion",
            "scalerfwversion",
            "formatfwversion",
        )
    ),
    *(
        SensorEntityDescription(
            key=key,
            translation_key=key,
            entity_category=EntityCategory.DIAGNOSTIC,
            device_class=SensorDeviceClass.ENUM,
            options=["off", "on"],
            entity_registry_enabled_default=False,
        )
        for key in ("menu", "sourmenu")
    ),
    *(
        SensorEntityDescription(
            key=key,
            translation_key=key,
            native_unit_of_measurement=PERCENTAGE if key == "lampcustom" else None,
            entity_registry_enabled_default=False,
        )
        for key in (
            "lampcustom",
            "tint",
            "fleshtone",
            "gamma",
            "primcr",
            "hue",
            "saturation",
            "gain",
        )
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the BenQ Projector sensors."""
    coordinator: BenQProjectorCoordinator = config_entry.runtime_data

    entity_descriptions = []
    if coordinator.supports_command("ltim2"):
        entity_descriptions.append(
            SensorEntityDescription(
                key="ltim",
                translation_key="ltim1",
                entity_category=EntityCategory.DIAGNOSTIC,
                device_class=SensorDeviceClass.DURATION,
                native_unit_of_measurement=UnitOfTime.HOURS,
                state_class=SensorStateClass.TOTAL_INCREASING,
                suggested_display_precision=0,
            )
        )
        entity_descriptions.append(
            SensorEntityDescription(
                key="ltim2",
                translation_key="ltim2",
                entity_category=EntityCategory.DIAGNOSTIC,
                device_class=SensorDeviceClass.DURATION,
                native_unit_of_measurement=UnitOfTime.HOURS,
                state_class=SensorStateClass.TOTAL_INCREASING,
                suggested_display_precision=0,
            )
        )
    elif coordinator.supports_command("ltim"):
        entity_descriptions.append(
            SensorEntityDescription(
                key="ltim",
                translation_key="ltim",
                entity_category=EntityCategory.DIAGNOSTIC,
                device_class=SensorDeviceClass.DURATION,
                native_unit_of_measurement=UnitOfTime.HOURS,
                state_class=SensorStateClass.TOTAL_INCREASING,
                suggested_display_precision=0,
            )
        )

    entities: list[SensorEntity] = [
        BenQProjectorLampTimeSensor(
            coordinator, config_entry.entry_id, entity_description
        )
        for entity_description in entity_descriptions
        if coordinator.supports_command(entity_description.key)
    ]

    entities.extend(
        BenQTelemetrySensor(coordinator, config_entry.entry_id, description)
        for description in TELEMETRY_SENSORS
        if coordinator.supports_command(description.key)
    )
    async_add_entities(entities)


class BenQTelemetrySensor(BenQEntity, SensorEntity):
    """A read-only value reported by the projector library."""

    async def async_added_to_hass(self) -> None:
        """Pick up a reading that arrived during platform setup."""
        await super().async_added_to_hass()
        if self.coordinator.power_status == BenQProjector.POWERSTATUS_ON:
            self._set_reading(
                self.coordinator.projector.values.get(self.entity_description.key)
            )

    def _set_reading(self, value: str | float | None) -> None:
        """Validate numeric readings before publishing them to Home Assistant."""
        if value is not None and self.entity_description.native_unit_of_measurement in (
            REVOLUTIONS_PER_MINUTE,
            PERCENTAGE,
        ):
            try:
                value = int(value)
            except ValueError:
                return
        self._attr_native_value = value
        self._attr_available = value is not None

    @callback
    def _handle_coordinator_update(self) -> None:
        """Discard stale readings when the projector leaves normal operation."""
        key = self.entity_description.key
        if self.coordinator.power_status != BenQProjector.POWERSTATUS_ON:
            self._set_reading(None)
        elif key in self.coordinator.data:
            self._set_reading(self.coordinator.data[key])
        else:
            return
        self.async_write_ha_state()


class BenQProjectorSensor(BenQEntity, SensorEntity):
    """Base BenQ Projector Sensor."""

    _attr_native_value = None

    async def async_added_to_hass(self) -> None:
        """Called when sensor is added to Home Assistant."""
        await super().async_added_to_hass()

        if self.coordinator.data and (
            native_value := self.coordinator.data.get(self.entity_description.key)
        ):
            self._attr_native_value = native_value
            self._attr_available = True
        else:
            _LOGGER.debug("%s is not available", self.entity_description.key)
            self._attr_available = False

        self.async_write_ha_state()

    @callback
    def _handle_coordinator_update(self) -> None:
        """Handle updated data from the coordinator."""
        if self.entity_description.key in self.coordinator.data:
            self._attr_native_value = self.coordinator.data.get(
                self.entity_description.key
            )
            self._attr_available = True
        elif self.coordinator.power_status in [
            BenQProjector.POWERSTATUS_POWERINGON,
            BenQProjector.POWERSTATUS_ON,
        ]:
            self._attr_available = True
        else:
            self._attr_available = False

        self.async_write_ha_state()


class BenQProjectorLampTimeSensor(BenQProjectorSensor):
    """BenQ Projector Lamp Time Sensor."""

    @callback
    def _handle_coordinator_update(self) -> None:
        """Handle updated data from the coordinator."""
        if self.entity_description.key in self.coordinator.data:
            try:
                self._attr_native_value = int(
                    self.coordinator.data[self.entity_description.key]
                )
                self._attr_available = True
            except ValueError:
                _LOGGER.exception(
                    "ValueError for %s = %s",
                    self.entity_description.key,
                    self.coordinator.data.get(self.entity_description.key),
                )
                self._attr_available = False

            self.async_write_ha_state()
