# Alerts, events and actions

Get told about new, returning and departed devices, and use them in automations.

## New device alerts

Network Scanner remembers every device it has seen, across restarts. The first time a device that isn't in **Known devices** joins your network, it can tell you.

Updating from 2.0 needs no changes. Alerts stay off until you pick a phone.

### Phone alerts

1. Install the Home Assistant app on your phone and sign in.
2. Go to **Settings > Devices & services > Network Scanner**, choose **Configure** on the entry, then **Settings** (see [Where are the settings?](configuration.md#changing-settings)).
3. Pick your phones under **Send new-device alerts to** and submit.

Each phone then gets an alert like this the first time an unknown device appears:

> **New device on your network**
> Espressif Inc. · 192.168.1.47
> 24:0A:C4:12:34:56

If Home Assistant already has a device with that MAC address, its name comes first. The alert has two buttons (on iPhone, long-press the alert first):

- **Name it**: type a name and send it. The device is added to **Known devices** and shows with its name straight away.
- **Ignore**: the device is added to [Ignored devices](configuration.md#ignoring-devices) and disappears from the lists.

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

Both fire for every device, named or not, except [ignored](configuration.md#ignoring-devices) ones. Their fields:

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
