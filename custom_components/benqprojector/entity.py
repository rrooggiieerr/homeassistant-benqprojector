"""BenQ Projector entity."""

from homeassistant.helpers.entity import EntityDescription
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .coordinator import BenQProjectorCoordinator


class BenQEntity(CoordinatorEntity[BenQProjectorCoordinator]):
    """Base BenQ Projector entity."""

    _attr_has_entity_name = True
    _attr_available = False

    def __init__(
        self,
        coordinator: BenQProjectorCoordinator,
        config_entry_id: str,
        entity_description: EntityDescription | None = None,
    ) -> None:
        """Initialize the entity.

        An entity with a description is the setting of its key, it lets the projector
        poll that setting. An entity without is the projector itself.
        """
        super().__init__(
            coordinator, entity_description.key if entity_description else None
        )

        self._attr_device_info = coordinator.device_info
        if entity_description is None:
            self._attr_unique_id = f"{config_entry_id}-projector"
        else:
            self.entity_description = entity_description
            self._attr_unique_id = f"{config_entry_id}-{entity_description.key}"

    @property
    def available(self) -> bool:
        """Return if entity is available."""
        return self._attr_available and self.coordinator.last_update_success
