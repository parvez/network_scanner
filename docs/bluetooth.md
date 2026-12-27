# Bluetooth tracking

The [Bluetooth card](cards.md#bluetooth) shows what is nearby now. Tracking also remembers what was there before. It's on by itself if Home Assistant has Bluetooth.

<picture>
  <source media="(prefers-color-scheme: light)" srcset="https://raw.githubusercontent.com/parvez/network_scanner/main/docs/images/bluetooth-tracking-light.png">
  <img alt="Two cards with Bluetooth tracking on. Bluetooth has an Active and an Inactive tab, devices with a 24-hour bar, and counts such as three AirTags. Bluetooth activity shows a light that left and came back, and AirTags going from 2 to 3" src="https://raw.githubusercontent.com/parvez/network_scanner/main/docs/images/bluetooth-tracking.png" width="760">
</picture>

It needs Bluetooth in Home Assistant, from an adapter or a Bluetooth proxy, and [macwho](configuration.md#vendor-names-from-macwho) 0.6.0 or later to know what the devices are. Version 0.7.0 adds battery levels and other values.

To see it, add the **Bluetooth** and **Bluetooth Activity** cards to a dashboard.

## Turning it off

Tracking saves the devices around you in Home Assistant, neighbors' included, and every user of your Home Assistant can see them. If you don't want that, go to **Settings > Devices & services > Network Scanner > Configure > Bluetooth** and turn off **Track Bluetooth devices**. The Bluetooth card then only shows what is nearby now, to administrators.

Turning it off removes its sensors and trackers. The names are kept.

If you scan several networks, only the first one tracks Bluetooth, because all of them would hear the same devices. To use another one, turn it on there and off for the first.

If you added Bluetooth to Home Assistant after Network Scanner, restart Home Assistant to start tracking.

## Followed or counted

What Network Scanner can do depends on the device's address:

| Address | Examples | What you get |
|---|---|---|
| **Public**: always the same | Lights, scales, printers, some speakers | Each device is followed by itself, like one on your network. You can name or ignore it. |
| **Random**: many change regularly | Phones, watches, AirTags, Tiles | Only how many there are of each kind, even if it's one. A new address looks like a new device, so following one makes no sense. |

If Home Assistant doesn't say which it is, as with some proxies, the address counts as random.

## On the card

The Bluetooth card gets two tabs:

- **Active**: devices heard in the last 10 minutes, with how long they've been there, and how many there are of each kind now.
- **Inactive**: devices that haven't been heard for longer, and kinds of which none are left, with when they were last there.

**Name it** and **Ignore** work as on the Devices card, but use the separate lists under **Configure > Bluetooth**: **Known Bluetooth devices** (`MAC;name;type`) and **Ignored Bluetooth devices**.

The **Bluetooth Activity** card shows when a followed device was new, came back or left, and when a count changed, such as AirTag 2 → 3. A count has to stay different for 10 minutes to be listed. This is separate from your network's activity.

Unnamed devices and kinds are forgotten after 7 days without a message.

## Entities

| Entity | What it is |
|---|---|
| `sensor.network_scanner_bluetooth_devices` | How many Bluetooth devices are nearby. The `devices` attribute lists the followed ones, and `kinds` the counted ones. |
| `sensor.network_scanner_bluetooth_activity` | When something last happened, with the newest entries in its `entries` attribute. |
| `sensor.network_scanner_…_nearby` | How many there are of a kind, for each one you pick under **Configure > Bluetooth > Count sensors**. |
| `device_tracker.…` | Home or away, for each named device. Off if you've turned off **Create presence trackers**. |

These update once a minute. Example: a message when an AirTag leaves, with a count sensor for AirTags:

```yaml
triggers:
  - trigger: numeric_state
    entity_id: sensor.network_scanner_airtag_nearby
    below: 1
    for: "00:10:00"
actions:
  - action: notify.notify
    data:
      message: No AirTag is nearby any more.
```

## Good to know

- There are no phone alerts for Bluetooth devices: anyone who walks by would set them off.
- A phone or tag that changes its address can count twice for up to 3 minutes.
- Counts say how many there are, not whose they are. A neighbor's AirTag counts too.
- Bluetooth reaches only part of a house, and some devices stop sending while they're connected or asleep. So "inactive" doesn't always mean that a device is gone.
- When Home Assistant starts, devices it knew stay active for 10 minutes, to give it time to hear them.
- Signals and the raw data are only for administrators.
