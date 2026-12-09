# Active and inactive devices: design

- Date: 2026-12-09
- Status: agreed in conversation; the calls marked "Claude's call" are open to change
- Target version: 3.0.0, released first as beta `v3.0.0-beta.1`

> **Changed after review (owner's decision):** both settings are entered in **seconds**, not minutes. The scan interval stays as in 2.x (60 to 86,400). **Mark inactive after** takes 300 to 86,400, with a default of 1,800, or twice the scan interval if longer. This removes all minute conversion and rounding. Where this document says minutes for the settings, read seconds.

## Why

The owner wants to see which devices are on the network now and which aren't, and when each was last seen, as two separate lists on a dashboard.

Today:

- `sensor.network_scanner_devices` lists only the devices found in the latest scan. A device that goes offline just disappears.
- Since 2.1.0, a per-entry `DeviceMemory` already records `last_seen` for every MAC, but nothing exposes it.

## Goals

1. **An active list and an inactive list**, each usable as its own dashboard table without templates.
2. **Last seen for every device** in both lists.
3. **No flicker.** A device that skips a scan, such as a phone with Wi-Fi asleep, stays active for a grace period.
4. **Matching units.** The scan interval and the grace period are both set in minutes.

## Non-goals

- An on/off entity per device for automations (offered for later).
- Inactive entries for unknown devices.
- Presence history beyond `last_seen`.
- Changes to new-device alerts or naming.

## Anti-goals

- **Breaking existing dashboards.** The entity IDs and every existing key in the `devices` attribute stay as they are.
- **An inactive list that grows without limit** from visitors and rotating Wi-Fi addresses.
- **Phones flipping** between active and inactive on every scan.

## Approaches

| Approach | What it is | Verdict |
|---|---|---|
| **A. Two sensors (chosen by the owner)** | The existing sensor lists active devices. A new sensor lists inactive named devices. | Each dashboard table points at one sensor, and existing cards keep working. |
| B. One list with a `status` field | Separate tables need a template filter. | Rejected: Flex Table can't filter rows without templates. |
| C. One on/off entity per named device | Good for automations. | Rejected for now: adds an entity per device, and the owner wants lists. |

The grace period has two possible forms:

- **Minutes (chosen):** "Mark inactive after 30 minutes".
- Missed scans: "after N missed scans". Rejected because minutes are easier to understand.

The units have two possible forms:

- **Both settings in minutes (chosen).**
- Home Assistant's duration picker. Rejected because it's fiddlier for values that are almost always whole minutes.

## Design

### Settings (Configure › Settings)

**Scan interval**

- Shown and entered in **minutes**: 1 to 1440, step 1.
- Stored as today, in seconds under `scan_interval`, so nothing else changes. The form shows `round(seconds / 60)` and saves `minutes * 60`.
- A stored value that isn't a whole number of minutes, such as 90 s, stays as it is until the form is saved, then becomes the minutes shown.

**Mark inactive after (new)**

- Option `inactive_after`, stored in seconds.
- Shown and entered in minutes: 5 to 1440, default 30. An entry without the option uses the default.
- Applied from the next scan onwards. Saving reloads the entry, as all Settings do.

### Active and inactive

When a scan succeeds, with `now` as the time it finished, a device (MAC) is:

- **active** if the latest scan found it, or it was last seen within `inactive_after` of `now`;
- **inactive** otherwise.

**Active list:** the existing `sensor.network_scanner_devices`.

- Its state, the count, is the number of active devices.
- Its `devices` attribute holds the active devices with today's keys (`ip`, `mac`, `name`, `type`, `vendor`, `hostname`) plus:
  - `status`: `"active"`;
  - `last_seen`: an ISO 8601 UTC string.
- For devices found in the latest scan, the values come from that scan, as today.
- Devices kept active by the grace period take their last IP, vendor and hostname from memory, and their name and type from Known devices, or `Unknown Device`.
- Order:
  - the latest scan's devices first, in scan order as today;
  - then the grace-period devices, most recently seen first.

**Inactive list:** a new `sensor.network_scanner_inactive_devices`.

- Name "Inactive devices", unit "Devices", icon `mdi:lan-disconnect`, measurement state class.
- Its state is the number of inactive named devices.
- Its `devices` attribute has the same keys:
  - `status` is `"inactive"`;
  - `ip`, `vendor` and `hostname` are the last known values, or `""` if never seen;
  - `last_seen` is an ISO string, or `null` if never seen.
- Only devices in Known devices appear. Unknown devices never do.
- Order:
  - most recently seen first;
  - then never-seen devices in Known devices order.
- `devices` is an unrecorded attribute, like the active sensor's.

**Both lists:**

- They are recomputed at each successful scan, and when names change through naming (`async_apply_known_devices`), without a new scan.
- On a failed scan, both sensors are unavailable, as the Devices sensor is today.

### Memory

`DeviceMemory` gains two lookups:

- `get(mac) -> RememberedDevice | None`;
- `seen_since(cutoff: datetime) -> list[RememberedDevice]`, most recently seen first.

Nothing it stores changes.

### Diagnostics

Add an `inactive_devices` count.

### Version and docs

**Version 3.0.0.** It's a major version because:

- the Devices count now includes devices within the grace period;
- the scan interval is entered in minutes;
- there is a new sensor.

No configuration changes are needed.

**README:**

- **Features:** add "New in 3.0".
- **Entities:** document the new sensor and the `status` and `last_seen` keys.
- **Changing settings:** minutes, and **Mark inactive after**.
- **Displaying devices:** Markdown and Flex Table examples for both tables.
- **Upgrading to 3.0:** a new section.
- **Troubleshooting:** "A device shows inactive while it's on" (increase Mark inactive after).

### Release

Released the same way as 2.1:

1. Branch `feature/v3-active-inactive` and a pull request.
2. Pre-release `v3.0.0-beta.1`, published by the owner from a pre-filled link with **Set as a pre-release** ticked. HACS users opt in with Network Scanner's **Pre-release** switch.
3. After testing, the pull request is merged and `v3.0.0` is released.

## Claude's calls (open to change)

- Both settings are stored in seconds and shown in minutes, so stored data needs no migration.
- **Mark inactive after** ranges from 5 minutes to 1 day.
- Grace-period devices come after the latest scan's devices in the active list.
- Named devices that have never been seen appear in the inactive list, with `last_seen: null`.
- The inactive sensor's icon is `mdi:lan-disconnect`.

## Left to the builder

- Where the list-building code lives in the coordinator.
- Test structure.
