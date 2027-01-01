"""Data update coordinator for ZTE Router."""
from __future__ import annotations

import asyncio
import ipaddress
import logging
import time
from datetime import timedelta
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import (
    CONF_FULL_INTERVAL,
    CONF_SCAN_INTERVAL,
    DEFAULT_FULL_INTERVAL,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
    KEY_DEVICE,
    KEY_LAN_DEVICES,
    KEY_TOPOLOGY,
)
from .zte_client import (
    ZTEAuthError,
    ZTECommandError,
    ZTEConnectionError,
    ZTECredentialsError,
    ZTERouterClient,
)

_LOGGER = logging.getLogger(__name__)

# A top-level key whose reader has not succeeded for this long is dropped
# instead of being shown indefinitely as a stale value. Default full cycle is
# 30s, so 90s tolerates two missed full cycles.
STALE_KEY_AFTER: float = 90.0


def _next_mumimo_miss(current: int, fresh: dict[str, Any]) -> int:
    """Track consecutive full polls that conclusively lack MU-MIMO data.

    ``mumimo`` missing while the very last reader (``fwver``) succeeded means
    the endpoint itself could not be read on this firmware -- not a budget
    abort, which stops before ``fwver`` too. Budget aborts (inconclusive)
    keep the previous count.
    """
    if "mumimo" in fresh:
        return 0
    if "fwver" in fresh:
        return current + 1
    return current


class ZTEDataUpdateCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Poll the router and expose the aggregated state.

    Polling runs in two tiers: the fast endpoints (WiFi/WAN/MU-MIMO) every
    few seconds, the slow ones (device info, LAN devices, mesh topology) every
    ``SLOW_REFRESH_EVERY`` cycles.
    """

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, client: ZTERouterClient) -> None:
        scan_interval = entry.options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)
        super().__init__(
            hass,
            _LOGGER,
            name=f"{DOMAIN}_{entry.data[CONF_HOST]}",
            update_interval=timedelta(seconds=scan_interval),
        )
        self.client = client
        self.entry = entry
        self._cycle = 0
        # MAC -> device lookup, rebuilt on each poll. Tracker entities query
        # this instead of linearly scanning the whole LAN list per property.
        self._lan_index: dict[str, dict[str, Any]] = {}
        # one WiFi write at a time for the whole integration: every switch
        # re-submits a full form, so two switches toggled at once (UI or
        # automation) would build their form from the same stale snapshot
        # and the later submission would silently undo the earlier one
        self._apply_lock = asyncio.Lock()
        # monotonic timestamp of the last successful read per top-level data key
        self._key_ts: dict[str, float] = {}
        # set by async_request_full_refresh() after a switch write
        self._force_full = False
        # consecutive full polls where every reader succeeded yet MU-MIMO
        # data still never landed (firmware without the Wi-Fi 7 page)
        self._mumimo_miss = 0
        full_interval = entry.options.get(CONF_FULL_INTERVAL, DEFAULT_FULL_INTERVAL)
        self._slow_every = max(1, round(full_interval / max(1, scan_interval)))

    @property
    def mumimo_miss(self) -> int:
        """Consecutive conclusive full polls that produced no MU-MIMO data."""
        return self._mumimo_miss

    @property
    def apply_lock(self) -> asyncio.Lock:
        """Serialise write operations that submit a whole config form."""
        return self._apply_lock

    @property
    def slow_every(self) -> int:
        """Number of fast cycles between two slow (full) polls."""
        return self._slow_every

    @property
    def mesh_role(self) -> bool | None:
        """True when this entry's router is the mesh controller.

        False for a mesh agent, None while no topology read has succeeded yet,
        so callers can wait instead of guessing.

        Single source of truth for the tracker platform, re-evaluated on every
        access: a role guessed during a topology outage (provisional fallback)
        is corrected here the moment a topology read lands.

        In a mesh every node's LAN list contains the whole network, but only
        the controller carries the user-set device names (DevName). HA
        2026.12 forces scanner unique_id = MAC, so slave nodes building
        trackers for the same MACs would steal registry ownership and
        degrade the display names. Trackers are therefore built once, by
        the controller only.

        The topology endpoint only ever reports the controller's IP, so the
        comparison is IP-only: when the entry was configured with a hostname
        (or anything else that is not a literal IP) there is nothing reliable
        to compare against and the node acts as a controller.
        """
        topo = (self.data or {}).get(KEY_TOPOLOGY) or {}
        if "controller" not in topo:
            return None
        ctrl_ip = str((topo.get("controller") or {}).get("ip") or "").strip()
        if not ctrl_ip:
            # standalone router: no controller above this node
            return True
        host = str(self.entry.data[CONF_HOST]).strip()
        try:
            return ipaddress.ip_address(host) == ipaddress.ip_address(ctrl_ip)
        except ValueError:
            _LOGGER.debug(
                "%s is not a literal IP; cannot compare with controller %s",
                host,
                ctrl_ip,
            )
            return True

    @property
    def device_name(self) -> str:
        """Device name from the router's reported model.

        Rename the device in Home Assistant's device dialog (name_by_user);
        the options flow no longer carries a device name field.
        """
        return self.device_info_state.get("model") or "ZTE Router"

    def _is_slow_cycle(self) -> bool:
        """True when the device/LAN/topology endpoints should be refreshed."""
        if self.data is None:
            return True
        self._cycle += 1
        return self._cycle % self._slow_every == 0

    async def _async_update_data(self) -> dict[str, Any]:
        full = self._force_full or self._is_slow_cycle()
        self._force_full = False
        try:
            if full:
                # merge instead of replace: a full poll that skips (or fails on)
                # one endpoint must not wipe that key, otherwise every entity
                # bound to it flashes "unavailable" until the next fast poll
                fresh = await self.hass.async_add_executor_job(self.client.poll_all)
            else:
                fresh = await self.hass.async_add_executor_job(self.client.poll_fast)
            data = dict(self.data or {})
            self._merge_fresh(data, fresh)
            self._prune_stale(data)
            self._rebuild_lan_index(data)
            if full:
                self._mumimo_miss = _next_mumimo_miss(self._mumimo_miss, fresh)
            return data
        except ZTECredentialsError as err:
            # Only a real username/password rejection should trigger reauth.
            raise ConfigEntryAuthFailed(f"Authentication error: {err}") from err
        except (ZTEAuthError, ZTEConnectionError, ZTECommandError) as err:
            # Transient session loss (reboot, preemption, cooldown) is a normal
            # update failure; forcing reauth here asks the user to retype a
            # perfectly valid password.
            raise UpdateFailed(f"Error communicating with router: {err}") from err

    def _merge_fresh(self, data: dict[str, Any], fresh: dict[str, Any]) -> None:
        now = time.monotonic()
        for key, value in fresh.items():
            data[key] = value
            self._key_ts[key] = now

    def _prune_stale(self, data: dict[str, Any]) -> None:
        now = time.monotonic()
        expired = [key for key, ts in self._key_ts.items() if now - ts > STALE_KEY_AFTER]
        for key in expired:
            self._key_ts.pop(key, None)
            data.pop(key, None)
        if expired:
            _LOGGER.warning("Dropping stale router data: %s", ", ".join(sorted(expired)))

    async def async_request_full_refresh(self) -> None:
        """Force the next refresh to read every endpoint.

        Switch writes call this so the authoritative state of slow-tier
        endpoints (LED, UPnP, Wi-Fi 5 compatibility, MU-MIMO) is read back
        immediately instead of waiting for the next full cycle.
        """
        self._force_full = True
        await self.async_request_refresh()

    def _rebuild_lan_index(self, data: dict[str, Any]) -> None:
        self._lan_index = {
            dev["mac"]: dev
            for dev in (data.get(KEY_LAN_DEVICES) or [])
            if isinstance(dev, dict) and dev.get("mac")
        }

    @property
    def device_info_state(self) -> dict[str, Any]:
        return self.data.get(KEY_DEVICE, {}) if self.data else {}

    @property
    def lan_devices(self) -> list[dict[str, Any]]:
        return (self.data or {}).get(KEY_LAN_DEVICES, []) or []

    def lan_device(self, mac: str) -> dict[str, Any] | None:
        """O(1) lookup of a LAN device by MAC."""
        return self._lan_index.get(mac)

    # ------------------------------------------------------------------
    # pause / resume polling (mirrors zte_tracker's pause switch)
    # ------------------------------------------------------------------
    @property
    def paused(self) -> bool:
        """True while scheduled polling is suspended."""
        return self.update_interval is None

    def pause(self) -> None:
        """Suspend all scheduled polling.

        While paused the integration generates zero traffic to the router so
        the user can manage the web UI (or the mobile app) without the
        integration fighting over the single admin session. Entities keep
        showing their last known state.
        """
        self._unschedule_refresh()
        self.update_interval = None
        _LOGGER.info("Polling paused for %s", self.name)

    def resume(self) -> None:
        """Restart scheduled polling with the configured intervals."""
        scan_interval = self.entry.options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)
        self._cycle = 0
        self._force_full = True
        self.update_interval = timedelta(seconds=scan_interval)
        self.hass.async_create_task(self.async_request_refresh())
        _LOGGER.info("Polling resumed for %s", self.name)


type ZTEConfigEntry = ConfigEntry[ZTEDataUpdateCoordinator]
