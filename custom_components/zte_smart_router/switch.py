"""Switch platform for ZTE Router."""
from __future__ import annotations

import logging
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from homeassistant.components.switch import SwitchEntity, SwitchEntityDescription
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import KEY_MUMIMO
from .coordinator import ZTEConfigEntry, ZTEDataUpdateCoordinator
from .entity import ZTEEntity, build_device_info, dig
from .zte_client import ZTECommandError, ZTEConnectionError

_LOGGER = logging.getLogger(__name__)


@dataclass(frozen=True, kw_only=True)
class ZTESwitchDescription(SwitchEntityDescription):
    is_on_fn: Callable[[dict[str, Any]], bool] = lambda data: False
    turn_on_fn: str = ""
    turn_off_fn: str = ""
    available_fn: Callable[[dict[str, Any]], bool] = lambda data: True


SWITCHES: tuple[ZTESwitchDescription, ...] = (
    ZTESwitchDescription(
        key="dual_band_sync",
        translation_key="dual_band_sync",
        icon="mdi:access-point-network",
        is_on_fn=lambda d: dig(d, "wifi", "dual_band_sync", default=False),
        turn_on_fn="main_wifi_dual_on",
        turn_off_fn="main_wifi_dual_off",
    ),
    ZTESwitchDescription(
        key="mlo",
        translation_key="mlo",
        icon="mdi:lan-connect",
        is_on_fn=lambda d: dig(d, "wifi", "mlo_enabled", default=False),
        turn_on_fn="main_wifi_mlo_on",
        turn_off_fn="main_wifi_mlo_off",
    ),
    ZTESwitchDescription(
        key="wifi_2g",
        translation_key="wifi_2g",
        icon="mdi:wifi",
        is_on_fn=lambda d: dig(d, "wifi", "main", "2.4ghz", "enabled", default=False),
        turn_on_fn="main_wifi_2g_on",
        turn_off_fn="main_wifi_2g_off",
    ),
    ZTESwitchDescription(
        key="hide_2g",
        translation_key="hide_2g",
        icon="mdi:wifi-off",
        is_on_fn=lambda d: dig(d, "wifi", "main", "2.4ghz", "hidden", default=False),
        turn_on_fn="main_wifi_hide2g_on",
        turn_off_fn="main_wifi_hide2g_off",
    ),
    ZTESwitchDescription(
        key="wifi_5g",
        translation_key="wifi_5g",
        icon="mdi:wifi",
        is_on_fn=lambda d: dig(d, "wifi", "main", "5ghz", "enabled", default=False),
        turn_on_fn="main_wifi_5g_on",
        turn_off_fn="main_wifi_5g_off",
    ),
    ZTESwitchDescription(
        key="hide_5g",
        translation_key="hide_5g",
        icon="mdi:wifi-off",
        is_on_fn=lambda d: dig(d, "wifi", "main", "5ghz", "hidden", default=False),
        turn_on_fn="main_wifi_hide5g_on",
        turn_off_fn="main_wifi_hide5g_off",
    ),
    ZTESwitchDescription(
        key="guest_wifi_2g",
        translation_key="guest_wifi_2g",
        icon="mdi:wifi-strength-2",
        is_on_fn=lambda d: dig(d, "guest_wifi", "2.4ghz", "enabled", default=False),
        turn_on_fn="guest_2g_on",
        turn_off_fn="guest_2g_off",
    ),
    ZTESwitchDescription(
        key="guest_wifi_5g",
        translation_key="guest_wifi_5g",
        icon="mdi:wifi-strength-4",
        is_on_fn=lambda d: dig(d, "guest_wifi", "5ghz", "enabled", default=False),
        turn_on_fn="guest_5g_on",
        turn_off_fn="guest_5g_off",
    ),
    ZTESwitchDescription(
        key="wifi5_compat",
        translation_key="wifi5_compat",
        icon="mdi:wifi-cog",
        is_on_fn=lambda d: dig(d, "wifi_compat", "force_wifi", default=False),
        turn_on_fn="compat_on",
        turn_off_fn="compat_off",
        available_fn=lambda d: bool(d.get("wifi_compat")),
    ),
    ZTESwitchDescription(
        key="wifi5_compat_2g",
        translation_key="wifi5_compat_2g",
        icon="mdi:wifi-plus",
        # the router keeps the band Enable flags while the master switch is
        # off, but the SSIDs only broadcast when ForceWiFi is on: report the
        # effective state (master AND band) so HA never shows "on" bands
        # while the whole compat network is off
        is_on_fn=lambda d: (
            dig(d, "wifi_compat", "force_wifi", default=False)
            and dig(d, "wifi_compat", "2.4ghz", "enabled", default=False)
        ),
        turn_on_fn="compat_2g_on",
        turn_off_fn="compat_2g_off",
        available_fn=lambda d: bool(dig(d, "wifi_compat", "2.4ghz")),
    ),
    ZTESwitchDescription(
        key="wifi5_compat_5g",
        translation_key="wifi5_compat_5g",
        icon="mdi:wifi-plus",
        is_on_fn=lambda d: (
            dig(d, "wifi_compat", "force_wifi", default=False)
            and dig(d, "wifi_compat", "5ghz", "enabled", default=False)
        ),
        turn_on_fn="compat_5g_on",
        turn_off_fn="compat_5g_off",
        available_fn=lambda d: bool(dig(d, "wifi_compat", "5ghz")),
    ),
    ZTESwitchDescription(
        key="mumimo",
        translation_key="mumimo",
        icon="mdi:radar",
        is_on_fn=lambda d: dig(d, KEY_MUMIMO, "mumimo", default=False),
        turn_on_fn="mumimo_on",
        turn_off_fn="mumimo_off",
        available_fn=lambda d: d.get(KEY_MUMIMO) is not None,
    ),
)

