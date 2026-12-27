"""The ZTE Router integration."""
from __future__ import annotations

import logging

from homeassistant.const import CONF_HOST, CONF_PASSWORD, CONF_USERNAME, Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed, ConfigEntryNotReady

from .client_guard import GuardedZTEClient
from .coordinator import ZTEConfigEntry, ZTEDataUpdateCoordinator
from .entity import async_register_main_device
from .zte_client import ZTEAuthError, ZTEConnectionError, ZTECredentialsError

_LOGGER = logging.getLogger(__name__)

PLATFORMS = [
    Platform.BUTTON,
    Platform.DEVICE_TRACKER,
    Platform.SENSOR,
    Platform.SWITCH,
]


async def async_setup_entry(hass: HomeAssistant, entry: ZTEConfigEntry) -> bool:
    """Set up ZTE Router from a config entry."""
    # GuardedZTEClient 在 ZTERouterClient 上加了一层「重登限速」：路由器只有
    # 一个管理会话，每次登录都会把网页/App 顶下线，会话飘时不能每轮都抢。
    client = GuardedZTEClient(
        host=entry.data[CONF_HOST],
        username=entry.data[CONF_USERNAME],
        password=entry.data[CONF_PASSWORD],
    )
    try:
        await hass.async_add_executor_job(client.login)
    except ZTECredentialsError as err:
        # trigger the reauth flow instead of endless retry with bad credentials
        raise ConfigEntryAuthFailed(err) from err
    except (ZTEAuthError, ZTEConnectionError) as err:
        # transient session/preemption issue: retry setup instead of asking
        # the user to re-enter a password that has not changed
        raise ConfigEntryNotReady(err) from err

    coordinator = ZTEDataUpdateCoordinator(hass, entry, client)
    await coordinator.async_config_entry_first_refresh()

    entry.runtime_data = coordinator
    # the router device must exist before child devices can point at it
    async_register_main_device(hass, entry, coordinator)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(async_reload_entry))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ZTEConfigEntry) -> bool:
    """Unload a config entry."""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        coordinator = entry.runtime_data
        await hass.async_add_executor_job(coordinator.client.close)
        entry.runtime_data = None
    return unload_ok


async def async_reload_entry(hass: HomeAssistant, entry: ZTEConfigEntry) -> None:
    """Reload the config entry when options change."""
    await hass.config_entries.async_reload(entry.entry_id)


async def async_remove_config_entry_device(
    hass: HomeAssistant, entry: ZTEConfigEntry, device_entry
) -> bool:
    """Allow removing stale device registry entries from the UI."""
    return True
