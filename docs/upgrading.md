# Upgrading

What changed in each version. You can update straight to the newest one.

## Upgrading to 3.11

Nothing needs changing. After updating, restart Home Assistant and refresh the page without the cache.

- **Bluetooth has a log, and it's on.** It saves the details of every Bluetooth address that comes or goes, neighbors' and passers-by included, up to the newest 5,000 events. Only administrators see it, on the [Bluetooth Activity](bluetooth.md#the-log) card. [Turn it off](bluetooth.md#turning-it-off) if you don't want that.

## Upgrading to 3.10

Nothing needs changing. After updating, restart Home Assistant and refresh the page without the cache.

- **Bluetooth is new.** If Home Assistant has Bluetooth, there are two new cards, [Bluetooth and Bluetooth Activity](bluetooth.md). Install [macwho](configuration.md#vendor-names-from-macwho) 0.7.0 or later to see what the devices are.
- **Bluetooth tracking is on.** It saves the devices around you, and every user of your Home Assistant can see them. [Turn it off](bluetooth.md#turning-it-off) if you don't want that.
- **German is new**, next to English and Russian.
- **The newer macwho is used** if there is one on the `PATH` and one in the configuration folder.

There was no 3.9.

## Upgrading to 3.8

Nothing needs changing. The Devices card has **Name it** and **Ignore** buttons on unknown devices, which only administrators see. Turn them off in the card's settings if you don't want them. After updating, refresh the page without the cache.

## Upgrading to 3.7

Nothing needs changing. The [dashboard cards](https://github.com/parvez/network_scanner#dashboard-cards) are available after a restart and a page refresh. Cards you made yourself keep working.

## Upgrading to 3.6

Nothing needs changing. Every device has a new `services` field; existing fields are unchanged, so dashboard cards keep working.

## Upgrading to 3.5

Nothing needs changing. Vendor names change only if you install [macwho](configuration.md#vendor-names-from-macwho).

## Upgrading to 3.4

Nothing needs changing. **Forget devices** is a new option under **Configure**. Nothing is deleted until you pick devices there.

## Upgrading to 3.3

Nothing needs changing. **Create presence trackers** is a new setting under **Configure > Settings**. It's on, so your trackers stay until you turn it off.

## Upgrading to 3.2

Nothing needs changing. What's new after updating:

- **A device tracker for each device in Known devices**, enabled and named after the device. Remove one by removing the device from **Known devices**, or, from 3.3, all of them with **Create presence trackers**.
- **`sensor.network_scanner_last_activity`**, empty until something happens.
- **New fields on every device** ([listed here](devices.md#device-fields)). Existing fields are unchanged, so dashboard cards keep working. The 24-hour history starts at the update, so `online_periods` and `uptime` cover less than a day at first.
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