# maps descriptive action names to client calls
MAIN_WIFI_OVERRIDES: dict[str, dict[str, Any]] = {
    "main_wifi_dual_on": {"dual_band_sync": True},
    "main_wifi_dual_off": {"dual_band_sync": False},
    "main_wifi_mlo_on": {"mlo": True},
    "main_wifi_mlo_off": {"mlo": False},
    "main_wifi_2g_on": {"enable_2g": True},
    "main_wifi_2g_off": {"enable_2g": False},
    "main_wifi_5g_on": {"enable_5g": True},
    "main_wifi_5g_off": {"enable_5g": False},
    "main_wifi_hide2g_on": {"hide_2g": True},
    "main_wifi_hide2g_off": {"hide_2g": False},
    "main_wifi_hide5g_on": {"hide_5g": True},
    "main_wifi_hide5g_off": {"hide_5g": False},
}


def _mumimo_unsupported(data: dict[str, Any]) -> bool:
    """True when the router answered the Wi-Fi 7 endpoint without the feature.

    Wi-Fi 6 models (e.g. ZXHN E2631) have no Wi-Fi 7 special-features page,
    so the endpoint returns no array and the client stores ``None``. The
    switch must not exist for them (an unavailable entity is just clutter).
    A missing key means the endpoint could not be read this round (transient
    failure), so keep the entity instead of deleting it.
    """
    return KEY_MUMIMO in data and data.get(KEY_MUMIMO) is None


# Consecutive conclusive full polls without any MU-MIMO data before the
# entity is dropped: tolerates transient read failures, still converges in
# ~3 full cycles (~90s) on firmware where the endpoint never answers.
MUMIMO_MISS_LIMIT = 3


def _mumimo_should_be_dropped(data: dict[str, Any], miss_streak: int) -> bool:
    """The MU-MIMO entity must go.

    Either the router explicitly answered "unsupported" (endpoint returned
    empty or an error code), or several complete full polls in a row never
    produced MU-MIMO data at all -- firmware without the Wi-Fi 7 page.
    """
    return _mumimo_unsupported(data) or miss_streak >= MUMIMO_MISS_LIMIT


