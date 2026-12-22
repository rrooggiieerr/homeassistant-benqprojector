"""BenQ Projector entity."""

from collections.abc import Callable, Coroutine
import functools
from typing import Any, cast

from benqprojector.benqclasses import BenQProjectorError
from benqprojector.benqconnection import BenQConnectionError
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity import EntityDescription
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import BenQProjectorCoordinator


def handle_benq_action_errors[**P](
    translation_key: str,
) -> Callable[
    [Callable[P, Coroutine[Any, Any, bool]]], Callable[P, Coroutine[Any, Any, None]]
]:
    """Handle the result and the errors of an action of a BenQ entity.

    The decorated action returns whether the projector carried it out. If it didn't, a
    HomeAssistantError with the given translation key is raised.
    """

    def decorator(
        func: Callable[P, Coroutine[Any, Any, bool]],
    ) -> Callable[P, Coroutine[Any, Any, None]]:
        @functools.wraps(func)
        async def wrapper(*args: P.args, **kwargs: P.kwargs) -> None:
            entity = cast(BenQEntity, args[0])
            placeholders = {"entity": entity.entity_id}
            try:
                success = await func(*args, **kwargs)
            except (BenQProjectorError, BenQConnectionError) as ex:
                raise HomeAssistantError(
                    translation_domain=DOMAIN,
                    translation_key="communication_error",
                    translation_placeholders={**placeholders, "error": str(ex)},
                ) from ex
            finally:
                # Also when the action failed, part of it can have been carried out
                entity.async_write_ha_state()

            if not success:
                raise HomeAssistantError(
                    translation_domain=DOMAIN,
                    translation_key=translation_key,
                    translation_placeholders=placeholders,
                )

        return wrapper

    return decorator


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
