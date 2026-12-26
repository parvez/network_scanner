# Dashboard card options

Network Scanner comes with three cards: **Tiles**, **Devices** and **Activity**. Everything here can be set in the card's own form; this page is for reference and for YAML.

The cards find Network Scanner's sensors by themselves, even if you've renamed them. If you scan several networks, they're shown together unless you pick one. Tapping **Active** or **Inactive** on the Tiles card switches every Devices card on the page.

| Option | Cards | Description |
|---|---|---|
| `title` | Devices, Activity | A title above the card. |
| `max_height` | Devices, Activity | Height in pixels after which the list scrolls. `0` for no limit. The default is 600 for Devices and 400 for Activity. |
| `default_tab` | Devices | `active` (the default) or `inactive`. |
| `show_tabs`, `show_search` | Devices | `false` to hide the tabs or the search box. |
| `show_actions` | Devices | `false` to hide **Name it** and **Ignore** on unknown devices. Only administrators see them. |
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

## If a card doesn't appear

1. Check that Network Scanner is 3.7.0 or later, and restart Home Assistant after updating. A quick reload isn't enough.
2. If **Add card** has two tabs, search under **By card**. Under **By entity**, pick one of Network Scanner's sensors (not its HACS update) and look under **Community**.
3. If a card doesn't appear, or looks out of date after an update, refresh the page without the cache (Ctrl+Shift+R, or Cmd+Shift+R on a Mac). In the Home Assistant app, close and reopen it, or reset the frontend cache in the app's settings.

## Naming and ignoring devices from the card

Unknown devices on the Devices card have two buttons, for administrators:

- **Name it** adds the device to **Known devices** under the name you type. It then gets a [presence tracker](devices.md#presence-entities), unless you've turned those off.
- **Ignore** hides the device from the lists, alerts and activity. To undo it, delete its line under **Configure > Settings > Ignored devices**.

## Languages

The cards use the language in your Home Assistant profile: English or Russian so far, and English for any other. Alerts and Activity entries use Home Assistant's own language, under **Settings > System > General**.

To add a language, translate two places:

- `custom_components/network_scanner/translations/en.json`, saved under the language's code, such as `de.json`.
- The `TEXTS` block at the top of `custom_components/network_scanner/www/network-scanner-cards.js`. Names of services, in `SERVICE_NAMES` below it, are optional.

To design your own cards instead, see [Make your own cards](custom-cards.md).
