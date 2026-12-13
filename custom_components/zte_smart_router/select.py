"""Select platform for the ZTE router LED indicator."""
from __future__ import annotations

import asyncio
import time
from typing import Any

from homeassistant.components.select import SelectEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN
from .coordinator import ZTEDataUpdateCoordinator
from .entity import ZTEEntity, dig
from .zte_client import ZTECommandError

# Web UI radio values -> stable option ids used as HA select options.
MODE_TO_OPTION = {"0": "off", "1": "on", "2": "timer"}
OPTION_TO_MODE = {value: int(key) for key, value in MODE_TO_OPTION.items()}
OPTIONS = ["on", "off", "timer"]


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator: ZTEDataUpdateCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([ZTELedSelect(coordinator)])


class ZTELedSelect(ZTEEntity, SelectEntity):
    """Three-state LED indicator: on / off / scheduled."""

    _attr_icon = "mdi:led-on"
    _attr_translation_key = "led_mode"
    _attr_options = OPTIONS

    def __init__(self, coordinator: ZTEDataUpdateCoordinator) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{self._attr_unique_id_base}_led_mode"
        self._optimistic: str | None = None
        self._optimistic_deadline = 0.0

    @property
    def suggested_object_id(self) -> str | None:
        """Stable, language independent entity_id (select.led_mode)."""
        return "led_mode"

    @property
    def current_option(self) -> str | None:
        if self._optimistic is not None:
            if time.monotonic() < self._optimistic_deadline:
                return self._optimistic
            self._optimistic = None
        mode = str(dig(self.coordinator.data, "led", "mode", default="") or "")
        return MODE_TO_OPTION.get(mode)

    async def async_select_option(self, option: str) -> None:
        if option not in OPTION_TO_MODE:
            raise HomeAssistantError(f"Invalid LED mode: {option}")
        # optimistic so the UI responds instantly, like the WiFi switches
        self._optimistic = option
        self._optimistic_deadline = time.monotonic() + 15
        self.async_write_ha_state()
        try:
            async with self.coordinator.apply_lock:
                await self.hass.async_add_executor_job(
                    self.coordinator.client.set_led_schedule, OPTION_TO_MODE[option]
                )
        except Exception as err:
            self._optimistic = None
            self.async_write_ha_state()
            raise HomeAssistantError(str(err)) from err
        await self.coordinator.async_request_refresh()

    @callback
    def _handle_coordinator_update(self) -> None:
        # once real data arrives, drop the optimistic value early
        self._optimistic = None
        self.async_write_ha_state()
