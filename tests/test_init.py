"""Tests for the BenQ Projector config entry setup and migration."""

from unittest.mock import MagicMock, patch

from benqprojector import BenQProjector
from benqprojector.benqclasses import BenQPromptTimeoutError
from benqprojector.benqconnection import BenQConnectionError
import pytest
from pytest_homeassistant.common import MockConfigEntry

from custom_components.benqprojector.const import (
    CONF_BAUD_RATE,
    CONF_INTERVAL,
    CONF_MODEL,
    CONF_SERIAL_PORT,
    CONF_TYPE_TELNET,
    DOMAIN,
)
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import CONF_HOST, CONF_MAC, CONF_PORT, CONF_TYPE, Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr, entity_registry as er

from . import (
    BAUD_RATE,
    HOST,
    MAC_ADDRESS,
    MODEL,
    SERIAL_PORT,
    push_update,
    setup_integration,
)


@pytest.mark.usefixtures("mock_no_platforms")
async def test_setup_and_unload(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    mock_projector_class: MagicMock,
    mock_projector: MagicMock,
) -> None:
    """Test setting up and unloading a config entry."""
    await setup_integration(hass, mock_config_entry)

    assert mock_config_entry.state is ConfigEntryState.LOADED
    mock_projector_class.assert_called_once_with(SERIAL_PORT, BAUD_RATE, MODEL)
    mock_projector.connect.assert_awaited_once_with(interval=5)
    assert mock_config_entry.unique_id is None

    assert await hass.config_entries.async_unload(mock_config_entry.entry_id)
    await hass.async_block_till_done()

    assert mock_config_entry.state is ConfigEntryState.NOT_LOADED
    mock_projector.disconnect.assert_awaited_once()


@pytest.mark.usefixtures("mock_projector_class", "mock_no_platforms")
@pytest.mark.parametrize(
    ("connected", "side_effect"),
    [
        (False, None),
        (True, BenQPromptTimeoutError()),
        (True, BenQConnectionError("Connection refused")),
    ],
)
async def test_setup_not_ready(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    mock_projector: MagicMock,
    connected: bool,
    side_effect: Exception | None,
) -> None:
    """Test the setup is retried and the connection closed when the projector can't be reached.

    A serial to network bridge can accept only one client, so the retry fails while the
    connection is still open.
    """
    mock_projector.connect.return_value = connected
    mock_projector.connect.side_effect = side_effect
    mock_config_entry.add_to_hass(hass)

    await hass.config_entries.async_setup(mock_config_entry.entry_id)
    await hass.async_block_till_done()

    assert mock_config_entry.state is ConfigEntryState.SETUP_RETRY
    mock_projector.disconnect.assert_awaited_once()


@pytest.mark.usefixtures("mock_projector_class")
async def test_setup_platforms_fail(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry, mock_projector: MagicMock
) -> None:
    """Test the connection is closed when the platforms fail to set up."""
    mock_config_entry.add_to_hass(hass)

    with patch.object(
        hass.config_entries,
        "async_forward_entry_setups",
        side_effect=RuntimeError("Boom"),
    ):
        await hass.config_entries.async_setup(mock_config_entry.entry_id)
        await hass.async_block_till_done()

    assert mock_config_entry.state is ConfigEntryState.SETUP_ERROR
    mock_projector.disconnect.assert_awaited_once()


@pytest.mark.usefixtures("mock_no_platforms")
async def test_setup_network_entry(
    hass: HomeAssistant, mock_projector_class: MagicMock, mock_projector: MagicMock
) -> None:
    """Test an older entry with a host and port connects to a socket url."""
    url = f"socket://{HOST}:8000"
    mock_projector.unique_id = url
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={
            CONF_TYPE: CONF_TYPE_TELNET,
            CONF_HOST: HOST,
            CONF_PORT: 8000,
            CONF_MODEL: MODEL,
        },
    )

    await setup_integration(hass, entry)

    assert entry.state is ConfigEntryState.LOADED
    mock_projector_class.assert_called_once_with(url, 2400, MODEL)
    assert entry.unique_id is None


