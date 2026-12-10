# 3.2.0: presence entities, activity, ignore list, recognition — design

## Intent

The owner asked for every item on the "what else can we add" list in one
release: presence entities, back-after-a-while alerts, a New badge, an ignore
list, smarter recognition, a 24-hour uptime bar, an activity feed and
response times, plus three dashboard-card changes. Asked whether the uptime
bar and activity feed should cover named devices only (via Home Assistant's
History and Logbook) or every device, the owner chose **every device**, then
said to implement. Ships as 3.2.0, beta first (v3.2.0-beta.1), like 2.1 and 3.0.

## Goals

1. **Presence entities.** One `device_tracker` per device in Known devices,
   per entry: `home` while the device is in the active list, `not_home`
   otherwise. Attachable to people; Home Assistant's History and Logbook show
   them natively.
2. **Back-after-a-while.** Event `network_scanner_device_back` when a device
   that was inactive at the previous scan is found again, with how long it
   was away. Optional phone alert when it was away at least **Alert when back
   after** (new setting, seconds, 0 = off, the default).
3. **New badge data.** `first_seen` on every device, so cards can mark devices
   first seen in the last 24 hours.
4. **Ignore list.** Devices to hide: from both lists, counts, events, alerts,
   activity and the Name a new device list.
5. **Recognition.** For each device, the matching Home Assistant device (same
   MAC, added by any integration): `manufacturer`, `model`, `ha_name`, `kind`.
6. **Uptime, every device.** `online_periods` (last 24 h) and `uptime` (%).
7. **Activity, every device.** Recent new / back / left entries, kept across
   restarts, on a new sensor; the three events also appear in the Logbook.
8. **Response time.** `response_time` in ms from nmap's own measurement.
9. **README cards.** Search on both compact cards, amber status for devices
   kept active by the grace period, type pill, NEW badge, uptime bar,
   response time, recognized brand/model; an Activity card.

## Non-goals / anti-goals

- No custom JavaScript card. Cards stay Flex Table / Markdown examples.
- No port scans, no extra network probing. Response time comes from the scan
  nmap already runs.
- Nothing changes for existing dashboards and automations: all new data is
  additive fields; existing fields keep their meaning.
- Anti-goal: alert or event floods after a restart, reload or long outage.

## Findings that shaped it (recon, 2026-12-10)

- `nmap -sn` as root on a LAN reports `<times srtt="144" …>` (microseconds)
  per host in its XML (checked against a real gateway). python-nmap 0.7.1
  doesn't parse it, but `get_nmap_last_output()` returns the XML.
- Home Assistant's DHCP address data only has hostname + IP and is marked
  internal-only; zeroconf/SSDP data isn't keyed by MAC. The device registry
  (`CONNECTION_NETWORK_MAC`) is the supported source of brand/model/name.
- `ScannerEntity` (HA 2026.2): `unique_id` defaults to the MAC (collides
  between entries), entities are disabled by default unless a registry device
  has that MAC, and it attaches itself to such a device automatically.

## Decisions

### Device fields (both lists, additive)

| Field | Meaning |
|---|---|
| `first_seen` | First time any scan found it, ISO to the second; null if never seen |
| `in_latest_scan` | true if the latest scan found it (false: kept by the grace period, or inactive) |
| `response_time` | nmap's round-trip time in ms, 2 decimals; null unless in the latest scan and reported |
| `manufacturer`, `model`, `ha_name` | From the Home Assistant device with this MAC; null if none |
| `kind` | Main kind of that HA device from its entities' domains (Camera, Media player, Light…); null if none |
| `online_periods` | `[start, end]` pairs of when it was active in the last 24 h, oldest first, ISO to the second; an active device's last period ends at the scan time |
| `uptime` | % of the last 24 h it was active, one decimal; counted from when tracking started if that's later (first seen, or updating to 3.2); null if never seen |

Online periods use the same meaning of "active" as the lists: a period runs
from `online_since` to `last_seen` (or to now while active). Memory keeps
closed periods per device for 24 h, and `history_since` (when 3.2 started
keeping them).

### Events

- `network_scanner_new_device`: unchanged, plus `manufacturer`, `model`,
  `ha_name` (null when unrecognized). Ignored devices never fire it.
- `network_scanner_device_back`: a device found by this scan that wasn't in
  the previous scan's active list and had been seen before. Data:
  `config_entry_id`, `entry_title`, `mac`, `ip`, `name`, `type`, `vendor`,
  `hostname`, `away` (seconds since it was last seen), `last_seen` (that
  previous time).
- `network_scanner_device_left`: a device in the previous scan's active list
  that isn't active now. Data: same identity fields, `last_seen`,
  `online_since`.
- Back and left compare with the previous scan **since the entry started**.
  The first scan after a start, reload or Settings change fires neither
  (avoids floods after an outage). Documented as a known limit.

### Activity

- Memory keeps the newest 50 entries (`time`, `event` new/back/left, `mac`,
  `ip`, `away`), saved with the device memory.
- `new` entries: devices seen for the first time, named or not (after the
  memory is seeded).
- New sensor **Last activity** (`sensor.<entry>_last_activity`, timestamp of
  the newest entry) with an unrecorded `entries` attribute, newest first:
  `time`, `event`, `mac`, `ip`, `name`, `type`, `vendor`, `hostname`, `away`.
  Names are current names. Ignored devices' entries are left out.
- `logbook.py` describes the three events, so they show in the Logbook.

### Ignore list

- Option `ignored_devices`: one MAC per line, optionally `MAC;note`. Invalid
  lines are a form error, like Known devices.
- Known devices win: a MAC in both is shown normally.
- Ignored devices are still remembered, so un-ignoring doesn't make them new.
- Ways to ignore: Settings field; **Ignore** button on the new-device alert;
  `network_scanner.ignore_device` action (`mac`, optional
  `config_entry_id`, same entry targeting as `name_device`). The alert
  button and action apply at once (no reload) and clear the device's alert.
- Settings keeps MACs ignored from a phone while the form was open.

### Back alerts

- Setting **Alert when back after** (`back_alert_after`, 0–2,592,000 s,
  default 0 = off). Sent to the same phones as new-device alerts, when `away`
  is at least the setting. Title "Back on your network"; message
  "<name>, after <duration>" then vendor · hostname · IP. Own tag
  (`network_scanner_back_<entry>_<MAC digits>`), no buttons.

### Presence entities

- `device_tracker` platform, `ScannerEntity`, source type router.
- Unique ID `<entry_id>_<MAC>` (two entries can track the same device).
- Enabled by default (the owner named these devices on purpose).
- Name: the Known devices name (no device of our own; HA attaches the
  tracker to another integration's device with the same MAC, if any).
- `home` = in the active list. Before an entry's first scan finishes, from
  memory: last seen within Mark inactive after.
- Added live when a device is named; trackers of devices no longer in Known
  devices are removed from the entity registry when the entry sets up.

## Left to the builder

Helper module layout, exact `kind` priority list, duration wording details,
test file layout.