def supported_switch_descriptions(data: dict[str, Any]) -> list[ZTESwitchDescription]:
    """Switch descriptions valid for this router's capabilities."""
    if _mumimo_unsupported(data):
        return [desc for desc in SWITCHES if desc.key != "mumimo"]
    return list(SWITCHES)


def _remove_unsupported_mumimo_entity(
    hass: HomeAssistant, coordinator: ZTEDataUpdateCoordinator
) -> None:
    """Drop the leftover MU-MIMO registry entry on older installs.

    Older versions created the switch unconditionally; once a Wi-Fi 6 router
    is identified as unsupported the existing registry entry has to go, or
    Home Assistant keeps restoring it as an unavailable entity.
    """
    data = coordinator.data or {}
    device = data.get("device", {}) if isinstance(data.get("device"), dict) else {}
    serial = device.get("serial_number") or coordinator.entry.data["host"]
    unique_id = f"{serial}_mumimo"
    registry = er.async_get(hass)
    for entity in list(registry.entities.values()):
        # entity.platform holds the *integration* domain ("zte_smart_router"),
        # not the entity domain, so select the switch by its entity_id.
        if (
            entity.entity_id.startswith("switch.")
            and entity.config_entry_id == coordinator.entry.entry_id
            and entity.unique_id == unique_id
        ):
            registry.async_remove(entity.entity_id)
            break


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ZTEConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator = entry.runtime_data
    data = coordinator.data or {}
    if _mumimo_unsupported(data):
        _remove_unsupported_mumimo_entity(hass, coordinator)

    def _cleanup_when_unsupported() -> None:
        # MU-MIMO support is decided by the router's own answer, which may
        # only arrive with the first full poll -- after this platform has
        # already set up. Drop the leftover entity as soon as the data
        # confirms the endpoint is unsupported (or conclusively absent).
        if _mumimo_should_be_dropped(coordinator.data or {}, coordinator.mumimo_miss):
            _remove_unsupported_mumimo_entity(hass, coordinator)

    entry.async_on_unload(coordinator.async_add_listener(_cleanup_when_unsupported))

    async_add_entities(
        [ZTEPauseSwitch(coordinator), ZTELedSwitch(coordinator), ZTEUpnpSwitch(coordinator)]
        + [ZTESwitch(coordinator, desc) for desc in supported_switch_descriptions(data)]
    )


class ZTEPauseSwitch(CoordinatorEntity[ZTEDataUpdateCoordinator], SwitchEntity):
    """Pause/resume polling (like zte_tracker's pause switch).

    Purely local: it never talks to the router, so it keeps working while
    polling is paused. With the switch ON the integration sends no requests
    at all, leaving the single admin session free for the router web UI or
    the ZTE mobile app. Every other entity freezes at its last known state.
    """

    _attr_should_poll = False
    _attr_has_entity_name = True
    _attr_icon = "mdi:pause-circle"
    _attr_translation_key = "pause_tracker"

    def __init__(self, coordinator: ZTEDataUpdateCoordinator) -> None:
        super().__init__(coordinator)
        self._attr_device_info = build_device_info(coordinator)
        device = coordinator.data.get("device", {}) if coordinator.data else {}
        serial = device.get("serial_number") or coordinator.entry.data["host"]
        self._attr_unique_id = f"{serial}_pause_tracker"
        self._attr_is_on = coordinator.paused

    @property
    def suggested_object_id(self) -> str | None:
        """Stable, language independent entity_id (switch.pause_tracker)."""
        return "pause_tracker"

    @property
    def available(self) -> bool:
        """Always available: the switch itself needs no router round-trip."""
        return True

    @callback
    def _handle_coordinator_update(self) -> None:
        self._attr_is_on = self.coordinator.paused
        self.async_write_ha_state()

    async def async_turn_on(self, **kwargs: Any) -> None:
        self.coordinator.pause()
        self._attr_is_on = True
        self.async_write_ha_state()

    async def async_turn_off(self, **kwargs: Any) -> None:
        self.coordinator.resume()
        self._attr_is_on = False
        self.async_write_ha_state()


