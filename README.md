# Home Assistant Network Scanner Integration

Network Scanner finds the devices on your local network with an nmap ping scan. It counts them, lists each one with its IP address, MAC address, vendor and hostname, and gives the devices you know a friendly name.

![Example dashboard: counts of active and inactive devices, the last scan, and each device's status, response time and 24-hour uptime](https://raw.githubusercontent.com/parvez/network_scanner/main/docs/images/dashboard-example.png)

*An example dashboard made from Network Scanner's sensors. Names and addresses are hidden.*

> **Upgrading from 1.x?** Version 2.0 is configured entirely in the Home Assistant UI; `configuration.yaml` is no longer read. Your existing IP range and MAC mappings are moved over automatically, and `sensor.network_scanner` keeps its entity ID. **Don't add the integration again**: just delete the `network_scanner:` block from `configuration.yaml` and restart. See [Upgrading to 2.0](#upgrading-to-20).

## Features

- Scans one or more IPv4 ranges, in the background, as soon as Home Assistant starts, then on a schedule (every 15 minutes by default).
- A **Scan now** button for an immediate scan.
- A device list that names devices by MAC address.
- **New in 3.7:** three [dashboard cards](#dashboard-cards) included, ready to add with no other downloads.
- **New in 3.6:** the services each device announces, such as AirPlay, HomeKit, printing or Z-Wave JS, with their names, ports and details. See [Services](#services).
- **New in 3.5:** up-to-date vendor names when macwho is installed. See [Vendor names from macwho](#vendor-names-from-macwho).
- **New in 3.4:** delete single unknown devices Network Scanner remembers. See [Forgetting devices](#forgetting-devices).
- **New in 3.3:** a setting to turn off the device trackers, for when another integration, such as your router's, already tracks your devices. See [Presence entities](#presence-entities).
- **New in 3.2:**
  - A [presence entity](#presence-entities) for each named device: home or away, ready for people and automations.
  - Events, and optional phone alerts, when a device [comes back or leaves](#back-and-left-events).
  - A [Last activity](#activity) sensor and Logbook entries for new, returning and departed devices.
  - An [ignore list](#ignoring-devices) for visitors' phones and anything else you don't want to hear about.
  - For every device: first seen, response time, 24-hour uptime, and brand, model and kind from the Home Assistant device with the same MAC address. See [Active and inactive devices](#active-and-inactive-devices).
- **New in 3.1:** how long each active device has been online (`online_since`).
- **New in 3.0:** separate lists of active and inactive devices, with when each was last seen. See [Active and inactive devices](#active-and-inactive-devices).
- **New in 2.1:** an alert on your phone the first time an unknown device joins, which you can answer with a name. See [New device alerts](#new-device-alerts).
- Everything is set up and changed in the UI, with no restarts.
- A repair notice when nmap can't see MAC addresses, instead of silently showing 0 devices.
- Diagnostics download for bug reports, with names and MAC addresses removed.

## Requirements

- Home Assistant 2025.10 or later.
- The `nmap` program. Home Assistant OS and the official container image include it. nmap only reports MAC addresses when it runs as root on the same local network as the devices, which is the case on Home Assistant OS.
- Optional: [`macwho`](#vendor-names-from-macwho), for up-to-date vendor names.

## Vendor names from macwho

nmap's vendor list is only as new as your nmap. If [macwho](https://github.com/parvez/macwho) 0.2.0 or later is installed, Network Scanner uses its vendor names, and keeps nmap's for any device macwho can't name. Nothing changes without it.

It isn't included. Put it on the `PATH`, or in your Home Assistant configuration folder as `macwho`. On Home Assistant OS, run this in a terminal add-on:

```sh
cd /config
case $(uname -m) in x86_64) arch=amd64 ;; aarch64) arch=arm64 ;; *) arch=armv7 ;; esac
curl -fL -o macwho https://github.com/parvez/macwho/releases/latest/download/macwho-linux-$arch && chmod +x macwho
```

The next scan uses it; no restart is needed. macwho goes online once a day to get its list. The list is downloaded; your MAC addresses are not sent anywhere.

## Installation

### HACS

1. In Home Assistant, open **HACS**, search for **Network Scanner** and download it.
2. Restart Home Assistant.
3. Go to **Settings > Devices & services > Add integration** and choose **Network Scanner**.

### Manual

1. Copy `custom_components/network_scanner` into the `custom_components` folder of your Home Assistant configuration.
2. Restart Home Assistant.
3. Go to **Settings > Devices & services > Add integration** and choose **Network Scanner**.

## Configuration

### Adding a network

When you add the integration, enter:

- **IP range**: one or more IPv4 ranges separated by spaces, up to 65,536 addresses in total. For example `192.168.1.0/24`, `192.168.1.1-254`, or `10.100.1.0/24 10.1.1.0/24`. Your Home Assistant's own subnet is suggested.
- **Known devices** (optional): see below.

Add the integration again to scan another range separately. If the new range includes addresses another entry already scans, you're asked to confirm first, since those devices would be scanned twice and counted by both entries.

### Known devices

One device per line, as `MAC;name;type`. The type is optional, and lines starting with `#` are ignored. MAC addresses can be written with colons, dashes or no separators, in any case.

```plaintext
# Printers
bc:14:14:f1:81:1b;Brother Printer;Printer
B1-81-11-31-A1-B1;My iPhone;Phone
```

Devices that aren't in the list show as `Unknown Device`, except Home Assistant's own machine, which shows as `Home Assistant`.

### Changing settings

> **Where are the settings?** On the integration's page, not on the Network Scanner device page. Go to **Settings > Devices & services > Network Scanner** and choose **Configure** on the entry. From the device page, select **Network Scanner** in the **Service info** card to get to the integration's page.

**Configure** opens a menu:

- **Settings** changes the known devices, the [ignored devices](#ignoring-devices), the scan interval, **Mark inactive after**, extra nmap arguments, which phones get [new device alerts](#new-device-alerts), **Alert when back after**, and **Create presence trackers**. Saving applies the change and starts a new scan.
  - **Scan interval**: seconds between scans, from 60 to 86,400 (1 day). The default is 900 (15 minutes).
  - **Mark inactive after**: how many seconds a device can go unseen before it counts as [inactive](#active-and-inactive-devices), from 300 (5 minutes) to 86,400 (1 day). Until you set it, it's 1,800 (30 minutes) or twice the scan interval, whichever is longer. Keep it longer than the scan interval: at the scan interval or shorter, a device that misses a single scan shows as inactive.
  - **Alert when back after**: also alert the chosen phones when a device comes back after being away at least this many seconds, up to 2,592,000 (30 days). For example 86,400 for a day. 0, the default, turns these alerts off. See [Back and left events](#back-and-left-events).
  - **Create presence trackers**: on by default, giving each device in **Known devices** a [device tracker](#presence-entities). Turn it off if another integration, such as your router's, already tracks your devices. Turning it off removes Network Scanner's trackers and takes them off any people. The device lists, alerts and events keep working.
- **Name a new device** lists the unknown devices Network Scanner has seen, so you can name one without typing its MAC address.
- **Forget devices** deletes the unknown devices you pick from that list. See [Forgetting devices](#forgetting-devices).
- **Reconfigure** (in the ⋮ menu) changes the IP range.

Extra nmap arguments are added after `-sn` (ping scan), for example `-T4 --host-timeout 5s` to speed up scans of large ranges. Options that read or write files or run scripts aren't allowed.

## Entities

| Entity | Description |
|---|---|
| `sensor.network_scanner_devices` | Number of [active devices](#active-and-inactive-devices). The `devices` attribute lists each one with [these fields](#device-fields). |
| `sensor.network_scanner_inactive_devices` | Number of named devices that are [inactive](#active-and-inactive-devices). Its `devices` attribute lists them with the same fields, most recently seen first. |
| `sensor.network_scanner_last_activity` | When something last happened, with recent [activity](#activity) in its `entries` attribute. |
| `sensor.network_scanner_last_scan` | When the last successful scan finished (diagnostic). |
| `button.network_scanner_scan_now` | Starts a scan immediately. Use the `button.press` action to scan from an automation. |
| `device_tracker.<name>` | One per device in **Known devices**, unless **Create presence trackers** is off: `home` while it's active, `not_home` otherwise. See [Presence entities](#presence-entities). |

Only devices whose MAC address nmap can see are counted; that usually excludes the machine Home Assistant runs on.

The `devices` and `entries` attributes aren't saved to the history database, because on larger networks they exceed the 16 KB Home Assistant stores per state. Dashboards and templates still see them.

## Active and inactive devices

Network Scanner remembers when it last saw each device, and splits devices into two lists:

- **Active** (`sensor.network_scanner_devices`): devices found by the latest scan, plus devices seen within the last **Mark inactive after** seconds (1,800, or 30 minutes, by default, or twice the scan interval if that's longer). That grace period keeps a phone whose Wi-Fi is asleep from dropping out every time it skips a scan.
- **Inactive** (`sensor.network_scanner_inactive_devices`): devices in **Known devices** that aren't active. Unknown devices never appear here; they just leave the active list, so visitors' phones don't pile up.

Ignored devices are in neither list. See [Ignoring devices](#ignoring-devices).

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

See [Services cards](#services-cards) for a card that shows them.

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

## New device alerts

Network Scanner remembers every device it has seen, across restarts. The first time a device that isn't in **Known devices** joins your network, it can tell you.

Updating from 2.0 needs no changes. Alerts stay off until you pick a phone.

### Phone alerts

1. Install the Home Assistant app on your phone and sign in.
2. Go to **Settings > Devices & services > Network Scanner**, choose **Configure** on the entry, then **Settings** (see [Where are the settings?](#changing-settings)).
3. Pick your phones under **Send new-device alerts to** and submit.

Each phone then gets an alert like this the first time an unknown device appears:

> **New device on your network**
> Espressif Inc. · 192.168.1.47
> 24:0A:C4:12:34:56

If Home Assistant already has a device with that MAC address, its name comes first. The alert has two buttons (on iPhone, long-press the alert first):

- **Name it**: type a name and send it. The device is added to **Known devices** and shows with its name straight away.
- **Ignore**: the device is added to [Ignored devices](#ignoring-devices) and disappears from the lists.

Naming a device (from the alert, **Name a new device** or the `name_device` action) or ignoring it (from the alert or the `ignore_device` action) clears its alerts, both the new-device and the back alert, from every phone. Editing **Known devices** or **Ignored devices** by hand in **Settings** doesn't. Tapping the alert itself opens Network Scanner in Home Assistant.

The first scan after you install, or update from a version before 2.1, is remembered without alerts. Any unknown devices it finds are listed under **Name a new device**. A device that's away during that scan, such as a phone that's out or a laptop that's off, alerts once when it comes back.

### Naming devices in Home Assistant

**Configure > Name a new device**, on the integration's entry, lists the unknown devices Network Scanner has seen, most recent first, with their vendor, IP address, MAC address and when they were last seen. Pick one and type a name.

### The `network_scanner.name_device` action

Names a device from an automation, a script or a dashboard button. If the device is already in **Known devices**, it's renamed and keeps its type.

| Field | Description |
|---|---|
| `mac` | The device's MAC address, in any common notation. |
| `name` | The name to show. Can't contain `;` or line breaks. |
| `config_entry_id` | Optional. The Network Scanner entry to update. By default, every entry that has seen this device; with only one entry, that one. |

```yaml
action: network_scanner.name_device
data:
  mac: "24:0A:C4:12:34:56"
  name: Kitchen smart plug
```

### The `network_scanner_new_device` event

Fired once per device, the first time an entry sees it, if it isn't in **Known devices**. Use it to send alerts somewhere else, such as Telegram or Pushover.

| Field | Example |
|---|---|
| `config_entry_id` | `01JE…` |
| `entry_title` | `192.168.1.0/24` |
| `mac` | `24:0A:C4:12:34:56` |
| `ip` | `192.168.1.47` |
| `vendor` | `Espressif Inc.` |
| `hostname` | empty if the device doesn't report one |
| `manufacturer`, `model`, `ha_name` | from the Home Assistant device with the same MAC address, or `null` (added in 3.2) |

```yaml
triggers:
  - trigger: event
    event_type: network_scanner_new_device
actions:
  - action: notify.telegram
    data:
      message: >
        New device: {{ trigger.event.data.vendor }} {{ trigger.event.data.ip }}
        ({{ trigger.event.data.mac }})
```

### Back and left events

Network Scanner compares each scan with the previous one:

- **`network_scanner_device_back`** fires when a device that was inactive is found again. `away` is how many seconds it was gone, counted from when it was last seen.
- **`network_scanner_device_left`** fires when a device drops out of the active list, after **Mark inactive after**.

Both fire for every device, named or not, except [ignored](#ignoring-devices) ones. Their fields:

| Field | Example |
|---|---|
| `config_entry_id`, `entry_title`, `mac`, `ip`, `vendor`, `hostname` | as in the new-device event |
| `name`, `type` | `Living room TV`, `TV`; `Unknown Device` if it isn't named (`Home Assistant` for its own machine) |
| `manufacturer`, `model`, `ha_name` | from the Home Assistant device with the same MAC address, or `null` |
| `away` (back only) | `259200` |
| `last_seen` | when it was last seen before this event |
| `online_since` (left only) | when it had come online |

```yaml
triggers:
  - trigger: event
    event_type: network_scanner_device_left
    event_data:
      name: Brother Printer
actions:
  - action: notify.mobile_app_pixel_8
    data:
      message: The printer went offline
```

To get these on your phones without an automation, set **Configure > Settings > Alert when back after**. Phones picked for new-device alerts then get:

> **Back on your network**
> Living room TV, after 3 days
> Samsung · tv.lan · 192.168.1.20
> 8C:79:F5:12:34:56

To avoid bursts of events after Home Assistant or the network has been down:

- Comparing needs a previous scan since Home Assistant started, so the first scan after a restart, a reload or saving Settings fires neither event.
- A device last seen before that restart, reload or save isn't reported as back, since whether it was away meanwhile isn't known.
- Scans in which nmap sees no MAC addresses at all are skipped for comparing. Devices still drop to the inactive list as usual, but nothing is reported as leaving until a scan sees MAC addresses again, and then only devices that are really gone.

### Known limits

- Phones set to use a rotating private Wi-Fi address appear as a new device each time their address changes. Ignore their old addresses, or name the phone once its address settles.
- An alert can arrive up to one scan interval after the device joins.
- If two entries scan overlapping ranges, both alert for the same device.
- Changing the IP range with **Reconfigure** alerts for every unknown device in the newly added addresses.
- Only phones with the Home Assistant app can be picked for alerts. For other services, use the event.

## Ignoring devices

Ignored devices are hidden everywhere: from both lists and their counts, alerts, events, activity and **Name a new device**. Network Scanner still remembers them, so taking one off the list doesn't make it new again. A device that's also in **Known devices** is always shown.

There are three ways to ignore a device:

- **Ignore** on its new-device alert.
- **Configure > Settings > Ignored devices**: one MAC address per line, optionally followed by `;` and a note, such as `aa:bb:cc:00:00:09;Guest phone`. Lines starting with `#` are skipped. Delete a line to stop ignoring the device.
- The `network_scanner.ignore_device` action, with `mac` and an optional `config_entry_id`, chosen the same way as for [`name_device`](#the-network_scannername_device-action):

  ```yaml
  action: network_scanner.ignore_device
  data:
    mac: "24:0A:C4:12:34:56"
  ```

The alert button and the action take effect at once, and clear the device's alerts from every phone.

## Forgetting devices

**Configure > Forget devices** lists every unknown device Network Scanner remembers. Tick the ones to delete, such as old visitors' phones, and submit. They're removed at once, with their activity, and their alerts are cleared from every phone. The other devices and your settings stay as they are. This can't be undone.

A forgotten device that's still on your network, or joins it again, is new: the next scan lists it and alerts you. To hide a device for good, [ignore it](#ignoring-devices) instead. To forget a named device, first remove it from **Known devices** in **Settings**.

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

## Dashboard cards

Network Scanner comes with three cards. Edit a dashboard, choose **Add card**, search for `Network Scanner` and pick one. There's nothing else to install, and everything is set in the card's own form.

![The three cards: tiles with the number of active and inactive devices and a scan button; the device list with a printer opened to show its services; and the activity timeline](https://raw.githubusercontent.com/parvez/network_scanner/main/docs/images/cards.png)

*Sample devices.*

- **Tiles:** how many devices are active and inactive, and when the last scan was. Tap **Active** or **Inactive** to switch the Devices card on the same page, and **Scan** to scan now.
- **Devices:** every device with an icon, its status and its last 24 hours. Tap **Show** to see the [services](#services) it announces. Search covers names, addresses, vendors and services, in the tab you're on.
- **Activity:** new, returning and departed devices, by day.

The cards find Network Scanner's sensors by themselves, even if you've renamed them. If you scan several networks, they're shown together unless you pick one.

| Option | Cards | Description |
|---|---|---|
| `title` | Devices, Activity | A title above the card. |
| `max_height` | Devices, Activity | Height in pixels after which the list scrolls. `0` for no limit. The default is 600 for Devices and 400 for Activity. |
| `default_tab` | Devices | `active` (the default) or `inactive`. |
| `show_tabs`, `show_search` | Devices | `false` to hide the tabs or the search box. |
| `max_events` | Activity | How many events to show, up to 50. The default is 30. |
| `network` | All | The device ID of one Network Scanner entry, if you scan several networks. Easiest to pick in the form. |

In YAML:

```yaml
type: custom:network-scanner-summary-card
```

```yaml
type: custom:network-scanner-devices-card
max_height: 500
```

```yaml
type: custom:network-scanner-activity-card
title: Activity
max_height: 300
```

If a card doesn't appear, or looks out of date after an update, refresh the page without the cache (Ctrl+Shift+R, or Cmd+Shift+R on a Mac). In the Home Assistant app, close and reopen it, or reset the frontend cache in the app's settings.

## Displaying devices

To design your own, use the sensors' attributes with other cards. These are examples to start from.

Entity IDs below are for a new install. If you upgraded from 1.x, your sensor is still `sensor.network_scanner`.

### Markdown card

```yaml
type: markdown
content: |
  ## Devices

  | IP Address | MAC Address | Name | Type | Hostname | Vendor | Last seen |
  |------------|-------------|------|------|----------|--------|-----------|
  {% for device in state_attr('sensor.network_scanner_devices', 'devices') or [] -%}
  | {{ device.ip }} | {{ device.mac }} | {{ device.name }} | {{ device.type }} | {{ device.hostname }} | {{ device.vendor }} | {{ time_since(as_datetime(device.last_seen)) }} ago |
  {% endfor %}
```

For the inactive devices:

```yaml
type: markdown
content: |
  ## Inactive devices

  | Name | Last IP | MAC Address | Last seen |
  |------|---------|-------------|-----------|
  {% for device in state_attr('sensor.network_scanner_inactive_devices', 'devices') or [] -%}
  | {{ device.name }} | {{ device.ip }} | {{ device.mac }} | {{ time_since(as_datetime(device.last_seen)) ~ ' ago' if device.last_seen else 'never' }} |
  {% endfor %}
```

![Network Scanner Device List](https://github.com/parvez/network_scanner/assets/126749/64309b93-a8cd-43b6-93ab-58d55a4aac32)

### Flex Table card

Thanks to [@gridlockjoe](https://github.com/gridlockjoe), you can also use the [Flex Table](https://github.com/custom-cards/flex-table-card) card:

```yaml
type: custom:flex-table-card
title: Devices
entities:
  include: sensor.network_scanner_devices
sort_by: x.ip+
columns:
  - name: IP Address
    data: devices
    modify: x.ip
  - name: MAC Address
    data: devices
    modify: x.mac
  - name: Name
    data: devices
    modify: x.name
  - name: Type
    data: devices
    modify: x.type
  - name: Hostname
    data: devices
    modify: x.hostname
  - name: Vendor
    data: devices
    modify: x.vendor
  - name: Last seen
    data: devices
    modify: new Date(x.last_seen).toLocaleString()
```

![Network Scanner Device List](https://github.com/parvez/network_scanner/assets/126749/b55f58ee-2f89-415f-b09b-fc457e52a074)

And a second table for the inactive devices:

```yaml
type: custom:flex-table-card
title: Inactive devices
entities:
  include: sensor.network_scanner_inactive_devices
columns:
  - name: Name
    data: devices
    modify: x.name
  - name: Last IP
    data: devices
    modify: x.ip
  - name: MAC Address
    data: devices
    modify: x.mac
  - name: Last seen
    data: devices
    modify: "x.last_seen ? new Date(x.last_seen).toLocaleString() : 'never'"
```

#### Compact layout for phones

Wide tables get cramped on a phone. These versions stack the details inside each cell, so each table needs only three columns, and add a search box:

```plaintext
Device                    IP             Details
NEW Unknown Device        192.168.1.47   Espressif Inc.
Living room light · 24:…                 ● Seen 12 min ago
                                         ▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬
Brother Printer (Printer) 192.168.1.10   Brother HL-L2350DW
BC:14:14:F1:81:1B                        ● Online · 3 h · 2.35 ms
                                         ▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬
```

Active devices:

```yaml
type: custom:flex-table-card
title: Active devices
enable_search: true
entities:
  include: sensor.network_scanner_devices
sort_by: ip+
columns:
  - id: ip
    data: devices
    hidden: true
    modify: x.ip.split('.').map(n => n.padStart(3, '0')).join('.')
  - name: Device
    data: devices
    modify: >-
      (x.first_seen && Date.now() - new Date(x.first_seen) < 864e5
      ? '<span style="background:#29b6f6;color:#fff;border-radius:4px;padding:0 4px;font-size:10px">NEW</span> ' : '')
      + '<b>' + x.name + '</b>'
      + (x.type && x.type !== 'Unknown Device'
      ? ' <span style="border:1px solid #ab47bc;color:#ab47bc;border-radius:8px;padding:0 6px;font-size:10px">' + x.type + '</span>' : '')
      + '<br><small>' + (x.ha_name && x.name === 'Unknown Device' ? x.ha_name + ' · ' : '') + x.mac + '</small>'
  - name: IP
    data: devices
    modify: x.ip
  - name: Details
    data: devices
    modify: >-
      ((ago, bar) =>
      (x.manufacturer ? x.manufacturer + (x.model ? ' ' + x.model : '') : x.vendor)
      + (x.hostname ? '<br><small>' + x.hostname.replace(/</g, '&lt;') + '</small>' : '')
      + '<br><small style="color:' + (x.in_latest_scan === false ? '#ffa726' : '#66bb6a') + '">● '
      + (x.in_latest_scan === false ? 'Seen ' + ago(x.last_seen) + ' ago'
      : 'Online' + (x.online_since ? ' · ' + ago(x.online_since) : ''))
      + (x.response_time != null ? ' · ' + x.response_time + ' ms' : '')
      + '</small>' + bar(x.online_periods || []))
      (t => (m => m < 1 ? 'just now' : m < 60 ? m + ' min' : m < 1440 ? Math.floor(m / 60) + ' h' : Math.floor(m / 1440) + ' d')(Math.round((Date.now() - new Date(t)) / 60000)),
      p => (w => '<div style="position:relative;height:4px;margin-top:4px;border-radius:2px;background:#ef535055">'
      + p.map(([a, b], i) => (s => (e => '<div style="position:absolute;top:0;bottom:0;left:' + s + '%;width:' + Math.max(e - s, 0.5) + '%;border-radius:2px;background:#66bb6a"></div>')
      (i === p.length - 1 && x.status === 'active' ? 100 : Math.min(100, (new Date(b) - w) / 864000)))
      (Math.max(0, (new Date(a) - w) / 864000))).join('')
      + '</div>')(Date.now() - 864e5))
```

Inactive devices:

```yaml
type: custom:flex-table-card
title: Inactive devices
enable_search: true
entities:
  include: sensor.network_scanner_inactive_devices
columns:
  - name: Device
    data: devices
    modify: >-
      '<b>' + x.name + '</b>'
      + (x.type ? ' <span style="border:1px solid #ab47bc;color:#ab47bc;border-radius:8px;padding:0 6px;font-size:10px">' + x.type + '</span>' : '')
      + '<br><small>' + x.mac + '</small>'
  - name: IP
    data: devices
    modify: "x.ip || '—'"
  - name: Last seen
    data: devices
    modify: >-
      ((bar) =>
      (x.manufacturer || x.vendor ? (x.manufacturer || x.vendor) + '<br>' : '')
      + '<small style="color:#ef5350">● '
      + (x.last_seen ? (m => m < 60 ? m + ' min ago' : m < 1440 ? Math.floor(m / 60) + ' h ago' : Math.floor(m / 1440) + ' d ago')(Math.round((Date.now() - new Date(x.last_seen)) / 60000)) : 'never')
      + '</small>' + bar(x.online_periods || []))
      (p => (w => '<div style="position:relative;height:4px;margin-top:4px;border-radius:2px;background:#ef535055">'
      + p.map(([a, b]) => (s => (e => '<div style="position:absolute;top:0;bottom:0;left:' + s + '%;width:' + Math.max(e - s, 0.5) + '%;border-radius:2px;background:#66bb6a"></div>')
      (Math.min(100, (new Date(b) - w) / 864000)))
      (Math.max(0, (new Date(a) - w) / 864000))).join('')
      + '</div>')(Date.now() - 864e5))
```

- **NEW** marks devices first seen in the last 24 hours.
- **Type pill:** the type you gave a device in **Known devices**, such as *Printer*.
- **Status:** green "Online · 3 h" for devices the latest scan found; amber "Seen 12 min ago" for devices kept active by the grace period; red for inactive devices. Response times show after the status when nmap reports one.
- **Brand:** the brand and model from Home Assistant's own device, if there is one with the same MAC address, otherwise the vendor from macwho or nmap. An unknown device that Home Assistant knows shows its Home Assistant name above the MAC address.
- **Uptime bar:** the last 24 hours, left to right; green while the device was active.
- **Sorting:** the hidden `ip` column pads each part of the address with zeros, so `192.168.1.9` sorts before `192.168.1.10`. The inactive table has no `sort_by`, so it keeps the sensor's order, most recently seen first.
- **Hostnames:** `.replace(/</g, '&lt;')` keeps an unusual hostname reported by a device from breaking the layout.
- **Times and bars** refresh when the sensors update, which is at each scan.
- **Inactive IP column:** it shows the last address seen, or "—" for a device that has never been seen.

### Services cards

**Device table.** Every device with an icon, its status and the [services](#services) it announces. Tap **Show** to open a device, and **details** for everything a service shares.

![Device table: each device with an icon, status and service labels; the printer is open and shows a tile for each of its six services](https://raw.githubusercontent.com/parvez/network_scanner/main/docs/images/services-example.png)

*Sample devices.*

This needs the [Flex Table](https://github.com/custom-cards/flex-table-card) card. It works with new installs and with ones upgraded from 1.x.

<details>
<summary><b>Show the code</b></summary>

```yaml
type: custom:flex-table-card
enable_search: true
entities:
  include: ^sensor\.network_scanner(_devices|_inactive_devices)?$
sort_by: order+
css:
  tr td+: 'vertical-align: top; padding-top: 10px; padding-bottom: 10px;'
  th:last-child, td:last-child: 'width: 1%; min-width: 88px; white-space: nowrap; font-size: 13px;'
  '@media (max-width: 600px)': '.tiles { margin-left: -50px; } table { padding: 4px !important; }'
  .dev: 'display: flex; gap: 12px; align-items: flex-start;'
  .pic: >-
    flex: none; width: 38px; height: 38px; border-radius: 50%; display: flex;
    align-items: center; justify-content: center; font-weight: 600; font-size: 16px;
    color: var(--c); background: color-mix(in srgb, var(--c) 20%, transparent);
    --mdc-icon-size: 21px;
  .info: 'flex: 1; min-width: 0; line-height: 1.45;'
  .title: 'font-weight: 600; font-size: 15px;'
  .pill: >-
    display: inline-block; border: 1px solid var(--c); color: var(--c); border-radius: 9px;
    padding: 0 7px; font-size: 10px; font-weight: 500; vertical-align: 1px; margin-left: 4px;
  .new: 'background: #29b6f6; border-color: #29b6f6; color: #fff;'
  .sub: 'font-size: 12px; color: var(--secondary-text-color); overflow-wrap: anywhere;'
  .mono: 'font-family: monospace; font-size: 11px;'
  details summary: 'cursor: pointer; list-style: none;'
  details summary::-webkit-details-marker: 'display: none;'
  .chips: 'display: flex; flex-wrap: wrap; gap: 5px; margin-top: 7px;'
  .chip: >-
    display: inline-flex; align-items: center; gap: 5px; font-size: 11px; padding: 2px 9px;
    border-radius: 11px; color: var(--primary-text-color); white-space: nowrap;
    background: color-mix(in srgb, var(--c) 16%, transparent); --mdc-icon-size: 14px;
  .chip ha-icon, .tile ha-icon: 'color: var(--c); flex: none;'
  .arrow: 'color: var(--c); font-size: 11px; padding: 2px 4px;'
  .arrow::before: 'content: "Show ▾";'
  details[open] > summary .arrow::before: 'content: "Hide ▴";'
  .tiles: >-
    display: grid; grid-template-columns: repeat(auto-fill, minmax(min(100%, 250px), 1fr));
    gap: 8px; margin-top: 10px; align-items: start;
  .tile: >-
    border: 1px solid var(--divider-color); border-radius: 10px; padding: 9px 11px;
    min-width: 0; --mdc-icon-size: 18px;
  .tile:has(details[open]): 'grid-column: 1 / -1;'
  .head: 'display: flex; align-items: center; gap: 7px; font-weight: 600; font-size: 13px;'
  .head a: >-
    margin-left: auto; color: var(--primary-color); text-decoration: none;
    font-weight: 500; font-size: 12px;
  .more: 'color: var(--c); font-size: 11px; margin-top: 5px;'
  .kv: >-
    display: grid; grid-template-columns: minmax(70px, max-content) 1fr; gap: 3px 14px;
    margin-top: 7px; max-height: 260px; overflow: auto; font-family: monospace; font-size: 11px;
  .bar: 'position: relative; height: 4px; margin-top: 5px; border-radius: 2px; overflow: hidden; background: #ef535055;'
  .bar i: 'position: absolute; top: 0; bottom: 0; border-radius: 2px; background: #66bb6a;'
  .kv span: 'color: var(--secondary-text-color);'
  .kv b: 'font-weight: 400; overflow-wrap: anywhere;'
columns:
  - id: order
    data: devices
    hidden: true
    modify: >-
      (x.status === 'active' ? '0' : '1') + (x.ip || '999').split('.').map(n
      => n.padStart(3, '0')).join('.')
  - name: Device
    data: devices
    modify: |-
      const h = t => String(t).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/"/g, '&quot;');
      const sv = x.services || [];
      const brand = x.manufacturer ? x.manufacturer + (x.model ? ' ' + x.model : '') : (x.vendor || 'Unknown');
      const colors = ['#29b6f6', '#ff9800', '#66bb6a', '#ab47bc', '#ec407a', '#26a69a', '#ffca28', '#5c6bc0'];
      const color = colors[[...(x.vendor || x.name)].reduce((n, ch) => (n * 31 + ch.charCodeAt(0)) >>> 0, 7) % 8];
      const heard = sv.map(s => s.name).find(n => !n.includes('@') && /[a-z]{3}/i.test(n));
      const name = x.name !== 'Unknown Device' ? x.name : x.ha_name || heard || x.name;
      const brands = [];
      const words = [
        [/iphone|phone|pixel|galaxy/i, 'cellphone'], [/ipad|tablet/i, 'tablet'], [/macbook|laptop|notebook/i, 'laptop'],
        [/watch/i, 'watch'], [/\btv\b|television|roku/i, 'television'], [/camera|doorbell/i, 'cctv'],
        [/printer/i, 'printer'], [/thermostat/i, 'thermostat'], [/vacuum/i, 'robot-vacuum'],
        [/speaker|homepod|echo|media player/i, 'speaker'], [/plug|outlet/i, 'power-socket-us'],
        [/light|bulb|lamp/i, 'lightbulb'], [/switch/i, 'toggle-switch'], [/router|gateway|access point/i, 'router-wireless'],
        [/\bnas\b/i, 'nas'], [/server/i, 'server'], [/\block\b/i, 'lock'], [/sensor/i, 'gauge'],
        [/desktop|computer|\bpc\b/i, 'desktop-classic']
      ];
      const makers = [
        [/espressif|tuya|shelly/i, 'chip'], [/raspberry/i, 'developer-board'], [/synology|qnap/i, 'nas'],
        [/ubiquiti|tp-link|netgear|cisco|eero|aruba/i, 'router-wireless'], [/brother|epson|canon/i, 'printer'],
        [/sonos|bose/i, 'speaker'], [/apple/i, 'devices'], [/nintendo/i, 'controller']
      ];
      const icons = [
        [/zwave/, 'signal-variant'], [/home-assistant/, 'home-automation'], [/ipp|printer|pdl-/, 'printer'],
        [/scan/, 'scanner'], [/androidtv|amzn|googlecast|airplay/, 'television'], [/sonos|raop|spotify/, 'speaker'],
        [/_nut/, 'power-plug-battery'], [/hue/, 'lightbulb'], [/matter|meshcop/, 'hub'],
        [/esphome|shelly/, 'chip'], [/smb|afp|adisk|sftp/, 'folder-network'], [/plex/, 'play-network'],
        [/ssh/, 'console'], [/rfb/, 'monitor-share'], [/sleep-proxy/, 'sleep'],
        [/companion|apple|workstation/, 'devices'], [/hap/, 'home'], [/http/, 'web']
      ];
      const pick = (list, text) => (list.find(i => i[0].test(text)) || [])[1];
      const mdi = n => '<ha-icon icon="mdi:' + n + '"></ha-icon>';
      const rank = s => icons.findIndex(i => i[0].test(s.type));
      const icon = s => mdi(pick(icons, s.type) || 'lan-connect');
      const main = sv.filter(s => rank(s) >= 0).sort((a, b) => rank(a) - rank(b))[0];
      const pic = pick(brands, brand + ' ' + x.vendor) || pick(words, x.type) || pick(words, name) || pick(words, x.kind || '')
        || (main && pick(icons, main.type)) || pick(makers, brand + ' ' + x.vendor);
      const fold = (key, summary, body) => '<details data-k="' + h(key) + '"'
        + (window.nsOpen && window.nsOpen.has(key) ? ' open' : '')
        + ' ontoggle="(window.nsOpen = window.nsOpen || new Set())[this.open ? \'add\' : \'delete\'](this.dataset.k)">'
        + '<summary>' + summary + '</summary>' + body + '</details>';
      const link = s => /^_https?\._tcp$/.test(s.type) && x.ip
        ? '<a target="_blank" rel="noreferrer" href="' + (s.type === '_https._tcp' ? 'https' : 'http') + '://' + h(x.ip) + ':' + Number(s.port) + '">Open ↗</a>' : '';
      const tile = (s, i) => {
        const kv = Object.entries(s.details);
        const v6 = s.addresses.filter(a => a !== x.ip);
        const rows = [['type', s.type], ...(v6.length ? [['other addresses', v6.join(', ')]] : []), ...kv];
        return '<div class="tile"><div class="head">' + icon(s) + h(s.label) + link(s) + '</div>'
          + '<div class="sub">' + h(s.name) + '</div>'
          + '<div class="sub mono">' + h(s.host) + ':' + h(s.port) + '</div>'
          + fold(x.mac + s.type + i, '<div class="more">' + rows.length + ' details</div>',
            '<div class="kv">' + rows.map(([k, v]) => '<span>' + h(k) + '</span><b>' + (v === null || v === '' ? '–' : h(v)) + '</b>').join('') + '</div>')
          + '</div>';
      };
      const chips = [...new Map(sv.map(s => [s.label, s])).values()];
      '<div class="dev" style="--c:' + color + '"><div class="pic">'
        + (pic ? mdi(pic) : h(((brand !== 'Unknown' ? brand : x.name)[0] || '?').toUpperCase()))
        + '</div><div class="info"><span class="title">' + h(name) + '</span>'
        + (x.first_seen && Date.now() - new Date(x.first_seen) < 864e5 ? '<span class="pill new">NEW</span>' : '')
        + (x.type && x.type !== 'Unknown Device' ? '<span class="pill">' + h(x.type) + '</span>' : '')
        + '<div class="sub">' + (x.ip || 'no IP yet') + ' · ' + h(brand) + '</div>'
        + (x.vendor && x.vendor !== brand ? '<div class="sub">' + h(x.vendor) + '</div>' : '')
        + (x.mac ? '<div class="sub mono">' + x.mac + '</div>' : '')
        + (sv.length ? fold(x.mac, '<div class="chips">' + chips.map(s => '<span class="chip">' + icon(s) + h(s.label) + '</span>').join('')
          + '<span class="arrow"></span></div>', '<div class="tiles">' + sv.map(tile).join('') + '</div>') : '')
        + '</div></div>'
  - name: Status
    data: devices
    modify: |-
      const ago = t => {
        const m = Math.round((Date.now() - new Date(t)) / 60000);
        return m < 1 ? 'just now' : m < 60 ? m + ' min' : m < 1440 ? Math.floor(m / 60) + ' h' : Math.floor(m / 1440) + ' d';
      };
      const seen = t => 'Seen ' + ago(t) + (ago(t) === 'just now' ? '' : ' ago');
      const [color, text] = x.status !== 'active' ? ['#ef5350', x.last_seen ? seen(x.last_seen) : 'Never seen']
        : x.in_latest_scan === false ? ['#ffa726', seen(x.last_seen)]
        : ['#66bb6a', 'Online' + (x.online_since ? ' · ' + ago(x.online_since) : '')];
      const start = Date.now() - 864e5;
      const at = t => Math.min(100, Math.max(0, (new Date(t) - start) / 864e3));
      const periods = x.online_periods || [];
      '<span style="color:' + color + '">● ' + text + '</span>'
        + (x.response_time != null ? '<div class="sub">' + x.response_time + ' ms</div>' : '')
        + '<div class="bar">' + periods.map(([a, b], i) => {
          const end = i === periods.length - 1 && x.status === 'active' ? 100 : at(b);
          return '<i style="left:' + at(a) + '%;width:' + Math.max(end - at(a), 0.5) + '%"></i>';
        }).join('') + '</div>'
```

</details>

- **Icons** are the generic ones Home Assistant includes ([Material Design Icons](https://pictogrammers.com/library/mdi/)). A device's icon comes from the type you gave it, its name, its kind in Home Assistant, its services, then its vendor. With no match it shows a letter. To change one, edit the `words`, `makers` or `icons` lists.
- **Names:** an unknown device shows its Home Assistant name, or else the name it announces.
- **Open** appears on web page services and goes to the device's own page.
- Devices you've opened stay open when a new scan comes in, until you reload the page.
- **Search** covers services too, so `airplay` finds every device that has it.

### Other services cards

**Everything, by device.** Tap a device to open it. It needs no custom cards:

```yaml
type: markdown
title: Services
content: |
  {% for device in state_attr('sensor.network_scanner_devices', 'devices') or [] if device.services %}
  <details>
  <summary><b>{{ (device.name if device.name != 'Unknown Device' else device.services[0].name) | e }}</b> · {{ device.ip }} · {{ device.services | map(attribute='label') | unique | join(', ') | e }}</summary>
  <ul>
  {% for service in device.services %}
  <li><b>{{ service.label | e }}</b>: {{ service.name | e }}<br>{{ service.host | e }}, port {{ service.port }} ({{ service.type | e }})
  {% for key, value in service.details.items() %}<br><code>{{ key | e }}{{ ' = ' ~ value | e if value is not none }}</code>{% endfor %}</li>
  {% endfor %}
  </ul>
  </details>
  {% else %}
  No services found.
  {% endfor %}
```

**On the [compact table](#compact-layout-for-phones).** To add a line of services there, put this in the **Details** column, just before the line that starts with `+ '<br><small style="color:'`:

```yaml
      + (x.services.length ? '<br><small>' + [...new Set(x.services.map(s => s.label))].join(' · ').replace(/</g, '&lt;') + '</small>' : '')
```

### Activity card

A timeline of new, returning and departed devices, by day. It also needs the [Flex Table](https://github.com/custom-cards/flex-table-card) card.

![Activity timeline: devices marked Back, New or Left, grouped under Today, Yesterday and earlier dates](https://raw.githubusercontent.com/parvez/network_scanner/main/docs/images/activity-example.png)

*Sample devices.*

<details>
<summary><b>Show the code</b></summary>

```yaml
type: custom:flex-table-card
title: Activity
entities:
  include: ^sensor\.network_scanner_last_activity$
css:
  ha-card > div: 'max-height: 460px; overflow-y: auto;'
  thead: 'display: none;'
  table: 'width: 100%; padding: 0 16px 12px; border-spacing: 0;'
  tr td: 'padding: 0;'
  tbody tr:nth-child(odd): 'background: none;'
  .day: 'font-weight: 500; font-size: 14px; padding: 12px 0 8px;'
  .row: 'display: flex; gap: 14px; position: relative;'
  .row::before: >-
    content: ""; position: absolute; left: 4px; top: 24px; bottom: -8px; width: 2px;
    background: var(--divider-color);
  .row.last::before: 'display: none;'
  .dot: >-
    flex: none; width: 10px; height: 10px; border-radius: 50%; margin-top: 13px;
    background: var(--c); z-index: 1;
  .line: >-
    flex: 1; min-width: 0; display: grid; grid-template-columns: minmax(0, 1fr) auto;
    gap: 3px 12px; padding: 9px 0; border-bottom: 1px solid var(--divider-color);
  .row.last .line: 'border-bottom: none;'
  .who, .what: 'font-size: 14px; overflow-wrap: anywhere;'
  .who: 'font-weight: 500;'
  .what: 'text-align: right; color: var(--c);'
  .sub: 'font-size: 12px; color: var(--secondary-text-color); overflow-wrap: anywhere;'
  .sub.when: 'text-align: right; white-space: nowrap;'
  .none: 'padding: 12px 0; color: var(--secondary-text-color);'
columns:
  - name: Activity
    attr: entries
    modify: |-
      const h = t => String(t).replace(/&/g, '&amp;').replace(/</g, '&lt;');
      const looks = { new: ['#29b6f6', 'New'], back: ['#66bb6a', 'Back'], left: ['#9e9e9e', 'Left'] };
      const span = s => s >= 86400 ? Math.floor(s / 86400) + ' d' : s >= 3600 ? Math.floor(s / 3600) + ' h' : Math.floor(s / 60) + ' min';
      const midnight = d => new Date(d.getFullYear(), d.getMonth(), d.getDate());
      const heading = d => {
        const days = Math.round((midnight(new Date()) - midnight(d)) / 864e5);
        const date = d.toLocaleDateString([], { year: 'numeric', month: 'long', day: 'numeric' });
        return (days === 0 ? 'Today · ' : days === 1 ? 'Yesterday · ' : '') + date;
      };
      const list = (Array.isArray(x) ? x : []).slice(0, 30).map(e => ({ ...e, at: new Date(e.time) }));
      const day = i => list[i] && midnight(list[i].at).getTime();
      list.map((e, i) => {
        const vendor = e.vendor && e.vendor !== 'Unknown' ? e.vendor : '';
        const known = e.name !== 'Unknown Device';
        const who = known ? e.name : e.hostname || vendor || e.mac;
        const sub = [e.away ? 'Away ' + span(e.away) : '', e.ip, vendor !== who ? vendor : ''].filter(Boolean).join(' · ');
        const [color, what] = looks[e.event] || ['#9e9e9e', e.event];
        return (day(i) !== day(i - 1) ? '<div class="day">' + heading(e.at) + '</div>' : '')
          + '<div class="row' + (day(i) !== day(i + 1) ? ' last' : '') + '" style="--c:' + color + '"><span class="dot"></span><div class="line">'
          + '<span class="who">' + h(who) + '</span><span class="what">' + h(what) + '</span>'
          + '<span class="sub">' + h(sub) + '</span><span class="sub when">' + e.at.toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' }) + '</span>'
          + '</div></div>';
      }).join('') || '<div class="none">Nothing yet.</div>'
```

</details>

Without custom cards, use a plain list:

```yaml
type: markdown
title: Activity
content: |
  {% for e in (state_attr('sensor.network_scanner_last_activity', 'entries') or [])[:15] -%}
  - **{{ e.name if e.name != 'Unknown Device' else (e.vendor if e.vendor not in ['', 'Unknown'] else e.mac) }}** {{ {'new': 'joined for the first time', 'back': 'is back', 'left': 'left'}[e.event] }}
    {%- if e.event == 'back' %} after {{ (e.away // 86400) ~ ' d' if e.away >= 86400 else (e.away // 3600) ~ ' h' if e.away >= 3600 else (e.away // 60) ~ ' min' }}{% endif %} · {{ time_since(as_datetime(e.time)) }} ago
  {% else -%}
  Nothing yet.
  {% endfor %}
```

It shows, for example, *Living room TV is back after 3 d · 5 minutes ago*. The [Logbook card](https://www.home-assistant.io/dashboards/logbook/) shows the trackers' comings and goings too.

### Presence history

Home Assistant's [History graph card](https://www.home-assistant.io/dashboards/history-graph/) draws a timeline of when each named device was home:

```yaml
type: history-graph
title: On the network
hours_to_show: 24
entities:
  - device_tracker.brother_printer
```

## Upgrading to 3.7

Nothing needs changing. The [dashboard cards](#dashboard-cards) are available after a restart and a page refresh. Cards you made yourself keep working.

## Upgrading to 3.6

Nothing needs changing. Every device has a new `services` field; existing fields are unchanged, so dashboard cards keep working.

## Upgrading to 3.5

Nothing needs changing. Vendor names change only if you install [macwho](#vendor-names-from-macwho).

## Upgrading to 3.4

Nothing needs changing. **Forget devices** is a new option under **Configure**. Nothing is deleted until you pick devices there.

## Upgrading to 3.3

Nothing needs changing. **Create presence trackers** is a new setting under **Configure > Settings**. It's on, so your trackers stay until you turn it off.

## Upgrading to 3.2

Nothing needs changing. What's new after updating:

- **A device tracker for each device in Known devices**, enabled and named after the device. Remove one by removing the device from **Known devices**, or, from 3.3, all of them with **Create presence trackers**.
- **`sensor.network_scanner_last_activity`**, empty until something happens.
- **New fields on every device** ([listed here](#device-fields)). Existing fields are unchanged, so dashboard cards keep working. The 24-hour history starts at the update, so `online_periods` and `uptime` cover less than a day at first.
- **The new-device event and alert** also carry the matching Home Assistant device's details, and the alert has an **Ignore** button.
- **Two new settings**, **Ignored devices** and **Alert when back after**, both empty or off until you set them.
- **From 3.2.1, Home Assistant's own machine** is in the active list, so the Devices count goes up: by one, or one per address the machine has in the scanned range.

## Upgrading to 3.0

Your settings and dashboard cards carry over. Check one thing in your automations:

- **`sensor.network_scanner_devices` now changes at every scan**, because each device's `last_seen` updates. An automation with a state trigger on this sensor and no `to:` or `attribute:` now runs after every scan, not only when devices come and go. To keep it running only when the count changes, add `to: ~` to the trigger:

  ```yaml
  triggers:
    - trigger: state
      entity_id: sensor.network_scanner_devices
      to: ~
  ```

What else is different:

- **The Devices count now means active devices**, including devices seen within the last **Mark inactive after** seconds. It no longer dips when a phone skips a scan.
- **Device list items gain `status` and `last_seen`.** Every existing key is unchanged, so dashboard cards keep working.
- **A new setting, Mark inactive after**, starts at 1,800 seconds (30 minutes), or twice your scan interval if that's longer, until you set it.
- **A new `sensor.network_scanner_inactive_devices`** lists named devices that are away.

## Upgrading to 2.0

1. **Take a backup** (Settings → System → Backups) before updating. 2.0 converts the integration's saved settings on first start, so going back to 1.x means restoring that backup.
2. **Update** through HACS.
3. **Delete the whole `network_scanner:` block** (including `ip_range:` and any `mac_mapping_N:` lines under it) from `configuration.yaml`, then restart Home Assistant. configuration.yaml is no longer read, and your settings were already stored by the integration, so nothing is lost.

Until you remove the block, Home Assistant shows a notice titled *"The network_scanner integration does not support YAML"*. Its first step says to set up the integration "if you've not already done so". **Skip that step: your setup was upgraded in place.** It's the existing entry named **Network Scanner** under Settings → Devices & services. Setting it up again creates a second entry that scans the same network twice.

What carries over:

- **Your settings move over automatically**: the IP range, and every `mac_mapping_N` value combined into the new device list, including mappings after a gap in the numbering, which 1.x ignored.
- **`sensor.network_scanner` keeps its entity ID and history.** Its display name becomes "Network Scanner Devices".
- **The first scan no longer delays startup.** It runs in the background, so the sensor is `unknown` for a few seconds after a restart.
- If a scan fails, the device count is `unavailable` until the next successful scan (1.x kept the old count).

## Troubleshooting

- **Two Network Scanner entries after upgrading**: one was added again by following the YAML notice. Keep the entry named **Network Scanner** (it has your device names and the original `sensor.network_scanner`) and delete the one named after an IP range, from its ⋮ menu.
- **0 devices, or only Home Assistant itself, and a "can't see MAC addresses" repair**: nmap isn't running as root, or the range isn't on Home Assistant's local network. See [Requirements](#requirements).
- **The integration fails to set up with "nmap isn't installed"**: install nmap on the Home Assistant host.
- **Can't find the settings**: they're on the integration's page, not the device page. See [Where are the settings?](#changing-settings)
- **No alert for a new device**: check that your phone is picked under **Configure > Settings > Send new-device alerts to**, and that notifications are allowed for the Home Assistant app. Each device alerts only the first time it's seen, never for devices found by the first scan after installing (or updating from a version before 2.1), and never for devices already in **Known devices**. Alerts arrive after the next scan, so press **Scan now** to check straight away.
- **No back alert**: **Alert when back after** is 0 (off) until you set it, and back alerts go to the phones picked for new-device alerts. A device must have been inactive, and away at least that long. The first scan after a restart, a reload or saving Settings never sends one.
- **A device that `nmap -sn` shows is missing from the list**: if it's the machine Home Assistant runs on, nmap reports it without a MAC address; it's often listed last, out of order. Since 3.2.1 Network Scanner adds it as **Home Assistant**, where Home Assistant runs on Linux and sees the real network interface (not in Docker on a Mac or Windows PC). Any other device without a MAC address is skipped; see the "can't see MAC addresses" entry above. If a device is only missing now and then, nmap missed it on that scan: a longer **Mark inactive after** keeps it in the active list meanwhile.
- **A device tracker is missing**: only devices in **Known devices** get one, and only while **Configure > Settings > Create presence trackers** is on. Name the device, from its alert or **Configure > Name a new device**.
- **Two trackers for the same device, or entity IDs ending in `_2`**: another integration, often a router integration, already tracks those devices, and Network Scanner adds its own. Turn off **Configure > Settings > Create presence trackers**, or disable the ones you don't want. See [Devices another integration already tracks](#devices-another-integration-already-tracks).
- **A device you ignored still shows**: it's also in **Known devices**, which always wins. Remove it from there.
- **A device shows inactive while it's on**: it isn't answering scans, which phones with their Wi-Fi asleep often do. Raise **Configure > Settings > Mark inactive after**, and keep it longer than the scan interval.
- **Scans take a long time**: scan a smaller range, or add `-T4 --host-timeout 5s` under **Configure > Settings > Extra nmap arguments**.
- For anything else, download diagnostics from the integration's entry and attach them to an [issue](https://github.com/parvez/network_scanner/issues).

## Development

```bash
python3.14 -m venv .venv && . .venv/bin/activate
pip install -r requirements_test.txt
pytest
```

`requirements_test.txt` tests against the newest Home Assistant that has a test package, currently 2026.10 (Python 3.14). `requirements_test_oldest.txt` tests against the oldest supported one, Home Assistant 2025.10 (Python 3.13). GitHub runs both for every change. Both files must ask for the same version of each package in `manifest.json`; `tests/test_requirements.py` checks this, so update all three together.

## Contributing

Contributions are welcome. Please open an issue or pull request on [GitHub](https://github.com/parvez/network_scanner).

To report a security problem, please don't open an issue; see [SECURITY.md](SECURITY.md).
