"""Shared helpers for ZTE Router entities."""
from __future__ import annotations

import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, MANUFACTURER
from .coordinator import ZTEDataUpdateCoordinator

_LOGGER = logging.getLogger(__name__)


def build_device_info(coordinator: ZTEDataUpdateCoordinator) -> DeviceInfo:
    """Device registry entry shared by every entity of this router."""
    device = coordinator.data.get("device", {}) if coordinator.data else {}
    serial = device.get("serial_number") or coordinator.entry.data["host"]
    return DeviceInfo(
        identifiers={(DOMAIN, serial)},
        name=coordinator.device_name,
        manufacturer=MANUFACTURER,
        model=device.get("model") or "ZTE Router",
        sw_version=device.get("software_version"),
        hw_version=device.get("hardware_version"),
        serial_number=serial,
    )


def build_client_device_info(coordinator: ZTEDataUpdateCoordinator) -> DeviceInfo:
    """Child device holding only LAN/Wi-Fi client trackers."""
    device = coordinator.data.get("device", {}) if coordinator.data else {}
    serial = device.get("serial_number") or coordinator.entry.data["host"]
    fields: dict[str, Any] = {
        "identifiers": {(DOMAIN, f"{serial}_clients")},
        # Fixed short name: entity ids must not inherit the long router name,
        # and only the mesh master exposes a clients device, so no clashes.
        "name": "接入设备",
        "manufacturer": MANUFACTURER,
        "model": "LAN / Wi-Fi clients",
    }
    try:
        # via_device_id wants the registry id, and only exists once the router
        # device is registered - async_register_main_device() does that before
        # any platform is set up.
        parent_id = dr.async_get_device_id_by_identifier(
            coordinator.hass,
            (DOMAIN, serial),
            config_entry_id=coordinator.entry.entry_id,
        )
    except ValueError:
        _LOGGER.debug("Router device not registered yet, linking by identifier")
        return DeviceInfo(via_device=(DOMAIN, serial), **fields)
    return DeviceInfo(via_device_id=parent_id, **fields)


@callback
def async_register_main_device(
    hass: HomeAssistant, entry: ConfigEntry, coordinator: ZTEDataUpdateCoordinator
) -> None:
    """Create the router device before the platforms load.

    Child devices (LAN clients) link to it with ``via_device_id``, which needs
    the parent device to be in the registry already; device infos are otherwise
    only applied when the first entity carrying them is added.
    """
    info = build_device_info(coordinator)
    dr.async_get(hass).async_get_or_create(
        config_entry_id=entry.entry_id,
        identifiers=info.identifiers,
        name=info.name,
        manufacturer=info.manufacturer,
        model=info.model,
        sw_version=info.sw_version,
        hw_version=info.hw_version,
        serial_number=info.serial_number,
    )


class ZTEEntity(CoordinatorEntity[ZTEDataUpdateCoordinator]):
    """Base entity bound to the ZTE router device."""

    _attr_should_poll = False
    # Entity names come from the translation keys of each description and are
    # prefixed with the device name by Home Assistant.
    _attr_has_entity_name = True

    def __init__(self, coordinator: ZTEDataUpdateCoordinator) -> None:
        super().__init__(coordinator)
        device = coordinator.data.get("device", {}) if coordinator.data else {}
        serial = device.get("serial_number") or coordinator.entry.data["host"]
        self._attr_device_info = build_device_info(coordinator)
        self._attr_unique_id_base = serial

    @callback
    def _handle_coordinator_update(self) -> None:
        self.async_write_ha_state()


def dig(data: dict[str, Any], *path: str, default: Any = None) -> Any:
    """Safely walk nested dicts."""
    node: Any = data
    for key in path:
        if not isinstance(node, dict):
            return default
        node = node.get(key)
        if node is None:
            return default
    return node
