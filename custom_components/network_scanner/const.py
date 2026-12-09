"""Constants for the Network Scanner integration."""

from __future__ import annotations

from typing import Final

DOMAIN: Final = "network_scanner"

# Config entry data
CONF_IP_RANGE: Final = "ip_range"

# Config entry options
CONF_DEVICES: Final = "devices"
CONF_SCAN_INTERVAL: Final = "scan_interval"
CONF_EXTRA_ARGUMENTS: Final = "extra_arguments"
# Phones (mobile_app device IDs) that get new-device alerts. Absent means none.
CONF_NOTIFY_DEVICES: Final = "notify_devices"

DEFAULT_IP_RANGE: Final = "192.168.1.0/24"
DEFAULT_SCAN_INTERVAL: Final = 900  # seconds (15 minutes)
MIN_SCAN_INTERVAL: Final = 60
MAX_SCAN_INTERVAL: Final = 86400

# How long a device can go unseen before it counts as inactive (seconds).
CONF_INACTIVE_AFTER: Final = "inactive_after"
DEFAULT_INACTIVE_AFTER: Final = 1800
MIN_INACTIVE_AFTER: Final = 300
MAX_INACTIVE_AFTER: Final = 86400

# The ``status`` of a device in the device lists.
STATUS_ACTIVE: Final = "active"
STATUS_INACTIVE: Final = "inactive"

DEFAULT_OPTIONS: Final = {
    CONF_DEVICES: "",
    CONF_SCAN_INTERVAL: DEFAULT_SCAN_INTERVAL,
    CONF_EXTRA_ARGUMENTS: "",
}

# Largest number of addresses a single entry may scan (a /16).
MAX_ADDRESSES: Final = 65536

# Hard limit for a single nmap run, so a hung scan can't block updates forever.
SCAN_TIMEOUT: Final = 600

UNKNOWN_DEVICE: Final = "Unknown Device"
UNKNOWN_VENDOR: Final = "Unknown"

ATTR_DEVICES: Final = "devices"

# Fired the first time an entry sees a device that isn't in Known devices.
EVENT_NEW_DEVICE: Final = "network_scanner_new_device"

# The name_device action.
SERVICE_NAME_DEVICE: Final = "name_device"
ATTR_CONFIG_ENTRY_ID: Final = "config_entry_id"
ATTR_MAC: Final = "mac"
ATTR_NAME: Final = "name"

ISSUE_MISSING_MAC: Final = "missing_mac_addresses"

# Memory of the devices each entry has seen.
STORAGE_VERSION: Final = 1
STORAGE_SAVE_DELAY: Final = 30  # seconds
# Most unknown devices offered on the "Name a new device" screen.
MAX_NAMEABLE_DEVICES: Final = 50
