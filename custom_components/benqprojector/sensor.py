"""Creates Sensor entities for the BenQ Projector Home Assistant integration."""

import logging
from math import isfinite

from benqprojector import BenQProjector
from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import (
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


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the BenQ Projector sensors."""
    coordinator: BenQProjectorCoordinator = config_entry.runtime_data

    entity_descriptions = [
        SensorEntityDescription(
            key="fan1",
            translation_key="fan1",
            entity_category=EntityCategory.DIAGNOSTIC,
            native_unit_of_measurement=REVOLUTIONS_PER_MINUTE,
            state_class=SensorStateClass.MEASUREMENT,
            suggested_display_precision=0,
        ),
        SensorEntityDescription(
            key="fan2",
            translation_key="fan2",
            entity_category=EntityCategory.DIAGNOSTIC,
            native_unit_of_measurement=REVOLUTIONS_PER_MINUTE,
            state_class=SensorStateClass.MEASUREMENT,
            suggested_display_precision=0,
        ),
        SensorEntityDescription(
            key="fan3",
            translation_key="fan3",
            entity_category=EntityCategory.DIAGNOSTIC,
            native_unit_of_measurement=REVOLUTIONS_PER_MINUTE,
            state_class=SensorStateClass.MEASUREMENT,
            suggested_display_precision=0,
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
    ]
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

    entities = []
    for description in entity_descriptions:
        if coordinator.supports_command(description.key):
            sensor_class = (
                BenQProjectorLampTimeSensor
                if description.key in ("ltim", "ltim2")
                else BenQProjectorMeasurementSensor
            )
            entities.append(
                sensor_class(coordinator, config_entry.entry_id, description)
            )

    async_add_entities(entities)


class BenQProjectorSensor(BenQEntity, SensorEntity):
    """Base BenQ Projector sensor."""

    async def async_added_to_hass(self) -> None:
        """Pick up a reading that arrived during platform setup."""
        await super().async_added_to_hass()
        key = self.entity_description.key
        if key in self.coordinator.projector.values:
            self._update_value(self.coordinator.projector.values[key])

    def _update_value(self, value: str | float) -> None:
        """Set the value reported by the projector."""
        self._attr_native_value = value
        self._attr_available = True

    @callback
    def _handle_coordinator_update(self) -> None:
        """Update only when this reading changes."""
        key = self.entity_description.key
        if key in self.coordinator.data:
            self._update_value(self.coordinator.data[key])
            self.async_write_ha_state()


class BenQProjectorMeasurementSensor(BenQProjectorSensor):
    """Fan speed or temperature, available while the projector is running."""

    def _update_value(self, value: str | float) -> None:
        """Keep the last valid measurement until the projector turns off."""
        if self.coordinator.power_status != BenQProjector.POWERSTATUS_ON:
            return
        try:
            reading = float(value)
        except TypeError, ValueError:
            return
        if isfinite(reading):
            super()._update_value(reading)

    @callback
    def _handle_coordinator_update(self) -> None:
        """Discard measurements when the projector leaves normal operation."""
        if self.coordinator.power_status != BenQProjector.POWERSTATUS_ON:
            if self._attr_available:
                self._attr_available = False
                self._attr_native_value = None
                self.async_write_ha_state()
            return
        super()._handle_coordinator_update()


class BenQProjectorLampTimeSensor(BenQProjectorSensor):
    """BenQ Projector lamp time sensor."""

    def _update_value(self, value: str | float) -> None:
        """Keep the lamp time available in standby."""
        try:
            super()._update_value(int(value))
        except TypeError, ValueError:
            _LOGGER.exception(
                "Invalid lamp time for %s: %s", self.entity_description.key, value
            )
            self._attr_available = False
