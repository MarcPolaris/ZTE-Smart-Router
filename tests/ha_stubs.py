"""Minimal Home Assistant stubs for pure-logic unit tests.

The integration imports HA symbols for base classes and annotations. These
stubs let us import and exercise our own logic (coordinator merge/staleness,
serial verification, mesh-role detection) without installing the full HA
runtime. They are test-only and never shipped with the integration.
"""
from __future__ import annotations

import dataclasses
import sys
import types
from pathlib import Path
from typing import Generic, TypeVar

ROOT = str(Path(__file__).resolve().parents[1])
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

T = TypeVar("T")


class _AnyAttr:
    """Stand-in for enums/constants accessed as attributes."""

    def __getattr__(self, name: str) -> _AnyAttr:
        return self


def _module(name: str, package: bool = False, **attrs: object) -> types.ModuleType:
    mod = types.ModuleType(name)
    if package:
        mod.__path__ = []
    for key, value in attrs.items():
        setattr(mod, key, value)
    sys.modules[name] = mod
    return mod


def _error(name: str) -> type[Exception]:
    return type(name, (Exception,), {})


def install() -> None:
    """Register stub modules once per test process."""
    if "homeassistant" in sys.modules:
        return

    class _ConfigEntry(Generic[T]):
        pass

    class _DataUpdateCoordinator(Generic[T]):
        def __init__(self, *args: object, **kwargs: object) -> None:
            self.config_entry = None

    class _CoordinatorEntity(Generic[T]):
        def __init__(self, coordinator: T) -> None:
            self.coordinator = coordinator

    class _ConfigFlow:
        def __init_subclass__(cls, **kwargs: object) -> None:
            pass

    class _OptionsFlow:
        pass

    @dataclasses.dataclass(frozen=True)
    class _EntityDescription:
        key: str = ""
        translation_key: str | None = None
        icon: str | None = None
        entity_category: object = None

    any_attr = _AnyAttr()
    _module("homeassistant", package=True)
    _module(
        "homeassistant.config_entries",
        ConfigEntry=_ConfigEntry,
        ConfigFlow=_ConfigFlow,
        OptionsFlow=_OptionsFlow,
    )

    const = _module("homeassistant.const")
    for key in (
        "CONF_HOST",
        "CONF_PASSWORD",
        "CONF_USERNAME",
        "Platform",
        "EntityCategory",
        "UnitOfDataRate",
        "UnitOfInformation",
    ):
        setattr(const, key, any_attr)

    _module("homeassistant.core", HomeAssistant=object, callback=lambda fn: fn)
    _module(
        "homeassistant.exceptions",
        ConfigEntryAuthFailed=_error("ConfigEntryAuthFailed"),
        ConfigEntryNotReady=_error("ConfigEntryNotReady"),
        HomeAssistantError=_error("HomeAssistantError"),
    )
    _module("homeassistant.data_entry_flow", FlowResult=object)
    _module("homeassistant.helpers", package=True)
    _module("homeassistant.helpers.entity_registry", async_get=lambda hass: None)
    _module(
        "homeassistant.helpers.device_registry",
        DeviceInfo=dict,
        async_get=lambda hass: None,
        async_get_device_id_by_identifier=lambda *a, **kw: "",
    )
    _module(
        "homeassistant.helpers.update_coordinator",
        DataUpdateCoordinator=_DataUpdateCoordinator,
        UpdateFailed=_error("UpdateFailed"),
        CoordinatorEntity=_CoordinatorEntity,
    )
    _module("homeassistant.helpers.entity_platform", AddEntitiesCallback=object)
    _module("homeassistant.components", package=True)
    _module("homeassistant.components.device_tracker", ScannerEntity=object)
    _module(
        "homeassistant.components.switch",
        SwitchEntity=object,
        SwitchEntityDescription=_EntityDescription,
    )
    _module(
        "homeassistant.components.sensor",
        SensorDeviceClass=any_attr,
        SensorEntity=object,
        SensorEntityDescription=_EntityDescription,
        SensorStateClass=any_attr,
    )
    _module(
        "homeassistant.components.button",
        ButtonDeviceClass=any_attr,
        ButtonEntity=object,
        ButtonEntityDescription=_EntityDescription,
    )

    vol = types.ModuleType("voluptuous")
    vol.Schema = lambda schema: schema
    vol.Required = lambda key, default=None: key
    vol.Optional = lambda key, default=None: key
    vol.All = lambda *validators: validators
    vol.Coerce = lambda typ: typ
    vol.Range = lambda min=None, max=None: (min, max)
    sys.modules["voluptuous"] = vol
