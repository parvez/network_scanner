# Configuration

Set up your networks, name your devices, and hide or forget the ones you don't care about.

## Adding a network

When you add the integration, enter:

- **IP range**: one or more IPv4 ranges separated by spaces, up to 65,536 addresses in total. For example `192.168.1.0/24`, `192.168.1.1-254`, or `10.100.1.0/24 10.1.1.0/24`. Your Home Assistant's own subnet is suggested.
- **Known devices** (optional): see below.

Add the integration again to scan another range separately. If the new range includes addresses another entry already scans, you're asked to confirm first, since those devices would be scanned twice and counted by both entries.

## Known devices

One device per line, as `MAC;name;type`. The type is optional, and lines starting with `#` are ignored. MAC addresses can be written with colons, dashes or no separators, in any case.

```plaintext
# Printers
bc:14:14:f1:81:1b;Brother Printer;Printer
B1-81-11-31-A1-B1;My iPhone;Phone
```

Devices that aren't in the list show as `Unknown Device`, except Home Assistant's own machine, which shows as `Home Assistant`.

## Changing settings

> **Where are the settings?** On the integration's page, not on the Network Scanner device page. Go to **Settings > Devices & services > Network Scanner** and choose **Configure** on the entry. From the device page, select **Network Scanner** in the **Service info** card to get to the integration's page.

**Configure** opens a menu:

- **Settings** changes the known devices, the [ignored devices](#ignoring-devices), the scan interval, **Mark inactive after**, extra nmap arguments, which phones get [new device alerts](alerts.md#new-device-alerts), **Alert when back after**, and **Create presence trackers**. Saving applies the change and starts a new scan.
  - **Scan interval**: seconds between scans, from 60 to 86,400 (1 day). The default is 900 (15 minutes).
  - **Mark inactive after**: how many seconds a device can go unseen before it counts as [inactive](devices.md#active-and-inactive-devices), from 300 (5 minutes) to 86,400 (1 day). Until you set it, it's 1,800 (30 minutes) or twice the scan interval, whichever is longer. Keep it longer than the scan interval: at the scan interval or shorter, a device that misses a single scan shows as inactive.
  - **Alert when back after**: also alert the chosen phones when a device comes back after being away at least this many seconds, up to 2,592,000 (30 days). For example 86,400 for a day. 0, the default, turns these alerts off. See [Back and left events](alerts.md#back-and-left-events).
  - **Create presence trackers**: on by default, giving each device in **Known devices** a [device tracker](devices.md#presence-entities). Turn it off if another integration, such as your router's, already tracks your devices. Turning it off removes Network Scanner's trackers and takes them off any people. The device lists, alerts and events keep working.
- **Name a new device** lists the unknown devices Network Scanner has seen, so you can name one without typing its MAC address.
- **Forget devices** deletes the unknown devices you pick from that list. See [Forgetting devices](#forgetting-devices).
- **Bluetooth** turns [Bluetooth tracking](bluetooth.md) on or off, and has its own lists of known and ignored devices. It's there if Home Assistant has Bluetooth.
- **Reconfigure** (in the ⋮ menu) changes the IP range.

Extra nmap arguments are added after `-sn` (ping scan), for example `-T4 --host-timeout 5s` to speed up scans of large ranges. Options that read or write files or run scripts aren't allowed.

## Ignoring devices

Ignored devices are hidden everywhere: from both lists and their counts, alerts, events, activity and **Name a new device**. Network Scanner still remembers them, so taking one off the list doesn't make it new again. A device that's also in **Known devices** is always shown.

There are three ways to ignore a device:

- **Ignore** on its new-device alert.
- **Configure > Settings > Ignored devices**: one MAC address per line, optionally followed by `;` and a note, such as `aa:bb:cc:00:00:09;Guest phone`. Lines starting with `#` are skipped. Delete a line to stop ignoring the device.
- The `network_scanner.ignore_device` action, with `mac` and an optional `config_entry_id`, chosen the same way as for [`name_device`](alerts.md#the-network_scannername_device-action):

  ```yaml
  action: network_scanner.ignore_device
  data:
    mac: "24:0A:C4:12:34:56"
  ```

The alert button and the action take effect at once, and clear the device's alerts from every phone.

## Forgetting devices

**Configure > Forget devices** lists every unknown device Network Scanner remembers. Tick the ones to delete, such as old visitors' phones, and submit. They're removed at once, with their activity, and their alerts are cleared from every phone. The other devices and your settings stay as they are. This can't be undone.

A forgotten device that's still on your network, or joins it again, is new: the next scan lists it and alerts you. To hide a device for good, [ignore it](#ignoring-devices) instead. To forget a named device, first remove it from **Known devices** in **Settings**.

## Vendor names from macwho

nmap's vendor list is only as new as your nmap. If [macwho](https://github.com/parvez/macwho) 0.2.0 or later is installed, Network Scanner uses its vendor names, and keeps nmap's for any device macwho can't name. Nothing changes without it.

The [Bluetooth card](cards.md#bluetooth) also uses it to name devices, and needs 0.6.0 or later. From 0.7.0 it shows battery levels and other values too.

It isn't included. Put it on the `PATH`, or in your Home Assistant configuration folder as `macwho`. If there is one in both places, the newer one is used. So if your Home Assistant came with an old macwho, a copy in the configuration folder replaces it. On Home Assistant OS, run this in a terminal add-on:

```sh
cd /config
case $(uname -m) in x86_64) arch=amd64 ;; aarch64) arch=arm64 ;; *) arch=armv7 ;; esac
curl -fL -o macwho https://github.com/parvez/macwho/releases/latest/download/macwho-linux-$arch && chmod +x macwho
```

The next scan uses it; no restart is needed. macwho goes online once a day to get its list. The list is downloaded; your devices' addresses and messages are not sent anywhere.
