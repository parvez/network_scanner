# Dashboard card options

Network Scanner comes with five cards: **Tiles**, **Devices**, **Activity**, [**Bluetooth**](#bluetooth) and [**Bluetooth Activity**](bluetooth.md). Everything here can be set in the card's own form; this page is for reference and for YAML.

The cards find Network Scanner's sensors by themselves, even if you've renamed them. If you scan several networks, they're shown together unless you pick one. Tapping **Active** or **Inactive** on the Tiles card switches every Devices card on the page.

| Option | Cards | Description |
|---|---|---|
| `title` | All but Tiles | A title above the card. |
| `max_height` | All but Tiles | Height in pixels after which the list scrolls. `0` for no limit. The default is 600, and 400 for the activity cards. |
| `default_tab` | Devices, Bluetooth | `active` (the default) or `inactive`. |
| `show_tabs` | Devices | `false` to hide the tabs. |
| `show_search` | Devices, Bluetooth, Bluetooth Activity | `false` to hide the search box. |
| `show_actions` | Devices, Bluetooth | `false` to hide **Name it** and **Ignore** on unknown devices. Only administrators see them. |
| `max_events` | Activity, Bluetooth Activity | How many events to show, up to 50. The default is 30. On the Bluetooth Activity card, administrators can show older ones with a button. |
| `group` | Bluetooth | `false` to give every device a row of its own. |
| `min_signal` | Bluetooth | The weakest signal to show, such as `-85`. Devices farther away are left out. |
| `network` | Tiles, Devices, Activity | The device ID of one Network Scanner entry, if you scan several networks. Easiest to pick in the form. |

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

```yaml
type: custom:network-scanner-bluetooth-activity-card
```

```yaml
type: custom:network-scanner-bluetooth-card
min_signal: -85
```

<a name="bluetooth"></a>

## The Bluetooth card

<picture>
  <source media="(prefers-color-scheme: light)" srcset="https://raw.githubusercontent.com/parvez/network_scanner/main/docs/images/bluetooth-light.png">
  <img alt="The Bluetooth card: a named desk light, a greenhouse sensor opened to show its battery, temperature, humidity and address, and a group of three AirTags" src="https://raw.githubusercontent.com/parvez/network_scanner/main/docs/images/bluetooth.png" width="460">
</picture>

The card lists the Bluetooth devices around you with their type, company and signal. Some also say how they are doing, such as an AirTag that is near its owner. Home Assistant receives these messages all the time, so there is no scan to wait for.

It needs:

- **Bluetooth in Home Assistant**, from an adapter or a Bluetooth proxy. Without it, the card isn't offered under **Add card**.
- **[macwho](configuration.md#vendor-names-from-macwho) 0.6.0 or later**, to say what a device is and who makes it. With 0.7.0 or later, the card also shows values that devices send, such as the battery level of an AirTag or the temperature of a [BTHome](https://bthome.io) sensor, and what each part of a packet says. Without it, the card shows only addresses, signals, the names that devices send themselves, and companies by number, such as "Company 0x004C".
- **An administrator**, for signals and details. Other users see only what [Bluetooth tracking](bluetooth.md) knows.

Good to know:

- The card updates every 5 seconds.
- Devices of the same kind share a row. Tap **Show** to see each one, and what it sends.
- "(likely)" means that only one source describes this kind of message.
- A company is the owner of a number in the message or address. It isn't always the maker: every Find My accessory uses Apple's number, for example.
- Phones, AirTags and many others change their address regularly. A new address looks like a new device.
- The active and inactive tabs, names and history come from [Bluetooth tracking](bluetooth.md). If you turn that off, the card shows only what is nearby now.

## If a card doesn't appear

1. Check that Network Scanner is 3.7.0 or later, and restart Home Assistant after updating. A quick reload isn't enough.
2. If **Add card** has two tabs, search under **By card**. Under **By entity**, pick one of Network Scanner's sensors (not its HACS update) and look under **Community**.
3. If a card doesn't appear, or looks out of date after an update, refresh the page without the cache (Ctrl+Shift+R, or Cmd+Shift+R on a Mac). In the Home Assistant app, close and reopen it, or reset the frontend cache in the app's settings.

## Naming and ignoring devices from the card

Unknown devices on the Devices card, and those with a fixed address on the Bluetooth card, have two buttons for administrators:

- **Name it** adds the device to **Known devices** under the name you type. It then gets a [presence tracker](devices.md#presence-entities), unless you've turned those off.
- **Ignore** hides the device from the lists, alerts and activity. To undo it, delete its line under **Configure > Settings > Ignored devices**.

On the Bluetooth card, devices with a random address have only **Name it**, at the end of their details. See [Followed or counted](bluetooth.md#followed-or-counted).

Bluetooth devices have [lists of their own](bluetooth.md#on-the-card), under **Configure > Bluetooth**.

## Languages

The cards use the language in your Home Assistant profile: English, German or Russian so far, and English for any other. Alerts and Activity entries use Home Assistant's own language, under **Settings > System > General**.

To add a language, translate two places:

- `custom_components/network_scanner/translations/en.json`, saved under the language's code, such as `fr.json`.
- The `TEXTS` block at the top of `custom_components/network_scanner/www/network-scanner-cards.js`. Names of services, in `SERVICE_NAMES` below it, and what macwho says about Bluetooth devices, in `MACWHO_TEXTS`, are optional.

To design your own cards instead, see [Make your own cards](custom-cards.md).
