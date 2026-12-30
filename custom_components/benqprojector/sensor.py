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

    lamp_time_descriptions = []
    if coordinator.supports_command("ltim2"):
        lamp_time_descriptions.append(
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
        lamp_time_descriptions.append(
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
        lamp_time_descriptions.append(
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

    measurement_descriptions = [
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

    entities: list[BenQProjectorSensor] = [
        BenQProjectorLampTimeSensor(
            coordinator, config_entry.entry_id, entity_description
        )
        for entity_description in lamp_time_descriptions
        if coordinator.supports_command(entity_description.key)
    ]
    entities.extend(
        BenQProjectorMeasurementSensor(coordinator, config_entry.entry_id, description)
        for description in measurement_descriptions
        if coordinator.supports_command(description.key)
    )

    async_add_entities(entities)


class BenQProjectorSensor(BenQEntity, SensorEntity):
    """Base BenQ Projector Sensor."""

    _attr_native_value = None

    async def async_added_to_hass(self) -> None:
        """Called when sensor is added to Home Assistant."""
        await super().async_added_to_hass()

        self._set_initial_value()
        self.async_write_ha_state()

    def _set_initial_value(self) -> None:
        """Read the initial value from the latest coordinator update."""
        if self.coordinator.data and (
            native_value := self.coordinator.data.get(self.entity_description.key)
        ):
            self._attr_native_value = native_value
            self._attr_available = True
        else:
            _LOGGER.debug("%s is not available", self.entity_description.key)
            self._attr_available = False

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


class BenQProjectorMeasurementSensor(BenQProjectorSensor):
    """Fan speed or temperature, available while the projector is running."""

    def _set_initial_value(self) -> None:
        """Pick up measurements received during setup, including zero RPM."""
        if self.coordinator.power_status == BenQProjector.POWERSTATUS_ON:
            key = self.entity_description.key
            if key in self.coordinator.projector.values:
                self._update_value(self.coordinator.projector.values[key])

    def _update_value(self, value: str | float) -> None:
        """Keep the last valid measurement until the projector turns off."""
        try:
            reading = float(value)
        except TypeError, ValueError:
            return
        if isfinite(reading):
            self._attr_native_value = reading
            self._attr_available = True

    @callback
    def _handle_coordinator_update(self) -> None:
        """Discard measurements when the projector leaves normal operation."""
        if self.coordinator.power_status != BenQProjector.POWERSTATUS_ON:
            if self._attr_available:
                self._attr_available = False
                self._attr_native_value = None
                self.async_write_ha_state()
            return
        key = self.entity_description.key
        if key in self.coordinator.data:
            self._update_value(self.coordinator.data[key])
            self.async_write_ha_state()