class ZTESwitch(ZTEEntity, SwitchEntity):
    """Representation of a ZTE router switch."""

    entity_description: ZTESwitchDescription

    def __init__(
        self,
        coordinator: ZTEDataUpdateCoordinator,
        description: ZTESwitchDescription,
    ) -> None:
        super().__init__(coordinator)
        self.entity_description = description
        self._attr_unique_id = f"{self._attr_unique_id_base}_{description.key}"
        self._optimistic: bool | None = None
        self._optimistic_deadline = 0.0

    @property
    def suggested_object_id(self) -> str | None:
        """Stable, language independent entity_id (e.g. sensor.wan_ip)."""
        return self.entity_description.key

    @property
    def is_on(self) -> bool:
        if self._optimistic is not None:
            return self._optimistic
        return self.entity_description.is_on_fn(self.coordinator.data)

    def _handle_coordinator_update(self) -> None:
        """Drop the optimistic value once the router reports the new state."""
        if self._optimistic is not None:
            actual = self.entity_description.is_on_fn(self.coordinator.data or {})
            if actual == self._optimistic or time.monotonic() >= self._optimistic_deadline:
                self._optimistic = None
        super()._handle_coordinator_update()

    @property
    def available(self) -> bool:
        return self.coordinator.last_update_success and self.entity_description.available_fn(
            self.coordinator.data
        )

    async def _apply(self, action: str) -> None:
        # coordinator-wide lock: fast double taps and two switches toggled
        # together both go through the same gate, so each submission is built
        # from the data refreshed by the previous one
        async with self.coordinator.apply_lock:
            await self._apply_unlocked(action)

    async def _apply_unlocked(self, action: str) -> None:
        from functools import partial

        client = self.coordinator.client
        data = self.coordinator.data
        try:
            if action.startswith("main_wifi"):
                await self.hass.async_add_executor_job(
                    partial(client.set_main_wifi, **MAIN_WIFI_OVERRIDES[action])
                )
            elif action.startswith("guest_"):
                cur_2g = dig(data, "guest_wifi", "2.4ghz", "enabled", default=False)
                cur_5g = dig(data, "guest_wifi", "5ghz", "enabled", default=False)
                enable_2g, enable_5g = cur_2g, cur_5g
                if action == "guest_2g_on":
                    enable_2g = True
                elif action == "guest_2g_off":
                    enable_2g = False
                elif action == "guest_5g_on":
                    enable_5g = True
                elif action == "guest_5g_off":
                    enable_5g = False
                await self.hass.async_add_executor_job(
                    partial(client.set_guest_wifi, enable_2g, enable_5g)
                )
            elif action == "compat_on":
                await self.hass.async_add_executor_job(client.set_wifi_compat, True)
            elif action == "compat_off":
                await self.hass.async_add_executor_job(client.set_wifi_compat, False)
            elif action == "compat_2g_on":
                await self.hass.async_add_executor_job(
                    partial(client.set_wifi_compat, enable_2g=True)
                )
            elif action == "compat_2g_off":
                await self.hass.async_add_executor_job(
                    partial(client.set_wifi_compat, enable_2g=False)
                )
            elif action == "compat_5g_on":
                await self.hass.async_add_executor_job(
                    partial(client.set_wifi_compat, enable_5g=True)
                )
            elif action == "compat_5g_off":
                await self.hass.async_add_executor_job(
                    partial(client.set_wifi_compat, enable_5g=False)
                )
            elif action == "mumimo_on":
                await self.hass.async_add_executor_job(client.set_mumimo, True)
            elif action == "mumimo_off":
                await self.hass.async_add_executor_job(client.set_mumimo, False)
        except ZTECommandError as err:
            raise HomeAssistantError(str(err)) from err
        await self.coordinator.async_request_full_refresh()

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self._run(self.entity_description.turn_on_fn, True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self._run(self.entity_description.turn_off_fn, False)

    async def _run(self, action: str, target: bool) -> None:
        """Show the new state immediately, then apply it on the router."""
        self._optimistic = target
        self._optimistic_deadline = time.monotonic() + 15
        self.async_write_ha_state()
        try:
            await self._apply(action)
        except Exception:
            self._optimistic = None
            self.async_write_ha_state()
            raise


class ZTELedSwitch(ZTEEntity, SwitchEntity):
    """On/off switch for the router LED indicator.

    The underlying ``LedSchedule`` field is actually three-state on ZTE
    firmware (1=on / 0=off / 2=scheduled); a plain switch simply writes 1/0
    and the client keeps the configured time window untouched.
    """

    _attr_icon = "mdi:led-on"
    _attr_translation_key = "led"

    def __init__(self, coordinator: ZTEDataUpdateCoordinator) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{self._attr_unique_id_base}_led"
        self._optimistic: bool | None = None
        self._optimistic_deadline = 0.0

    @property
    def suggested_object_id(self) -> str | None:
        """Stable, language independent entity_id (switch.<device>_led)."""
        return "led"

    @property
    def is_on(self) -> bool:
        if self._optimistic is not None:
            return self._optimistic
        return dig(self.coordinator.data, "led", "mode", default="") == "1"

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self._set_led(True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self._set_led(False)

    async def _set_led(self, on: bool) -> None:
        self._optimistic = on
        self._optimistic_deadline = time.monotonic() + 15
        self.async_write_ha_state()
        try:
            async with self.coordinator.apply_lock:
                await self.hass.async_add_executor_job(
                    self.coordinator.client.set_led_schedule, 1 if on else 0
                )
        except (ZTECommandError, ZTEConnectionError) as err:
            self._optimistic = None
            self.async_write_ha_state()
            raise HomeAssistantError(str(err)) from err
        await self.coordinator.async_request_full_refresh()

    @callback
    def _handle_coordinator_update(self) -> None:
        # Keep the optimistic value until the router actually reports it (or
        # the deadline passes), otherwise a fast poll with a stale snapshot
        # makes the switch flicker back to the old state.
        if self._optimistic is not None:
            actual = dig(self.coordinator.data, "led", "mode", default="") == "1"
            if actual == self._optimistic or time.monotonic() >= self._optimistic_deadline:
                self._optimistic = None
        super()._handle_coordinator_update()


class ZTEUpnpSwitch(ZTEEntity, SwitchEntity):
    """On/off switch for the router's UPnP IGD."""

    _attr_icon = "mdi:network"
    _attr_translation_key = "upnp"

    def __init__(self, coordinator: ZTEDataUpdateCoordinator) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{self._attr_unique_id_base}_upnp"
        self._optimistic: bool | None = None
        self._optimistic_deadline = 0.0

    @property
    def suggested_object_id(self) -> str | None:
        """Stable, language independent entity_id (switch.<device>_upnp)."""
        return "upnp"

    @property
    def is_on(self) -> bool:
        if self._optimistic is not None:
            return self._optimistic
        return bool(self.coordinator.data.get("upnp", False))

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self._set_upnp(True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self._set_upnp(False)

    async def _set_upnp(self, on: bool) -> None:
        self._optimistic = on
        self._optimistic_deadline = time.monotonic() + 15
        self.async_write_ha_state()
        try:
            async with self.coordinator.apply_lock:
                await self.hass.async_add_executor_job(
                    self.coordinator.client.set_upnp, on
                )
        except (ZTECommandError, ZTEConnectionError) as err:
            self._optimistic = None
            self.async_write_ha_state()
            raise HomeAssistantError(str(err)) from err
        await self.coordinator.async_request_full_refresh()

    @callback
    def _handle_coordinator_update(self) -> None:
        # Same deadline guard as the other switches: don't drop the optimistic
        # value until the router's own data confirms it or the deadline lapses.
        if self._optimistic is not None:
            actual = bool((self.coordinator.data or {}).get("upnp", False))
            if actual == self._optimistic or time.monotonic() >= self._optimistic_deadline:
                self._optimistic = None
        super()._handle_coordinator_update()
