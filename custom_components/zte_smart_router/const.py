"""Constants for the ZTE Router integration."""
from __future__ import annotations

DOMAIN = "zte_smart_router"
MANUFACTURER = "ZTE"

CONF_HOST = "host"
CONF_USERNAME = "username"
CONF_PASSWORD = "password"
CONF_NAME = "name"

DEFAULT_HOST = "192.168.2.1"
DEFAULT_USERNAME = "admin"
DEFAULT_PASSWORD = "admin"

CONF_SCAN_INTERVAL = "scan_interval"
CONF_FULL_INTERVAL = "full_interval"
# Fast endpoints (WAN status, main/guest WiFi, live summary) are polled at
# this interval. The router only allows one admin session, so every poll
# competes with the web UI and the mobile app; slow-changing endpoints live
# on the full interval instead (see DEFAULT_FULL_INTERVAL).
DEFAULT_SCAN_INTERVAL = 5
MIN_SCAN_INTERVAL = 3
MAX_SCAN_INTERVAL = 600

# The slow endpoints (device info, LED/auto-restart, LAN device list, mesh
# topology) are refreshed on their own interval (seconds), configurable.
DEFAULT_FULL_INTERVAL = 30

# coordinator data keys
KEY_DEVICE = "device"
KEY_LAN_DEVICES = "lan_devices"
KEY_TOPOLOGY = "topology"
KEY_MUMIMO = "mumimo"
