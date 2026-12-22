"""Config flow for the BenQ Projector integration."""

import logging
from typing import Any

import probatio

from benqprojector import BAUD_RATES, BenQProjectorSerial
from benqprojector.benqclasses import BenQProjectorError
from benqprojector.benqconnection import BenQConnectionError
from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
    OptionsFlowWithReload,
)
from homeassistant.const import CONF_HOST, CONF_MAC, CONF_PORT, CONF_TYPE, UnitOfTime
from homeassistant.core import callback
from homeassistant.helpers.device_registry import format_mac
from homeassistant.helpers.selector import (
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SerialPortSelector,
)

from .const import (
    CONF_BAUD_RATE,
    CONF_DEFAULT_INTERVAL,
    CONF_INTERVAL,
    CONF_MODEL,
    CONF_SERIAL_PORT,
    DOMAIN,
    SPONSOR_PLACEHOLDERS,
)

_LOGGER = logging.getLogger(__name__)

USER_SCHEMA = probatio.Schema(
    {
        probatio.Required(CONF_SERIAL_PORT, default=""): SerialPortSelector(),
        probatio.Required(CONF_BAUD_RATE): probatio.In(BAUD_RATES),
    }
)


class BenQProjectorConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for BenQ Projector."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle the initial step."""
        errors: dict[str, str] = {}

        if user_input is not None:
            # Validate user input.
            serial_port = user_input[CONF_SERIAL_PORT]
            baud_rate = user_input[CONF_BAUD_RATE]

            # Projectors don't have a stable unique ID, except for the MAC address of those
            # that report it, so a projector is identified by its serial port
            self._async_abort_entries_match({CONF_SERIAL_PORT: serial_port})

            model = None
            mac = None

            # Test if we can connect to the device
            projector: BenQProjectorSerial | None = None
            try:
                projector = BenQProjectorSerial(serial_port, baud_rate)
                if not await projector.connect():
                    errors["base"] = "cannot_connect"
                else:
                    _LOGGER.info("Device %s available", serial_port)

                    # Get model from the device
                    model = projector.model

                    if (
                        model is None
                        and projector.power_status != projector.POWERSTATUS_ON
                    ):
                        errors["base"] = "cannot_detect_model_when_off"

                    # The library uses the MAC address as unique ID when it knows it
                    if projector.unique_id != serial_port:
                        mac = format_mac(projector.unique_id)
            except BenQProjectorError, BenQConnectionError:
                _LOGGER.exception("Unable to connect to %s", serial_port)
                errors["base"] = "cannot_connect"
            except Exception:
                _LOGGER.exception(
                    "Unexpected error while connecting to %s", serial_port
                )
                errors["base"] = "unknown"
            finally:
                if projector is not None:
                    await projector.disconnect()

            if not errors:
                data = {
                    CONF_MODEL: model,
                    CONF_SERIAL_PORT: serial_port,
                    CONF_BAUD_RATE: baud_rate,
                }
                if mac:
                    # The same projector on another serial port
                    await self.async_set_unique_id(mac)
                    self._abort_if_unique_id_configured()
                    data[CONF_MAC] = mac

                return self.async_create_entry(title=f"BenQ {model}", data=data)

        # Combine user input with schema.
        data_schema = self.add_suggested_values_to_schema(USER_SCHEMA, user_input or {})

        return self.async_show_form(
            step_id="user",
            data_schema=data_schema,
            description_placeholders={**SPONSOR_PLACEHOLDERS},
            errors=errors,
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Change the serial port or baud rate of a configured projector."""
        errors: dict[str, str] = {}
        reconfigure_entry = self._get_reconfigure_entry()

        if user_input is not None:
            serial_port = user_input[CONF_SERIAL_PORT]
            baud_rate = user_input[CONF_BAUD_RATE]

            if any(
                entry.entry_id != reconfigure_entry.entry_id
                and entry.data.get(CONF_SERIAL_PORT) == serial_port
                for entry in self._async_current_entries()
            ):
                return self.async_abort(reason="already_configured")

            projector: BenQProjectorSerial | None = None
            try:
                projector = BenQProjectorSerial(serial_port, baud_rate)
                if not await projector.connect():
                    errors["base"] = "cannot_connect"
                else:
                    mac = (
                        format_mac(projector.unique_id)
                        if projector.unique_id != serial_port
                        else None
                    )
                    entry_mac = reconfigure_entry.data.get(CONF_MAC)
                    entry_model = reconfigure_entry.data.get(CONF_MODEL)
                    # Some projectors report another model when off, the W2000 reports W1110
                    if (mac and entry_mac and mac != entry_mac) or (
                        projector.power_status == projector.POWERSTATUS_ON
                        and entry_model
                        and projector.model != entry_model
                    ):
                        errors["base"] = "not_same_device"
            except BenQProjectorError, BenQConnectionError:
                _LOGGER.exception("Unable to connect to %s", serial_port)
                errors["base"] = "cannot_connect"
            except Exception:
                _LOGGER.exception(
                    "Unexpected error while connecting to %s", serial_port
                )
                errors["base"] = "unknown"
            finally:
                if projector is not None:
                    await projector.disconnect()

            if not errors:
                # Older entries of network projectors have a host and port instead
                data = {
                    key: value
                    for key, value in reconfigure_entry.data.items()
                    if key not in (CONF_TYPE, CONF_HOST, CONF_PORT)
                }
                data[CONF_SERIAL_PORT] = serial_port
                data[CONF_BAUD_RATE] = baud_rate
                return self.async_update_reload_and_abort(reconfigure_entry, data=data)

        suggested_values = user_input or dict(reconfigure_entry.data)
        if CONF_SERIAL_PORT not in suggested_values and CONF_HOST in suggested_values:
            suggested_values[CONF_SERIAL_PORT] = (
                f"socket://{suggested_values[CONF_HOST]}:{suggested_values[CONF_PORT]}"
            )

        return self.async_show_form(
            step_id="reconfigure",
            data_schema=self.add_suggested_values_to_schema(
                USER_SCHEMA, suggested_values
            ),
            description_placeholders={
                "title": reconfigure_entry.title,
                **SPONSOR_PLACEHOLDERS,
            },
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(
        config_entry: ConfigEntry,
    ) -> OptionsFlow:
        """Create the options flow."""
        return BenQProjectorOptionsFlowHandler()


class BenQProjectorOptionsFlowHandler(OptionsFlowWithReload):
    """Handle BenQ Projector options."""

    _OPTIONS_SCHEMA = probatio.Schema(
        {
            probatio.Optional(
                CONF_INTERVAL, default=CONF_DEFAULT_INTERVAL
            ): NumberSelector(
                NumberSelectorConfig(
                    min=1,
                    mode=NumberSelectorMode.BOX,
                    unit_of_measurement=UnitOfTime.SECONDS,
                )
            ),
        }
    )

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Manage the options."""
        errors: dict[str, str] = {}

        if user_input is not None:
            self._OPTIONS_SCHEMA(user_input)
            return self.async_create_entry(title="", data=user_input)

        data_schema = self.add_suggested_values_to_schema(
            self._OPTIONS_SCHEMA, user_input or self.config_entry.options
        )

        return self.async_show_form(
            step_id="init", data_schema=data_schema, errors=errors
        )
