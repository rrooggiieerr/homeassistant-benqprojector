"""Creates Number entities for the BenQ Projector Home Assistant integration."""

import logging

from benqprojector import BenQProjector
from homeassistant.components.number import NumberEntity, NumberEntityDescription
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import PERCENTAGE, EntityCategory
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import DOMAIN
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
        NumberEntityDescription(
            key="hdrbri",
            translation_key="hdrbri",
            native_min_value=-2,
            native_max_value=2,
            entity_category=EntityCategory.CONFIG,
            entity_registry_enabled_default=False,
        ),
    ]

    # These settings accept a value directly instead of individual + and - commands.
    value_descriptions = [
        NumberEntityDescription(
            key="tint",
            translation_key="tint",
            native_min_value=0,
            native_max_value=100,
            native_step=1,
            entity_category=EntityCategory.CONFIG,
            entity_registry_enabled_default=False,
        ),
        NumberEntityDescription(
            key="fleshtone",
            translation_key="fleshtone",
            native_min_value=-5,
            native_max_value=5,
            native_step=1,
            entity_category=EntityCategory.CONFIG,
            entity_registry_enabled_default=False,
        ),
        NumberEntityDescription(
            key="gamma",
            translation_key="gamma",
            native_min_value=1.8,
            native_max_value=2.6,
            native_step=0.1,
            entity_category=EntityCategory.CONFIG,
            entity_registry_enabled_default=False,
        ),
        NumberEntityDescription(
            key="lampcustom",
            translation_key="lampcustom",
            native_min_value=70,
            native_max_value=100,
            native_step=1,
            native_unit_of_measurement=PERCENTAGE,
            entity_category=EntityCategory.CONFIG,
            entity_registry_enabled_default=False,
        ),
        NumberEntityDescription(
            key="hue",
            translation_key="hue",
            native_min_value=0,
            native_max_value=400,
            native_step=1,
            entity_category=EntityCategory.CONFIG,
            entity_registry_enabled_default=False,
        ),
        NumberEntityDescription(
            key="saturation",
            translation_key="saturation",
            native_min_value=0,
            native_max_value=400,
            native_step=1,
            entity_category=EntityCategory.CONFIG,
            entity_registry_enabled_default=False,
        ),
        NumberEntityDescription(
            key="gain",
            translation_key="gain",
            native_min_value=0,
            native_max_value=400,
            native_step=1,
            entity_category=EntityCategory.CONFIG,
            entity_registry_enabled_default=False,
        ),
    ]

    entities = [
        BenQProjectorNumber(coordinator, config_entry.entry_id, entity_description)
        for entity_description in entity_descriptions
        if coordinator.supports_command(entity_description.key)
    ]

    entities.extend(
        BenQProjectorValueNumber(coordinator, config_entry.entry_id, description)
        for description in value_descriptions
        if coordinator.supports_command(description.key)
    )
    async_add_entities(entities)


class BenQProjectorNumber(BenQEntity, NumberEntity):
    """Base BenQ Projector Number."""

    entity_description: NumberEntityDescription
    _attr_native_value = None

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
            except ValueError:
                _LOGGER.exception(
                    "ValueError for %s = %s",
                    self.entity_description.key,
                    self.coordinator.data.get(self.entity_description.key),
                )
            except TypeError:
                _LOGGER.exception("TypeError for %s", self.entity_description.key)
        else:
            _LOGGER.debug("%s is not available", self.entity_description.key)

    @callback
    def _handle_coordinator_update(self) -> None:
        """Handle updated data from the coordinator."""
        if self.entity_description.key in self.coordinator.data:
            try:
                self._attr_native_value = float(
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
            except TypeError:
                _LOGGER.exception("TypeError for %s", self.entity_description.key)
                self._attr_available = False
        else:
            self._attr_available = (
                self.coordinator.power_status == BenQProjector.POWERSTATUS_ON
            )

        self.async_write_ha_state()

    @property
    def native_step(self) -> float:
        """Use whole steps unless the projector supports fractional values."""
        return self.entity_description.native_step or 1

    @handle_benq_action_errors("set_failed")
    async def async_set_native_value(self, value: float) -> bool:
        """Set the projector value for this number entity."""
        if self.coordinator.power_status != BenQProjector.POWERSTATUS_ON:
            # Settings can only be changed while the projector is on
            self._attr_available = False
            return True

        if self._attr_native_value is None:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="value_unknown",
                translation_placeholders={"entity": self.entity_id},
            )

        while self._attr_native_value < value:
            if (
                await self.coordinator.async_send_command(
                    self.entity_description.key, "+"
                )
                != "+"
            ):
                break
            self._attr_native_value += self.native_step

        while self._attr_native_value > value:
            if (
                await self.coordinator.async_send_command(
                    self.entity_description.key, "-"
                )
                != "-"
            ):
                break
            self._attr_native_value -= self.native_step

        # The projector refused a step when the value isn't reached
        return self._attr_native_value == value


class BenQProjectorValueNumber(BenQProjectorNumber):
    """Projector setting that accepts a numeric value directly."""

    @handle_benq_action_errors("set_failed")
    async def async_set_native_value(self, value: float) -> bool:
        """Send a single command and keep the previous state if it is refused."""
        if self.coordinator.power_status != BenQProjector.POWERSTATUS_ON:
            self._attr_available = False
            return True

        key = self.entity_description.key
        if key == "gamma":
            # The numeric gamma choices skip 1.9.
            if value == 1.9 or round(value, 1) != value:
                return False
            action = f"{value:.1f}"
        else:
            if value != int(value):
                return False
            action = str(int(value))

        response = await self.coordinator.async_send_command(key, action)
        if response is None:
            return False
        try:
            if float(response) != value:
                return False
        except ValueError:
            return False
        self._attr_native_value = value
        return True
