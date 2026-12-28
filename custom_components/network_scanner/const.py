"""Constants for the Network Scanner integration."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import timedelta
from typing import Any, Final

DOMAIN: Final = "network_scanner"

# Config entry data
CONF_IP_RANGE: Final = "ip_range"

# Config entry options
CONF_DEVICES: Final = "devices"
CONF_SCAN_INTERVAL: Final = "scan_interval"
CONF_EXTRA_ARGUMENTS: Final = "extra_arguments"
# Phones (mobile_app device IDs) that get new-device alerts. Absent means none.
CONF_NOTIFY_DEVICES: Final = "notify_devices"
# Devices to hide everywhere: one MAC per line. Known devices win.
CONF_IGNORED_DEVICES: Final = "ignored_devices"
# Alert the phones when a device is back after at least this long (seconds).
CONF_BACK_ALERT_AFTER: Final = "back_alert_after"
DEFAULT_BACK_ALERT_AFTER: Final = 0  # off
MAX_BACK_ALERT_AFTER: Final = 2592000  # 30 days

# Whether each device in Known devices gets a device tracker.
CONF_TRACKERS: Final = "trackers"
DEFAULT_TRACKERS: Final = True

# Following Bluetooth devices over time. Until it's set, tracks_bluetooth in
# bluetooth_tracking.py decides. The lists
# are like the ones for the network, but separate.
CONF_BLUETOOTH_TRACKING: Final = "bluetooth_tracking"
# Whether tracking also keeps a log with the details of every address.
CONF_BLUETOOTH_LOG: Final = "bluetooth_log"
DEFAULT_BLUETOOTH_LOG: Final = True
CONF_BLUETOOTH_DEVICES: Final = "bluetooth_devices"
CONF_BLUETOOTH_IGNORED: Final = "bluetooth_ignored"
# The kinds of devices that get a sensor with how many there are.
CONF_BLUETOOTH_KINDS: Final = "bluetooth_kinds"

DEFAULT_IP_RANGE: Final = "192.168.1.0/24"
DEFAULT_SCAN_INTERVAL: Final = 900  # seconds (15 minutes)
MIN_SCAN_INTERVAL: Final = 60
MAX_SCAN_INTERVAL: Final = 86400

# How long a device can go unseen before it counts as inactive (seconds).
CONF_INACTIVE_AFTER: Final = "inactive_after"
DEFAULT_INACTIVE_AFTER: Final = 1800
MIN_INACTIVE_AFTER: Final = 300
MAX_INACTIVE_AFTER: Final = 86400


def inactive_after_seconds(options: Mapping[str, Any]) -> int:
    """Return the grace period in seconds, as chosen or by default.

    Without a chosen value it's 30 minutes, but at least two scan intervals,
    so a device that misses one scan stays active however long the interval.
    """
    if CONF_INACTIVE_AFTER in options:
        return int(options[CONF_INACTIVE_AFTER])
    scan_interval = int(options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL))
    return min(max(DEFAULT_INACTIVE_AFTER, 2 * scan_interval), MAX_INACTIVE_AFTER)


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

# Name for Home Assistant's own machine, unless it's in Known devices.
OWN_DEVICE_NAME: Final = "Home Assistant"
UNKNOWN_DEVICE: Final = "Unknown Device"
UNKNOWN_VENDOR: Final = "Unknown"

ATTR_DEVICES: Final = "devices"
ATTR_ENTRIES: Final = "entries"
ATTR_KINDS: Final = "kinds"

# Fired the first time an entry sees a device that isn't in Known devices.
EVENT_NEW_DEVICE: Final = "network_scanner_new_device"
# Fired when a device that was inactive is found again, and when one leaves.
EVENT_DEVICE_BACK: Final = "network_scanner_device_back"
EVENT_DEVICE_LEFT: Final = "network_scanner_device_left"

# The name_device action.
SERVICE_NAME_DEVICE: Final = "name_device"
SERVICE_IGNORE_DEVICE: Final = "ignore_device"
ATTR_CONFIG_ENTRY_ID: Final = "config_entry_id"
ATTR_MAC: Final = "mac"
ATTR_NAME: Final = "name"

ISSUE_MISSING_MAC: Final = "missing_mac_addresses"

# Memory of the devices each entry has seen.
STORAGE_VERSION: Final = 1
STORAGE_SAVE_DELAY: Final = 30  # seconds
# Most unknown devices offered on the "Name a new device" screen.
MAX_NAMEABLE_DEVICES: Final = 50
# Activity entries kept, newest first.
MAX_ACTIVITY: Final = 50
# How far back each device's online history goes.
UPTIME_WINDOW: Final = timedelta(hours=24)
