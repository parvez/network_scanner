# Network Scanner for Home Assistant

**See everything on your network, know when something new joins, and use it all in your automations.**

[![Release](https://img.shields.io/github/v/release/parvez/network_scanner?label=release)](https://github.com/parvez/network_scanner/releases/latest)
[![Tests](https://img.shields.io/github/actions/workflow/status/parvez/network_scanner/tests.yaml?branch=main&label=tests)](https://github.com/parvez/network_scanner/actions/workflows/tests.yaml)
[![Home Assistant 2025.10 or later](https://img.shields.io/badge/Home%20Assistant-2025.10%2B-blue)](#requirements)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)

<picture>
  <source media="(prefers-color-scheme: light)" srcset="https://raw.githubusercontent.com/parvez/network_scanner/main/docs/images/cards-light.png">
  <img alt="Network Scanner's dashboard cards: counts of active and inactive devices and a scan button; a list of devices with a printer opened to show its services; and a timeline of devices that joined, came back and left" src="https://raw.githubusercontent.com/parvez/network_scanner/main/docs/images/cards.png">
</picture>

*The cards that come with it, showing sample devices.*

- **Nothing extra to run.** No add-on, no account, no cloud. It scans from Home Assistant itself.
- **Set up in the UI.** Your network is suggested for you, and the first scan starts right away.
- **Dashboard cards included.** Pick them from **Add card**. No YAML and no other downloads.

[**Install it**](#installation) · [What you get](#what-you-get) · [Documentation](#documentation)

## What you get

### 📱 Know when something new joins

Get an alert on your phone the first time an unknown device appears, and answer it with a name or **Ignore**. Missed it? Do the same from the dashboard. You can also be told when a device comes back after being away. [Set up alerts](https://github.com/parvez/network_scanner/blob/main/docs/alerts.md#phone-alerts)

### 🔎 See what each device really is

Not just an IP address. Network Scanner also shows the vendor, response time, last 24 hours online, and the **services a device announces**: AirPlay, HomeKit, printing, Z-Wave JS and more. If Home Assistant already knows the device, its brand and model show too. [What it knows](https://github.com/parvez/network_scanner/blob/main/docs/devices.md)

### 📶 See the Bluetooth devices around you

AirTags and other trackers, headphones, TVs, fitness machines: a live list of what is nearby, what it is and who makes it. Needs Bluetooth in Home Assistant, and [macwho](https://github.com/parvez/network_scanner/blob/main/docs/configuration.md#vendor-names-from-macwho) for the names. [The Bluetooth card](https://github.com/parvez/network_scanner/blob/main/docs/cards.md#bluetooth)

Turn on **tracking** to also see what was there earlier, name devices, and use them for presence and automations. [Bluetooth tracking](https://github.com/parvez/network_scanner/blob/main/docs/bluetooth.md)

### 🏠 Use it for presence

Every device you name gets a tracker that's home or away. Add it to a person, or use it to turn off the lights when the last phone leaves. [Presence](https://github.com/parvez/network_scanner/blob/main/docs/devices.md#presence-entities)

### ⚡ Automate it

Events for new, returning and departed devices, a **Scan now** button, and actions to name or ignore a device. [Events and actions](https://github.com/parvez/network_scanner/blob/main/docs/alerts.md)

### 🧹 Keep it tidy

Ignore visitors' phones, forget old devices, and let a grace period stop sleeping phones from flickering in and out. [Settings](https://github.com/parvez/network_scanner/blob/main/docs/configuration.md)

## Dashboard cards

<a name="services-cards"></a>

Edit a dashboard, choose **Add card** and search for `Network Scanner`. If you see two tabs, use **By card**, or pick a Network Scanner sensor under **By entity** and look under **Community**.

![The Add card window with a search for "network", showing previews of the Activity, Devices and Tiles cards](https://raw.githubusercontent.com/parvez/network_scanner/main/docs/images/add-card.png)

| Card | What it shows |
|---|---|
| **Tiles** | Active and inactive counts, and a button to scan now. Tap a count to switch the Devices card. |
| **Devices** | Every device with an icon, status, 24-hour history and services, in active and inactive tabs with search. **Name it** and **Ignore** buttons on unknown devices. |
| **Activity** | A timeline of new, returning and departed devices. |
| **Bluetooth** | Bluetooth devices nearby, live: AirTags, trackers, headphones, TVs and more. For administrators, and only if Home Assistant has Bluetooth. [What it needs](https://github.com/parvez/network_scanner/blob/main/docs/cards.md#bluetooth) |
| **Bluetooth Activity** | A timeline of Bluetooth devices that came and went. Needs [Bluetooth tracking](https://github.com/parvez/network_scanner/blob/main/docs/bluetooth.md). |

They follow your theme and fit on a phone:

<img alt="The cards on a phone: tiles and devices on the left, the activity timeline on the right" src="https://raw.githubusercontent.com/parvez/network_scanner/main/docs/images/phone.png" width="560">

The Bluetooth card:

<picture>
  <source media="(prefers-color-scheme: light)" srcset="https://raw.githubusercontent.com/parvez/network_scanner/main/docs/images/bluetooth-light.png">
  <img alt="The Bluetooth card: Apple devices, a group of three AirTags opened to show which are near their owner, a Samsung home appliance, a fitness machine, a Find My accessory and a Tile" src="https://raw.githubusercontent.com/parvez/network_scanner/main/docs/images/bluetooth.png" width="460">
</picture>

With [Bluetooth tracking](https://github.com/parvez/network_scanner/blob/main/docs/bluetooth.md) on:

<picture>
  <source media="(prefers-color-scheme: light)" srcset="https://raw.githubusercontent.com/parvez/network_scanner/main/docs/images/bluetooth-tracking-light.png">
  <img alt="Two cards with Bluetooth tracking on. Bluetooth has an Active and an Inactive tab, devices with a 24-hour bar, and counts such as three AirTags. Bluetooth activity shows a light that left and came back, and AirTags going from 2 to 3" src="https://raw.githubusercontent.com/parvez/network_scanner/main/docs/images/bluetooth-tracking.png" width="760">
</picture>

[Card options](https://github.com/parvez/network_scanner/blob/main/docs/cards.md) · [Make your own cards](https://github.com/parvez/network_scanner/blob/main/docs/custom-cards.md)

## Installation

**With HACS**

1. Open **HACS**, search for **Network Scanner** and download it.
2. Restart Home Assistant.
3. Go to **Settings > Devices & services > Add integration** and choose **Network Scanner**.
4. Check the suggested IP range and submit. The first scan starts right away.

<details>
<summary><b>Without HACS</b></summary>

Copy `custom_components/network_scanner` into the `custom_components` folder of your Home Assistant configuration, then follow steps 2 to 4.

</details>

**Good first steps**

1. Add the [dashboard cards](#dashboard-cards), then use **Name it** on the devices you recognize.
2. Go to **Settings > Devices & services > Network Scanner > Configure**. Under **Settings**, pick the phones that get alerts.

### Requirements

- Home Assistant 2025.10 or later.
- The `nmap` program, which Home Assistant OS and the official container image include. nmap only sees MAC addresses when it runs as root on the same local network as your devices, as it does on Home Assistant OS. In Docker, use host networking.

<a name="vendor-names-from-macwho"></a>

Optional: [macwho](https://github.com/parvez/network_scanner/blob/main/docs/configuration.md#vendor-names-from-macwho), for more up-to-date vendor names, and to name Bluetooth devices.

## Documentation

| | |
|---|---|
| [Configuration](https://github.com/parvez/network_scanner/blob/main/docs/configuration.md) | Networks, naming devices, settings, ignoring and forgetting |
| [Devices, services and presence](https://github.com/parvez/network_scanner/blob/main/docs/devices.md) | Entities, every device field, services, trackers, activity |
| [Bluetooth tracking](https://github.com/parvez/network_scanner/blob/main/docs/bluetooth.md) | Following Bluetooth devices over time, naming and counting them |
| [Alerts, events and actions](https://github.com/parvez/network_scanner/blob/main/docs/alerts.md) | Phone alerts, events, and automation examples |
| [Dashboard card options](https://github.com/parvez/network_scanner/blob/main/docs/cards.md) | Settings for the included cards, and YAML |
| [Make your own cards](https://github.com/parvez/network_scanner/blob/main/docs/custom-cards.md) | Markdown and Flex Table examples to copy |
| [Upgrading](https://github.com/parvez/network_scanner/blob/main/docs/upgrading.md) | What changed in each version. From 1.x, [read this first](https://github.com/parvez/network_scanner/blob/main/docs/upgrading.md#upgrading-to-20) |
| [Troubleshooting](https://github.com/parvez/network_scanner/blob/main/docs/troubleshooting.md) | Missing devices, no alerts, slow scans |

## Privacy

Scanning happens on your own network, and the results stay in Home Assistant. The Bluetooth card shows what Home Assistant already receives, and saves nothing unless you turn on [Bluetooth tracking](https://github.com/parvez/network_scanner/blob/main/docs/bluetooth.md). Phone alerts are sent through the Home Assistant app. The diagnostics download leaves out names and MAC addresses, but includes IP addresses and vendors.

## Contributing

Ideas, bug reports and pull requests are welcome on [GitHub](https://github.com/parvez/network_scanner/issues). To report a security problem, please see [SECURITY.md](SECURITY.md) instead of opening an issue.

If Network Scanner is useful to you, a ⭐ helps others find it.

<details>
<summary><b>Development</b></summary>

```bash
python3.14 -m venv .venv && . .venv/bin/activate
pip install -r requirements_test.txt
pytest
```

`requirements_test.txt` tests against the newest Home Assistant that has a test package, currently 2026.10 (Python 3.14). `requirements_test_oldest.txt` tests against the oldest supported one, Home Assistant 2025.10 (Python 3.13). GitHub runs both for every change. Both files must ask for the same version of each package in `manifest.json`; `tests/test_requirements.py` checks this, so update all three together.

</details>
