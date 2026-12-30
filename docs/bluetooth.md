# Bluetooth tracking

Network Scanner lists the Bluetooth devices around you, and remembers which ones were there before. It's on by itself if Home Assistant has Bluetooth.

<picture>
  <source media="(prefers-color-scheme: light)" srcset="https://raw.githubusercontent.com/parvez/network_scanner/main/docs/images/bluetooth-tracking-light.png">
  <img alt="Two Bluetooth cards. The first lists a named desk light, a greenhouse sensor with its battery, temperature and humidity, and three AirTags with their battery levels. The second is a timeline of devices that came and went, with AirTags going from 2 to 3" src="https://raw.githubusercontent.com/parvez/network_scanner/main/docs/images/bluetooth-tracking.png" width="760">
</picture>

## What you need

- **Bluetooth in Home Assistant**, from an adapter or a Bluetooth proxy. If you added it after Network Scanner, restart Home Assistant.
- **[macwho](configuration.md#vendor-names-from-macwho)**, to know what the devices are. Version 0.6.0 gives the kind of device and its company. Version 0.7.0 adds battery levels, sensor readings and what each part of a packet says.

Then add the **Bluetooth** and **Bluetooth Activity** cards to a dashboard. Or add a view with both: under **Edit dashboard**, add a view, choose **⋮ > Edit in YAML** and paste this:

```yaml
title: Bluetooth
path: bluetooth
icon: mdi:bluetooth
type: masonry
cards:
  - type: tile
    entity: sensor.network_scanner_bluetooth_devices
    icon: mdi:bluetooth
  - type: custom:network-scanner-bluetooth-card
    title: Bluetooth
  - type: custom:network-scanner-bluetooth-activity-card
    title: Bluetooth activity
```

If your Home Assistant isn't in English, the sensor can have another name.

## Turning it off

Tracking saves the devices around you in Home Assistant, neighbors' included, and every user of your Home Assistant can see them. The [log](#the-log) also saves their details, which only administrators can see on the card. If you don't want that, go to **Settings > Devices & services > Network Scanner > Configure > Bluetooth** and turn off **Track Bluetooth devices**. The Bluetooth card then only shows what is nearby now, to administrators.

Turning it off removes its sensors and trackers. The names are kept.

To keep tracking without the log, turn off **Save details of every device** on the same screen. That deletes the log.

If you scan several networks, only the first one tracks Bluetooth, because all of them would hear the same devices. To use another one, turn it on there and off for the first.

## Followed or counted

What Network Scanner can do depends on the device's address:

| Address | Examples | What you get |
|---|---|---|
| **Public**: always the same | Lights, scales, printers, some speakers | Each device is followed by itself, like one on your network. You can name or ignore it. Two of the same kind have a row each. |
| **Random**: many change regularly | Phones, watches, AirTags, Tiles | Only how many there are of each kind, even if it's one. A new address looks like a new device. Give one a name to follow it by itself. |

If Home Assistant doesn't say which it is, as with some proxies, the address counts as random.

### Naming a device with a random address

Some devices keep their random address, such as many bikes, sensors and lights. Nothing they send says so for sure, so it's up to you: tap **Show** on the Bluetooth card until you see the device's details, then **Name it** below them. It then has its own row, history and presence tracker, and isn't counted with its kind any more.

If the address changes later, the name stops working: the device shows as inactive, and its new address is counted again. Phones, watches and AirTags do this regularly, so a name isn't much use for them.

To undo it, delete its line under **Configure > Bluetooth > Known Bluetooth devices**.

## On the card

The Bluetooth card gets two tabs:

- **Active**: devices heard in the last 10 minutes, with how long they've been there, and how many there are of each kind now. A battery level or reading is in the row if the device sends one. In a group, tap **Show** to see it for each device.
- **Inactive**: devices that haven't been heard for longer, and kinds of which none are left, with when they were last there.

**Name it** and **Ignore** work as on the Devices card, but **Ignore** is only for public addresses, and they use the separate lists under **Configure > Bluetooth**: **Known Bluetooth devices** (`MAC;name;type`) and **Ignored Bluetooth devices**.

The **Bluetooth Activity** card shows when a followed device was new, came back or left, and when a count changed, such as AirTag 2 → 3. A count has to stay different for 10 minutes to be listed. This is separate from your network's activity. Administrators see the log there instead.

Unnamed devices and kinds are forgotten after 7 days without a message.

## The log

For administrators, the **Bluetooth Activity** card is a record of every address that came or went, including phones, AirTags and others that are only counted elsewhere:

| Event | Meaning |
|---|---|
| **New** | An address that wasn't heard before. |
| **Back** | An address that was here earlier, and how long it was away. |
| **Left** | Nothing was heard from it for 10 minutes. It says how long the device was here. |
| **Already here** | It was nearby in the first 10 minutes of the log. |

Tap **Show** for everything that was known about the device at that moment: its address and address type, company, services, signal, battery level or readings, the raw packet and what it says, and which adapter heard it. The search box looks through names, types, companies, services and addresses in the whole log, and **Show older** goes further back.

- It keeps the newest 5,000 events, however old they are. In a busy place that can be a few days or less.
- A phone or tag that changes its address is a new device each time, so it's in the log often.
- Devices are looked at once a minute. One that is heard only briefly has just what it sent in that time.
- Ignored devices are hidden from it.
- It's saved in the `.storage` folder of your configuration, in `network_scanner.….bluetooth_log.db`, and is part of your backups. Deleting the Network Scanner entry deletes it.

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
- Network Scanner only listens. It never connects to a device, and can't tell where it is.
- Counts say how many there are, not whose they are. A neighbor's AirTag counts too.
- Bluetooth reaches only part of a house, and some devices stop sending while they're connected or asleep. So "inactive" doesn't always mean that a device is gone.
- When Home Assistant starts, devices it knew stay active for 10 minutes, to give it time to hear them.
- Signals, battery levels, readings and the raw data are only for administrators. They're saved only in the [log](#the-log), and aren't in the sensors.