@pytest.mark.usefixtures("mock_projector_class")
async def test_options_reload(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry, mock_projector: MagicMock
) -> None:
    """Test changing the options reloads the entry with the new polling interval."""
    await setup_integration(hass, mock_config_entry)

    result = await hass.config_entries.options.async_init(mock_config_entry.entry_id)
    await hass.config_entries.options.async_configure(
        result["flow_id"], {CONF_INTERVAL: 10}
    )
    await hass.async_block_till_done()

    assert mock_config_entry.state is ConfigEntryState.LOADED
    mock_projector.connect.assert_awaited_with(interval=10)


@pytest.mark.usefixtures("mock_projector_class", "mock_no_platforms")
async def test_setup_interval_zero(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry, mock_projector: MagicMock
) -> None:
    """Test an interval of 0, which older versions accepted, falls back to the default."""
    entry = MockConfigEntry(
        domain=DOMAIN, data=mock_config_entry.data, options={CONF_INTERVAL: 0}
    )
    await setup_integration(hass, entry)

    assert entry.state is ConfigEntryState.LOADED
    mock_projector.connect.assert_awaited_once_with(interval=5)


# The unique ID of the config entry


@pytest.mark.usefixtures("mock_projector_class", "mock_no_platforms")
async def test_unique_id_mac_address(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry, mock_projector: MagicMock
) -> None:
    """Test the MAC address the projector reports becomes the unique ID."""
    mock_projector.unique_id = MAC_ADDRESS

    await setup_integration(hass, mock_config_entry)

    assert mock_config_entry.unique_id == MAC_ADDRESS
    assert mock_config_entry.data[CONF_MAC] == MAC_ADDRESS


@pytest.mark.usefixtures("mock_projector_class", "mock_no_platforms")
async def test_unique_id_serial_port_removed(hass: HomeAssistant) -> None:
    """Test the serial port, the unique ID of older entries, is removed."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id=SERIAL_PORT,
        data={
            CONF_MODEL: MODEL,
            CONF_SERIAL_PORT: SERIAL_PORT,
            CONF_BAUD_RATE: BAUD_RATE,
        },
    )

    await setup_integration(hass, entry)

    assert entry.unique_id is None
    assert CONF_MAC not in entry.data


@pytest.mark.usefixtures("mock_projector_class", "mock_no_platforms")
async def test_unique_id_known_mac_address_kept(hass: HomeAssistant) -> None:
    """Test a MAC address known before is kept, when the projector doesn't report it."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id=MAC_ADDRESS,
        data={
            CONF_MODEL: MODEL,
            CONF_SERIAL_PORT: SERIAL_PORT,
            CONF_BAUD_RATE: BAUD_RATE,
            CONF_MAC: MAC_ADDRESS,
        },
    )

    await setup_integration(hass, entry)

    assert entry.unique_id == MAC_ADDRESS
    assert entry.data[CONF_MAC] == MAC_ADDRESS


@pytest.mark.usefixtures("mock_projector_class", "mock_no_platforms")
async def test_unique_id_older_mac_address(hass: HomeAssistant) -> None:
    """Test the MAC address an older entry has as unique ID is kept and stored."""
    mac = "0:17:ca:e4:8d:30"
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id=mac,
        data={
            CONF_MODEL: MODEL,
            CONF_SERIAL_PORT: SERIAL_PORT,
            CONF_BAUD_RATE: BAUD_RATE,
        },
    )

    await setup_integration(hass, entry)

    assert entry.unique_id == mac
    assert entry.data[CONF_MAC] == mac


# Device and entity migration


