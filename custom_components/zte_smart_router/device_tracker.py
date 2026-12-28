"""Device tracker platform for ZTE Router (LAN devices)."""
from __future__ import annotations

import logging
from typing import Any

from homeassistant.components.device_tracker import ScannerEntity
from homeassistant.const import CONF_HOST
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .coordinator import ZTEConfigEntry, ZTEDataUpdateCoordinator
from .entity import build_client_device_info

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ZTEConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up device trackers for all known LAN devices."""
    coordinator: ZTEDataUpdateCoordinator = entry.runtime_data
    # How many coordinator updates to tolerate a missing topology read before
    # falling back to the classic "track my own LAN" behaviour. The slow tier
    # (which carries topology) sits behind ~10 faster endpoints inside the
    # poll budget, so one slow read can legitimately fail without the router
    # being down; three full cycles is long enough to absorb that without
    # leaving a standalone router without trackers forever. Even then the
    # fallback is provisional: the moment a topology read reveals this entry
    # is a mesh agent, everything built here is removed again — a slave node
    # must never permanently own the controller's scanner entities.
    max_unknown_updates = coordinator.slow_every * 3
    unknown_updates = 0
    known_macs: set[str] = set()
    built: list[ZTEDeviceTracker] = []

    @callback
    def _remove_built() -> None:
        for entity in built:
            hass.async_create_task(entity.async_remove())
        built.clear()
        known_macs.clear()

    @callback
    def async_update_trackers() -> None:
        """Add (or revoke) trackers as the mesh role becomes known."""
        nonlocal unknown_updates
        role = coordinator.mesh_role
        if role is False:
            # this entry is a mesh agent: the controller owns the trackers.
            # drop anything a provisional fallback built while topology was
            # unreadable, so slave nodes never steal registry ownership of
            # the controller's scanner entities.
            if built:
                _LOGGER.debug(
                    "%s: removing fallback trackers: topology reports this "
                    "entry is a mesh agent",
                    entry.data[CONF_HOST],
                )
                _remove_built()
            return
        if role is None:
            unknown_updates += 1
            if unknown_updates < max_unknown_updates:
                return
            _LOGGER.info(
                "%s: topology unavailable after %s updates; building device "
                "trackers provisionally (removed automatically if topology "
                "later reports a mesh agent)",
                entry.data[CONF_HOST],
                unknown_updates,
            )
        new_entities = []
        for device in coordinator.lan_devices:
            mac = device.get("mac")
            if not mac or mac in known_macs:
                continue
            known_macs.add(mac)
            entity = ZTEDeviceTracker(coordinator, device)
            built.append(entity)
            new_entities.append(entity)
        if new_entities:
            async_add_entities(new_entities)

    # add entities for whatever the first refresh already saw,
    # and keep listening for newly connected devices
    async_update_trackers()
    entry.async_on_unload(coordinator.async_add_listener(async_update_trackers))


class ZTEDeviceTracker(CoordinatorEntity[ZTEDataUpdateCoordinator], ScannerEntity):
    """Representation of a LAN/WiFi device tracked by the ZTE router."""

    _attr_should_poll = False
    # Translate the custom state attributes (mac, ip, band, ...) through
    # entity.device_tracker.device_tracker.state_attributes.<key>.name
    _attr_translation_key = "device_tracker"
    # HA 2026.11+ forces scanner entities to be disabled by default; a client
    # tracker is the whole point of this platform, so default to enabled.
    _attr_entity_registry_enabled_default = True

    def __init__(self, coordinator: ZTEDataUpdateCoordinator, device: dict[str, Any]) -> None:
        super().__init__(coordinator)
        self._attr_device_info = build_client_device_info(coordinator)
        self._mac = device["mac"]
        self._last_good_name: str | None = None
        self._update_from_device(device)

    def _current_device(self) -> dict[str, Any] | None:
        # O(1) lookup via the coordinator's per-poll MAC index instead of
        # rescanning the whole LAN list for every property read.
        return self.coordinator.lan_device(self._mac)

    def _update_from_device(self, device: dict[str, Any]) -> None:
        # display name chain: DevName (web/app alias, survives offline)
        # > AliasName (app per-client alias) > HostName (self-reported)
        detail = (self.coordinator.data or {}).get("clients", {}).get(self._mac, {})
        name = (
            device.get("dev_name")
            or detail.get("alias")
            or device.get("hostname")
        )
        # anti-downgrade cache: keep the last meaningful name when a poll
        # hiccup returns nothing/generic, but let real renames (or clearing
        # an alias) through as soon as the router reports a value again
        if name and name != "unknown":
            self._last_good_name = name
        elif self._last_good_name:
            name = self._last_good_name
        self._attr_name = name
        # enrich with the per-client detail the app page exposes
        # (vue_client_data): alias, IPv6 addresses, live rates, last seen
        self._attr_extra_state_attributes = {
            "mac": self._mac,
            "ip": device.get("ip"),
            "connection_type": device.get("connection_type"),
            "interface": device.get("interface"),
            "band": device.get("band") or None,
            "rssi": device.get("rssi") or None,
            "is_guest": device.get("is_guest"),
            "parent_device": device.get("parent_device") or None,
            "device_type": device.get("device_type") or None,
            "rx_bytes": device.get("rx_bytes"),
            "tx_bytes": device.get("tx_bytes"),
            "ipv6": detail.get("ipv6") or None,
            "ipv6_gua": detail.get("ipv6_gua") or None,
            "alias": detail.get("alias") or None,
            "iface_type": detail.get("iface_type") or None,
            "last_connection": detail.get("last_connection") or None,
            "up_rate": detail.get("up_rate") or None,
            "down_rate": detail.get("down_rate") or None,
        }

    @callback
    def _handle_coordinator_update(self) -> None:
        device = self._current_device()
        if device:
            self._update_from_device(device)
        self.async_write_ha_state()

    @property
    def ip_address(self) -> str | None:
        device = self._current_device()
        return device.get("ip") if device else None

    @property
    def mac_address(self) -> str | None:
        return self._mac

    @property
    def hostname(self) -> str | None:
        device = self._current_device()
        return device.get("hostname") if device else None

    @property
    def is_connected(self) -> bool:
        device = self._current_device()
        return bool(device and device.get("active"))
