"""Read-only telemetry for the BenQ W4000i and HT4550i."""

from __future__ import annotations

import logging
from datetime import timedelta
from typing import TYPE_CHECKING

from benqprojector import BenQProjector
from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import PERCENTAGE, REVOLUTIONS_PER_MINUTE, UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import EntityCategory
from homeassistant.helpers.update_coordinator import (
    CoordinatorEntity,
    DataUpdateCoordinator,
)

if TYPE_CHECKING:
    from . import BenQProjectorCoordinator

_LOGGER = logging.getLogger(__name__)

THERMAL_SENSORS = (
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
)

STATUS_SENSORS = (
    *(
        SensorEntityDescription(
            key=key,
            translation_key=key,
            entity_category=EntityCategory.DIAGNOSTIC,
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
        for key in ("led", "menu", "sourmenu")
    ),
    SensorEntityDescription(
        key="lampcustom",
        translation_key="lampcustom",
        native_unit_of_measurement=PERCENTAGE,
        entity_registry_enabled_default=False,
    ),
    *(
        SensorEntityDescription(
            key=key,
            translation_key=key,
            entity_registry_enabled_default=False,
        )
        for key in (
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

INTEGER_COMMANDS = frozenset(
    (
        "fan1",
        "fan2",
        "fan3",
        "tmp1",
        "lampcustom",
        "tint",
        "fleshtone",
        "hue",
        "saturation",
        "gain",
    )
)


def parse_reading(command: str, response: str | None) -> str | int | float | None:
    """Convert a successful RS-232 reply into a sensor value."""
    if not response or not (value := response.strip()):
        return None
    if command in ("led", "menu", "sourmenu"):
        # This model replies with *LED==ON# or *LED==OFF#.
        value = value.removeprefix("=")
        return value if value in ("on", "off") else None
    if command in INTEGER_COMMANDS:
        try:
            number = int(value)
        except ValueError:
            return None
        # The temperature reply is in tenths of a degree Celsius.
        return number / 10 if command == "tmp1" else number
    return value


class BenQTelemetryCoordinator(DataUpdateCoordinator[dict[str, str | int | float]]):
    """Poll enabled sensors over the projector's existing connection."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry: ConfigEntry,
        projector_coordinator: BenQProjectorCoordinator,
        interval: timedelta,
    ) -> None:
        """Initialize the telemetry coordinator."""
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name="BenQ projector telemetry",
            update_interval=interval,
            always_update=False,
        )
        self.projector_coordinator = projector_coordinator

    async def _async_update_data(self) -> dict[str, str | int | float]:
        """Read telemetry while the projector is running."""
        data: dict[str, str | int | float] = {}
        for command in sorted(self.async_contexts()):
            if self.projector_coordinator.power_status != BenQProjector.POWERSTATUS_ON:
                return {}
            # The pinned benqprojector release lacks the service telemetry
            # commands in its model allowlist. The model was checked at setup.
            response = await self.projector_coordinator.projector.send_command(
                command, "?", check_supported=False
            )
            if (value := parse_reading(command, response)) is not None:
                data[command] = value
        return data


class BenQTelemetrySensor(CoordinatorEntity[BenQTelemetryCoordinator], SensorEntity):
    """Expose one projector telemetry reading."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: BenQTelemetryCoordinator,
        description: SensorEntityDescription,
        entry_id: str,
    ) -> None:
        """Initialize the telemetry sensor."""
        super().__init__(coordinator, context=description.key)
        self.entity_description = description
        self._attr_device_info = coordinator.projector_coordinator.device_info
        self._attr_unique_id = f"{entry_id}-{description.key}"

    @property
    def native_value(self) -> str | int | float | None:
        """Return the latest reading."""
        return (self.coordinator.data or {}).get(self.entity_description.key)

    @property
    def available(self) -> bool:
        """Return whether the latest refresh provided a reading."""
        return super().available and self.native_value is not None