@pytest.mark.usefixtures("mock_projector_class", "mock_no_platforms")
async def test_migrate_device(
    hass: HomeAssistant,
    device_registry: dr.DeviceRegistry,
    mock_config_entry: MockConfigEntry,
) -> None:
    """Test a device identified by the serial port gets the config entry ID."""
    mock_config_entry.add_to_hass(hass)
    device = device_registry.async_get_or_create(
        config_entry_id=mock_config_entry.entry_id,
        identifiers={(DOMAIN, SERIAL_PORT), ("other", "identifier")},
    )

    await setup_integration(hass, mock_config_entry)

    device = device_registry.async_get(device.id)
    assert device is not None
    assert device.identifiers == {
        (DOMAIN, mock_config_entry.entry_id),
        ("other", "identifier"),
    }


@pytest.mark.usefixtures("mock_projector_class", "mock_no_platforms")
async def test_migrate_device_mac_address(
    hass: HomeAssistant,
    device_registry: dr.DeviceRegistry,
    mock_config_entry: MockConfigEntry,
    mock_projector: MagicMock,
) -> None:
    """Test a device gets the MAC address as identifier, once it is known."""
    mock_config_entry.add_to_hass(hass)
    device = device_registry.async_get_or_create(
        config_entry_id=mock_config_entry.entry_id,
        identifiers={(DOMAIN, mock_config_entry.entry_id)},
    )
    mock_projector.unique_id = MAC_ADDRESS

    await setup_integration(hass, mock_config_entry)

    device = device_registry.async_get(device.id)
    assert device is not None
    assert device.identifiers == {(DOMAIN, MAC_ADDRESS)}


@pytest.mark.usefixtures("mock_projector_class", "mock_no_platforms")
@pytest.mark.parametrize(
    ("domain", "old_unique_id", "new_key"),
    [
        # The serial port can contain a -
        (Platform.NUMBER, "/dev/tty.usbserial-10-con", "con"),
        (Platform.SWITCH, f"{MAC_ADDRESS}-blank", "blank"),
        (Platform.SENSOR, f"{HOST}:8000-ltim", "ltim"),
        (Platform.MEDIA_PLAYER, f"{SERIAL_PORT}-mediaplayer", "projector"),
    ],
)
async def test_migrate_entity(
    hass: HomeAssistant,
    entity_registry: er.EntityRegistry,
    mock_config_entry: MockConfigEntry,
    domain: Platform,
    old_unique_id: str,
    new_key: str,
) -> None:
    """Test an entity unique ID which starts with the projector's unique ID is migrated."""
    mock_config_entry.add_to_hass(hass)
    entity = entity_registry.async_get_or_create(
        domain, DOMAIN, old_unique_id, config_entry=mock_config_entry
    )

    await setup_integration(hass, mock_config_entry)

    entity = entity_registry.async_get(entity.entity_id)
    assert entity is not None
    assert entity.unique_id == f"{mock_config_entry.entry_id}-{new_key}"


@pytest.mark.usefixtures("mock_projector_class", "mock_no_platforms")
async def test_migrate_entity_not_needed(
    hass: HomeAssistant,
    entity_registry: er.EntityRegistry,
    mock_config_entry: MockConfigEntry,
) -> None:
    """Test migrated unique IDs, and IDs the integration never made, are kept."""
    mock_config_entry.add_to_hass(hass)
    migrated = entity_registry.async_get_or_create(
        Platform.NUMBER,
        DOMAIN,
        f"{mock_config_entry.entry_id}-con",
        config_entry=mock_config_entry,
    )
    other = entity_registry.async_get_or_create(
        Platform.NUMBER, DOMAIN, "nodash", config_entry=mock_config_entry
    )

    await setup_integration(hass, mock_config_entry)

    assert entity_registry.async_get(migrated.entity_id).unique_id == (
        f"{mock_config_entry.entry_id}-con"
    )
    assert entity_registry.async_get(other.entity_id).unique_id == "nodash"


