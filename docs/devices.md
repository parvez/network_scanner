# Devices, services and presence

What Network Scanner knows about each device, and the entities it adds.

## Entities

| Entity | Description |
|---|---|
| `sensor.network_scanner_devices` | Number of [active devices](#active-and-inactive-devices). The `devices` attribute lists each one with [these fields](#device-fields). |
| `sensor.network_scanner_inactive_devices` | Number of named devices that are [inactive](#active-and-inactive-devices). Its `devices` attribute lists them with the same fields, most recently seen first. |
| `sensor.network_scanner_last_activity` | When something last happened, with recent [activity](#activity) in its `entries` attribute. |
| `sensor.network_scanner_bluetooth_…` | From [Bluetooth tracking](bluetooth.md), if Home Assistant has Bluetooth. |
| `sensor.network_scanner_last_scan` | When the last successful scan finished (diagnostic). |
| `button.network_scanner_scan_now` | Starts a scan immediately. Use the `button.press` action to scan from an automation. |
| `device_tracker.<name>` | One per device in **Known devices**, unless **Create presence trackers** is off: `home` while it's active, `not_home` otherwise. See [Presence entities](#presence-entities). |

Only devices whose MAC address nmap can see are counted; that usually excludes the machine Home Assistant runs on.

The `devices` and `entries` attributes aren't saved to the history database, because on larger networks they exceed the 16 KB Home Assistant stores per state. Dashboards and templates still see them.

## Active and inactive devices

Network Scanner remembers when it last saw each device, and splits devices into two lists:

- **Active** (`sensor.network_scanner_devices`): devices found by the latest scan, plus devices seen within the last **Mark inactive after** seconds (1,800, or 30 minutes, by default, or twice the scan interval if that's longer). That grace period keeps a phone whose Wi-Fi is asleep from dropping out every time it skips a scan.
- **Inactive** (`sensor.network_scanner_inactive_devices`): devices in **Known devices** that aren't active. Unknown devices never appear here; they just leave the active list, so visitors' phones don't pile up.

Ignored devices are in neither list. See [Ignoring devices](configuration.md#ignoring-devices).

Home Assistant's own machine is in the active list too, named **Home Assistant** unless you give its MAC address a name in **Known devices**. nmap never reports a MAC address for the machine it runs on, so Network Scanner reads it from the network interface instead. It doesn't trigger a new-device alert and isn't offered under **Name a new device**. This needs Home Assistant to run on Linux and see the real network interface, as with Home Assistant OS, Supervised, or Docker with host networking. In Docker on a Mac or Windows PC, or with Home Assistant Core on macOS, it isn't listed.

### Device fields

Every device in both lists has:

- `ip`, `mac`, `name`, `type`, `vendor`, `hostname`: as in every version. `name` and `type` come from **Known devices**; others show as `Unknown Device`, and Home Assistant's own machine as `Home Assistant` with an empty type.
- `status`: `active` or `inactive`.
- `last_seen`: when a scan last found it, as an ISO 8601 time to the second. For devices the latest scan found, it's exactly the state of `sensor.network_scanner_last_scan`, so a template can tell them apart from devices kept active by the grace period. In the inactive list, the IP address, vendor and hostname are the last ones seen. A named device that has never been seen has `last_seen: null` and empty address fields.
- `online_since`: for active devices, when the device last came online, to the second. Skipping scans doesn't restart it as long as the device stays in the active list; becoming inactive does. It survives Home Assistant restarts shorter than **Mark inactive after**. It's `null` for inactive devices. After updating to 3.1 it starts from the first scan after the update, so a device kept active by the grace period can show `null` until it's found again.
- `first_seen`: when Network Scanner first found it, to the second. Cards use it for a NEW badge.
- `in_latest_scan`: `true` if the latest scan found it. `false` for a device kept active by the grace period, and for inactive devices.
- `response_time`: how long the device took to answer the latest scan, in milliseconds, as nmap measured it. `null` if the latest scan didn't find it or nmap didn't report a time.
- `manufacturer`, `model`, `ha_name`, `kind`: from the Home Assistant device that has the same MAC address, added by any integration (Shelly, Cast, a router integration and so on). `ha_name` is its name in Home Assistant. `kind` is worked out from its entities: Camera, Media player, Thermostat, Vacuum, Lock, Alarm, Cover, Fan, Light, Switch or Sensor. All `null` when Home Assistant has no device with that MAC address.
- `services`: what the device announces on the network, or an empty list. See [Services](#services).
- `online_periods`: when the device was active during the last 24 hours, as a list of `[start, end]` times, oldest first. An active device's last period ends at the latest scan.
- `uptime`: the percentage of the last 24 hours the device was active, to one decimal. It counts from when the device was first seen, or from updating to 3.2, if that was less than 24 hours ago. `null` for a named device that has never been seen.

Naming a device from a phone alert or with the `network_scanner.name_device` action moves it between the lists straight away. Naming it under **Configure** (**Name a new device** or **Settings**) takes effect once the scan that saving starts has finished. If a scan fails, both sensors are unavailable until the next successful scan.

## Services

Many devices announce what they offer with mDNS, also known as Bonjour, Zeroconf or Avahi: a TV announces AirPlay, a printer announces printing. During each scan, Network Scanner listens for these and adds them to the device with the same IP address. There's nothing to set up, and it uses Home Assistant's own Zeroconf, so no other program is needed.

Each device's `services` field is a list, sorted by label. Every service has:

| Field | Example |
|---|---|
| `type` | `_zwave-js-server._tcp` |
| `label` | `Z-Wave JS server`; a type without a known label shows its own name, such as `something-new` |
| `name` | `1234567890` |
| `host` | `1234567890.local` |
| `addresses` | `["192.168.1.15"]`, IPv4 first, then IPv6 |
| `port` | `8092` |
| `details` | everything else the device shares (its TXT record), such as `serverVersion: 3.13.0`. Values that aren't text are shown as hex. |

See [Services cards](custom-cards.md#services-cards) for a card that shows them.

- Only devices that announce themselves have services. Many phones and simple smart plugs don't.
- Announcements usually don't cross VLANs, unless your router repeats them (often called mDNS repeater or reflector). Docker needs host networking.
- Listening takes at least 6 seconds and runs alongside nmap, so a scan of a small network takes a little longer than before.
- A service that a scan doesn't hear stays listed for **Mark inactive after** seconds, since devices don't always answer.
- `details` can include IDs that identify a device. They're removed from the diagnostics download, but check before you share a screenshot.
- If listening fails, the scan carries on without services.

## Presence entities

Each device in **Known devices** gets a device tracker, such as `device_tracker.brother_printer`. It's `home` while the device is in the active list, grace period included, and `not_home` once it's inactive. Its attributes have the device's IP address, MAC address and hostname.

- Add it to a person under **Settings > People**, or use it in automations like "when Ana's phone leaves".
- Home Assistant's **History** and **Logbook** show when each one came and went.
- Where a tracker shows up depends on your Home Assistant version:
  - **2026.12 and later:** each tracker has its own device under Network Scanner, with the tracker's name.
  - **2026.8 to 2026.11:** a tracker gets its own device under Network Scanner, with the tracker's name, if another integration already added a device with the same MAC address (a Shelly plug, a TV). Otherwise it has no device.
  - If you've renamed a tracker's device yourself, your name is kept, and Home Assistant shows it before the tracker's name. Home Assistant 2026.8 can also have copied a name you gave the other integration's device. To go back to just the tracker's name, open the device, tap ✏️ and clear its name.
  - **Before 2026.8:** if another integration already added a device with the same MAC address, Network Scanner's tracker is added to that device, next to the other integration's entities, and the device then also lists Network Scanner.
- Naming a device adds its tracker straight away. Removing a device from **Known devices** in **Settings** removes its tracker, and the tracker's own Network Scanner device if it has one. Before Home Assistant 2026.8, it takes Network Scanner off the other integration's device instead.
- Until the first scan after a restart finishes, a tracker is:
  - `home` if its device was seen within **Mark inactive after**;
  - `not_home` if it was already away at the last scan before the restart, or has never been seen;
  - unavailable if it was home then but the restart took longer than **Mark inactive after**, so nobody shows as away just because Home Assistant was off for a while.

  If a scan fails, the trackers are unavailable until the next successful scan.

Unknown devices don't get a tracker. Name them to track them. With **Create presence trackers** off, no device gets one.

### Devices another integration already tracks

Network Scanner adds its own tracker even when another integration, such as a router integration, already tracks the same device. They are separate entities, and Network Scanner's follows its own lists, including the **Mark inactive after** grace period. If the other integration's tracker already has the name, Network Scanner's gets `_2` added to its entity ID, for example `device_tracker.brother_printer_2`.

If you don't need Network Scanner's trackers, turn off **Configure > Settings > Create presence trackers**. That removes them all and takes them off any people. The device lists, alerts and events keep working. To keep only some, disable the others from each entity's settings instead.

## Activity

`sensor.network_scanner_last_activity` shows when something last happened. Its `entries` attribute lists the newest 50 things, newest first, kept across restarts:

| Field | Example |
|---|---|
| `time` | `2026-12-10T08:15:02+00:00` |
| `event` | `new` (first time seen), `back` or `left` |
| `mac`, `ip` | the device's MAC address, and its IP address then |
| `name`, `type`, `vendor`, `hostname` | as the device is named now |
| `away` | seconds it was gone, for `back`; otherwise `null` |

The same three events also appear in Home Assistant's **Logbook**, for example *Living room TV is back after 3 days (192.168.1.20)*. Entries of devices you ignore are left out.
