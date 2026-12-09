# Home Assistant Network Scanner Integration

Network Scanner finds the devices on your local network with an nmap ping scan. It counts them, lists each one with its IP address, MAC address, vendor and hostname, and gives the devices you know a friendly name.

> **Upgrading from 1.x?** Version 2.0 is configured entirely in the Home Assistant UI; `configuration.yaml` is no longer read. Your existing IP range and MAC mappings are moved over automatically, and `sensor.network_scanner` keeps its entity ID. **Don't add the integration again**: just delete the `network_scanner:` block from `configuration.yaml` and restart. See [Upgrading to 2.0](#upgrading-to-20).

## Features

- Scans one or more IPv4 ranges, in the background, as soon as Home Assistant starts, then on a schedule (every 15 minutes by default).
- A **Scan now** button for an immediate scan.
- A device list that names devices by MAC address.
- **New in 3.1:** how long each active device has been online (`online_since`).
- **New in 3.0:** separate lists of active and inactive devices, with when each was last seen. See [Active and inactive devices](#active-and-inactive-devices).
- **New in 2.1:** an alert on your phone the first time an unknown device joins, which you can answer with a name. See [New device alerts](#new-device-alerts).
- Everything is set up and changed in the UI, with no restarts.
- A repair notice when nmap can't see MAC addresses, instead of silently showing 0 devices.
- Diagnostics download for bug reports, with names and MAC addresses removed.

## Requirements

- Home Assistant 2025.10 or later.
- The `nmap` program. Home Assistant OS and the official container image include it. nmap only reports MAC addresses when it runs as root on the same local network as the devices, which is the case on Home Assistant OS.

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

Devices that aren't in the list show as `Unknown Device`.

### Changing settings

> **Where are the settings?** On the integration's page, not on the Network Scanner device page. Go to **Settings > Devices & services > Network Scanner** and choose **Configure** on the entry. From the device page, select **Network Scanner** in the **Service info** card to get to the integration's page.

**Configure** opens a menu:

- **Settings** changes the known devices, the scan interval, **Mark inactive after**, extra nmap arguments, and which phones get [new device alerts](#new-device-alerts). Saving applies the change and starts a new scan.
  - **Scan interval**: seconds between scans, from 60 to 86,400 (1 day). The default is 900 (15 minutes).
  - **Mark inactive after**: how many seconds a device can go unseen before it counts as [inactive](#active-and-inactive-devices), from 300 (5 minutes) to 86,400 (1 day). Until you set it, it's 1,800 (30 minutes) or twice the scan interval, whichever is longer. Keep it longer than the scan interval: at the scan interval or shorter, a device that misses a single scan shows as inactive.
- **Name a new device** lists the unknown devices Network Scanner has seen, so you can name one without typing its MAC address.
- **Reconfigure** (in the ⋮ menu) changes the IP range.

Extra nmap arguments are added after `-sn` (ping scan), for example `-T4 --host-timeout 5s` to speed up scans of large ranges. Options that read or write files or run scripts aren't allowed.

## Entities

| Entity | Description |
|---|---|
| `sensor.network_scanner_devices` | Number of [active devices](#active-and-inactive-devices). The `devices` attribute lists each one's `ip`, `mac`, `name`, `type`, `vendor`, `hostname`, `status`, `last_seen` and `online_since`. |
| `sensor.network_scanner_inactive_devices` | Number of named devices that are [inactive](#active-and-inactive-devices). Its `devices` attribute lists them with the same keys, most recently seen first. |
| `sensor.network_scanner_last_scan` | When the last successful scan finished (diagnostic). |
| `button.network_scanner_scan_now` | Starts a scan immediately. Use the `button.press` action to scan from an automation. |

Only devices whose MAC address nmap can see are counted; that usually excludes the machine Home Assistant runs on.

The `devices` attributes aren't saved to the history database, because on larger networks they exceed the 16 KB Home Assistant stores per state. Dashboards and templates still see them.

## Active and inactive devices

Network Scanner remembers when it last saw each device, and splits devices into two lists:

- **Active** (`sensor.network_scanner_devices`): devices found by the latest scan, plus devices seen within the last **Mark inactive after** seconds (1,800, or 30 minutes, by default, or twice the scan interval if that's longer). That grace period keeps a phone whose Wi-Fi is asleep from dropping out every time it skips a scan.
- **Inactive** (`sensor.network_scanner_inactive_devices`): devices in **Known devices** that aren't active. Unknown devices never appear here; they just leave the active list, so visitors' phones don't pile up.

Every device in both lists has:

- `status`: `active` or `inactive`.
- `last_seen`: when a scan last found it, as an ISO 8601 time to the second. For devices the latest scan found, it's exactly the state of `sensor.network_scanner_last_scan`, so a template can tell them apart from devices kept active by the grace period. In the inactive list, the IP address, vendor and hostname are the last ones seen. A named device that has never been seen has `last_seen: null` and empty address fields.
- `online_since`: for active devices, when the device last came online, to the second. Skipping scans doesn't restart it as long as the device stays in the active list; becoming inactive does. It survives Home Assistant restarts shorter than **Mark inactive after**. It's `null` for inactive devices. After updating to 3.1 it starts from the first scan after the update, so a device kept active by the grace period can show `null` until it's found again.

Naming a device from a phone alert or with the `network_scanner.name_device` action moves it between the lists straight away. Naming it under **Configure** (**Name a new device** or **Settings**) takes effect once the scan that saving starts has finished. If a scan fails, both sensors are unavailable until the next successful scan.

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

Tap **Name it** (on iPhone, long-press the alert first), type a name and send it. The device is added to **Known devices** and shows with its name straight away. Naming a device from the alert, from **Name a new device** or with the `network_scanner.name_device` action clears its alert from every phone; editing **Known devices** by hand doesn't. Tapping the alert itself opens Network Scanner in Home Assistant.

The first scan after you install or update is remembered without alerts. Any unknown devices it finds are listed under **Name a new device**. A device that's away during that scan, such as a phone that's out or a laptop that's off, alerts once when it comes back.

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

### Known limits

- Phones set to use a rotating private Wi-Fi address appear as a new device each time their address changes.
- An alert can arrive up to one scan interval after the device joins.
- If two entries scan overlapping ranges, both alert for the same device.
- Changing the IP range with **Reconfigure** alerts for every unknown device in the newly added addresses.
- Only phones with the Home Assistant app can be picked for alerts. For other services, use the event.

## Displaying devices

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

Wide tables get cramped on a phone. These versions stack the details inside each cell, so each table needs only three columns:

```plaintext
Device               IP             Details
Brother Printer      192.168.1.10   Brother
BC:14:14:F1:81:1B                   printer.lan
                                    Online · 3 h
```

Active devices:

```yaml
type: custom:flex-table-card
title: Active devices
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
      '<b>' + x.name + '</b><br><small>' + x.mac + '</small>'
  - name: IP
    data: devices
    modify: x.ip
  - name: Details
    data: devices
    modify: >-
      x.vendor
      + (x.hostname ? '<br><small>' + x.hostname.replace(/</g, '&lt;') + '</small>' : '')
      + '<br><small>'
      + (x.online_since ? 'Online · ' + (m => m < 1 ? 'just now' : m < 60 ? m + ' min' : m < 1440 ? Math.floor(m / 60) + ' h' : Math.floor(m / 1440) + ' d')(Math.round((Date.now() - new Date(x.online_since)) / 60000)) : 'Online')
      + '</small>'
```

Inactive devices:

```yaml
type: custom:flex-table-card
title: Inactive devices
entities:
  include: sensor.network_scanner_inactive_devices
columns:
  - name: Device
    data: devices
    modify: >-
      '<b>' + x.name + '</b><br><small>' + x.mac + '</small>'
  - name: IP
    data: devices
    modify: "x.ip || '—'"
  - name: Last seen
    data: devices
    modify: >-
      (x.vendor ? x.vendor + '<br>' : '')
      + '<small>'
      + (x.last_seen ? (m => m < 60 ? m + ' min ago' : m < 1440 ? Math.floor(m / 60) + ' h ago' : Math.floor(m / 1440) + ' d ago')(Math.round((Date.now() - new Date(x.last_seen)) / 60000)) : 'never')
      + '</small>'
```

- **Sorting:** the hidden `ip` column pads each part of the address with zeros, so `192.168.1.9` sorts before `192.168.1.10`.
- **Inactive order:** the inactive table has no `sort_by`, so it keeps the sensor's order, most recently seen first.
- **Hostnames:** `.replace(/</g, '&lt;')` keeps an unusual hostname reported by a device from breaking the layout.
- **Times** ("Online · 3 h", "2 h ago"): they refresh when the sensors update, which is at each scan.
- **Inactive IP column:** it shows the last address seen, or "—" for a device that has never been seen.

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
- **0 devices and a "can't see MAC addresses" repair**: nmap isn't running as root, or the range isn't on Home Assistant's local network. See [Requirements](#requirements).
- **The integration fails to set up with "nmap isn't installed"**: install nmap on the Home Assistant host.
- **Can't find the settings**: they're on the integration's page, not the device page. See [Where are the settings?](#changing-settings)
- **No alert for a new device**: check that your phone is picked under **Configure > Settings > Send new-device alerts to**, and that notifications are allowed for the Home Assistant app. Each device alerts only the first time it's seen, never for devices found by the first scan after installing or updating, and never for devices already in **Known devices**. Alerts arrive after the next scan, so press **Scan now** to check straight away.
- **A device shows inactive while it's on**: it isn't answering scans, which phones with their Wi-Fi asleep often do. Raise **Configure > Settings > Mark inactive after**, and keep it longer than the scan interval.
- **Scans take a long time**: scan a smaller range, or add `-T4 --host-timeout 5s` under **Configure > Settings > Extra nmap arguments**.
- For anything else, download diagnostics from the integration's entry and attach them to an [issue](https://github.com/parvez/network_scanner/issues).

## Development

```bash
python -m venv .venv && . .venv/bin/activate
pip install -r requirements_test.txt
pytest
```

## Contributing

Contributions are welcome. Please open an issue or pull request on [GitHub](https://github.com/parvez/network_scanner).
