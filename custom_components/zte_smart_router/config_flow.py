"""Config flow for ZTE Router."""
from __future__ import annotations

import logging
from typing import Any

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.const import CONF_HOST, CONF_PASSWORD, CONF_USERNAME
from homeassistant.core import callback
from homeassistant.data_entry_flow import FlowResult

from .const import (
    CONF_FULL_INTERVAL,
    CONF_NAME,
    CONF_SCAN_INTERVAL,
    DEFAULT_FULL_INTERVAL,
    DEFAULT_HOST,
    DEFAULT_PASSWORD,
    DEFAULT_SCAN_INTERVAL,
    DEFAULT_USERNAME,
    DOMAIN,
    MAX_SCAN_INTERVAL,
    MIN_SCAN_INTERVAL,
)
from .zte_client import ZTEAuthError, ZTEConnectionError, ZTERouterClient

_LOGGER = logging.getLogger(__name__)

STEP_USER_DATA_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_HOST, default=DEFAULT_HOST): str,
        vol.Required(CONF_USERNAME, default=DEFAULT_USERNAME): str,
        vol.Required(CONF_PASSWORD, default=DEFAULT_PASSWORD): str,
        vol.Optional(CONF_NAME, default=""): str,
    }
)


def _default_title(model: str, host: str) -> str:
    """Auto-generated entry title used when the user left the name empty."""
    return f"{model} ({host})"


async def validate_input(hass, data):
    """Validate credentials by performing a login."""
    client = None
    try:
        client = ZTERouterClient(
            host=data[CONF_HOST],
            username=data[CONF_USERNAME],
            password=data[CONF_PASSWORD],
        )
        info = await hass.async_add_executor_job(client.get_device_info)
    finally:
        if client is not None:
            await hass.async_add_executor_job(client.close)
    return {
        "serial_number": info.get("serial_number") or data[CONF_HOST],
        "model": info.get("model") or "ZTE Router",
    }


class ZTERouterConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a config flow for ZTE Router."""

    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> FlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            try:
                info = await validate_input(self.hass, user_input)
            except ZTEAuthError:
                errors["base"] = "invalid_auth"
            except ZTEConnectionError:
                errors["base"] = "cannot_connect"
            except Exception:  # noqa: BLE001
                _LOGGER.exception("Unexpected exception in config flow")
                errors["base"] = "unknown"
            else:
                await self.async_set_unique_id(info["serial_number"])
                self._abort_if_unique_id_configured()
                custom_name = (user_input.get(CONF_NAME) or "").strip()
                return self.async_create_entry(
                    title=custom_name
                    or _default_title(info["model"], user_input[CONF_HOST]),
                    data=user_input,
                )

        return self.async_show_form(
            step_id="user",
            data_schema=STEP_USER_DATA_SCHEMA,
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return ZTEOptionsFlowHandler()

    async def async_step_reauth(self, entry_data: dict[str, Any]) -> FlowResult:
        """Start a reauth flow after credentials stopped working."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Confirm credentials and update the config entry."""
        errors: dict[str, str] = {}
        reauth_entry = self._get_reauth_entry()
        if user_input is not None:
            data = {**reauth_entry.data, **user_input}
            try:
                await validate_input(self.hass, data)
            except ZTEAuthError:
                errors["base"] = "invalid_auth"
            except ZTEConnectionError:
                errors["base"] = "cannot_connect"
            except Exception:  # noqa: BLE001
                _LOGGER.exception("Unexpected exception in reauth flow")
                errors["base"] = "unknown"
            else:
                self.hass.config_entries.async_update_entry(reauth_entry, data=data)
                await self.hass.config_entries.async_reload(reauth_entry.entry_id)
                return self.async_abort(reason="reauth_successful")

        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONF_USERNAME,
                        default=reauth_entry.data.get(CONF_USERNAME, DEFAULT_USERNAME),
                    ): str,
                    vol.Required(CONF_PASSWORD): str,
                }
            ),
            errors=errors,
            description_placeholders={"host": reauth_entry.data[CONF_HOST]},
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Update host/credentials in place, e.g. after an IP rotation.

        Renaming lives in the kebab menu only: this flow has no name field
        and never overwrites a user-chosen (or intentionally cleared) entry
        name. The only title it may write is refreshing the auto-generated
        default ``model (host)`` when the host changes, so a stale IP does
        not linger in the entry list.
        """
        errors: dict[str, str] = {}
        entry = self._get_reconfigure_entry()
        if user_input is not None:
            # Drop the legacy name key so no stale name can resurface later.
            data = {k: v for k, v in entry.data.items() if k != CONF_NAME}
            data[CONF_HOST] = user_input[CONF_HOST].strip()
            data[CONF_USERNAME] = user_input[CONF_USERNAME].strip()
            data[CONF_PASSWORD] = user_input[CONF_PASSWORD]
            try:
                info = await validate_input(self.hass, data)
            except ZTEAuthError:
                errors["base"] = "invalid_auth"
            except ZTEConnectionError:
                errors["base"] = "cannot_connect"
            except Exception:  # noqa: BLE001
                _LOGGER.exception("Unexpected exception in reconfigure flow")
                errors["base"] = "unknown"
            else:
                expected = entry.unique_id
                # Only enforce the identity check when the entry was really
                # keyed by a serial number. Very old entries may be keyed by
                # the old host, in which case a rotation cannot be verified.
                if (
                    expected
                    and expected != entry.data.get(CONF_HOST)
                    and info["serial_number"] != expected
                ):
                    errors["base"] = "wrong_device"
                else:
                    old_host = entry.data.get(CONF_HOST)
                    new_title: str | None = None
                    # Refresh the auto-generated default only; a custom or
                    # cleared title is never touched.
                    if (
                        old_host
                        and entry.title == _default_title(info["model"], old_host)
                    ):
                        new_title = _default_title(info["model"], data[CONF_HOST])
                    self.hass.config_entries.async_update_entry(
                        entry,
                        data=data,
                        **({"title": new_title} if new_title else {}),
                    )
                    await self.hass.config_entries.async_reload(entry.entry_id)
                    return self.async_abort(reason="reconfigure_successful")

        return self.async_show_form(
            step_id="reconfigure",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONF_HOST, default=entry.data.get(CONF_HOST, DEFAULT_HOST)
                    ): str,
                    vol.Required(
                        CONF_USERNAME,
                        default=entry.data.get(CONF_USERNAME, DEFAULT_USERNAME),
                    ): str,
                    vol.Required(
                        CONF_PASSWORD,
                        default=entry.data.get(CONF_PASSWORD, DEFAULT_PASSWORD),
                    ): str,
                }
            ),
            errors=errors,
            description_placeholders={"host": entry.data.get(CONF_HOST, "")},
        )


class ZTEOptionsFlowHandler(config_entries.OptionsFlow):
    """Handle options: device name, refresh speed."""

    async def async_step_init(self, user_input=None) -> FlowResult:
        if user_input is not None:
            return self.async_create_entry(title="", data=user_input)
        entry = self.config_entry
        current_interval = entry.options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)
        current_full = entry.options.get(CONF_FULL_INTERVAL, DEFAULT_FULL_INTERVAL)
        current_name = entry.options.get(CONF_NAME, "")
        schema = vol.Schema(
            {
                vol.Optional(CONF_NAME, default=current_name): str,
                vol.Required(CONF_SCAN_INTERVAL, default=current_interval): vol.All(
                    vol.Coerce(int), vol.Range(min=MIN_SCAN_INTERVAL, max=MAX_SCAN_INTERVAL)
                ),
                vol.Required(CONF_FULL_INTERVAL, default=current_full): vol.All(
                    vol.Coerce(int), vol.Range(min=10, max=MAX_SCAN_INTERVAL)
                ),
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema)