@pytest.mark.usefixtures("mock_projector_class", "mock_no_platforms")
async def test_migrate_entity_unique_id_in_use(
    hass: HomeAssistant,
    entity_registry: er.EntityRegistry,
    mock_config_entry: MockConfigEntry,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Test an entity isn't migrated when its new unique ID is already in use."""
    mock_config_entry.add_to_hass(hass)
    entity_registry.async_get_or_create(
        Platform.NUMBER,
        DOMAIN,
        f"{mock_config_entry.entry_id}-con",
        config_entry=mock_config_entry,
    )
    old = entity_registry.async_get_or_create(
        Platform.NUMBER, DOMAIN, f"{SERIAL_PORT}-con", config_entry=mock_config_entry
    )

    await setup_integration(hass, mock_config_entry)

    assert entity_registry.async_get(old.entity_id).unique_id == f"{SERIAL_PORT}-con"
    assert "it is already in use" in caplog.text


# Coordinator


@pytest.mark.usefixtures("mock_projector_class")
async def test_device_firmware(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    mock_projector: MagicMock,
    device_registry: dr.DeviceRegistry,
) -> None:
    """The device registry receives system firmware even after entity setup."""
    mock_projector.supports_command.side_effect = lambda key: (
        key in {"sysfwversion", "mcufwversion"}
    )
    await setup_integration(hass, mock_config_entry)
    mock_projector.add_listener.assert_any_call(command="sysfwversion")
    mock_projector.add_listener.assert_any_call(command="mcufwversion")
    await push_update(hass, mock_projector, "sysfwversion", "v0.0.52")
    await push_update(hass, mock_projector, "mcufwversion", "v2")
    assert mock_config_entry.runtime_data.device_info.sw_version == "v0.0.52"
    device = device_registry.async_get_device_by_identifier(
        (DOMAIN, mock_config_entry.entry_id), mock_config_entry.entry_id
    )
    assert device.sw_version == "v0.0.52"


@pytest.mark.usefixtures("mock_projector_class", "mock_no_platforms")
async def test_coordinator(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry, mock_projector: MagicMock
) -> None:
    """Test the coordinator passes commands and listeners on to the projector."""
    mock_projector.unique_id = MAC_ADDRESS
    await setup_integration(hass, mock_config_entry)
    coordinator = mock_config_entry.runtime_data

    assert coordinator.device_info.identifiers == {(DOMAIN, MAC_ADDRESS)}
    assert coordinator.device_info.connections == {
        (dr.CONNECTION_NETWORK_MAC, MAC_ADDRESS)
    }
    assert coordinator.device_info.name == f"BenQ {MODEL}"

    mock_projector.send_command.return_value = "on"
    assert await coordinator.async_send_command("pow") == "on"
    mock_projector.send_command.assert_awaited_with("pow")
    assert await coordinator.async_send_command("pow", "on") == "on"
    mock_projector.send_command.assert_awaited_with("pow", "on")

    remove = coordinator.async_add_listener(lambda: None, "ltim")
    mock_projector.add_listener.assert_called_with(command="ltim")
    remove()


@pytest.mark.usefixtures("mock_projector_class", "mock_no_platforms")
async def test_log_when_unavailable(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    mock_projector: MagicMock,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Test it's logged once when the projector can't be reached and once when it's back."""
    caplog.set_level("INFO", logger="custom_components.benqprojector")
    await setup_integration(hass, mock_config_entry)

    await push_update(hass, mock_projector, "pow", BenQProjector.POWERSTATUS_UNKNOWN)
    await push_update(hass, mock_projector, "pow", BenQProjector.POWERSTATUS_UNKNOWN)
    assert caplog.text.count("is unavailable") == 1

    await push_update(hass, mock_projector, "pow", BenQProjector.POWERSTATUS_ON)
    await push_update(hass, mock_projector, "pow", BenQProjector.POWERSTATUS_OFF)
    assert caplog.text.count("is available again") == 1
