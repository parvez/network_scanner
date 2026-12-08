# New-device alerts and naming: design

- Date: 2026-12-08
- Status: draft, awaiting owner approval
- Target version: 2.1.0, released first as beta `v2.1.0-beta.1`

## Why

The owner wants to know when an unfamiliar device joins the LAN and to deal
with it on the spot by giving it a name, from the phone alert or from the
integration's settings, instead of hand-typing `MAC;name` lines into
**Configure > Known devices**.

Today:

- The integration has no alert support. The only workaround is a template
  automation that compares two consecutive scans, so a device that drops off
  Wi-Fi and comes back alerts again every time.
- Naming a device means copying its MAC from the device list into the Known
  devices text box.
- "Unknown" simply means "not in Known devices". Nothing remembers which
  devices have been seen before.

## Goals

1. **One alert per device**: the first time the integration ever sees a MAC
   that is not in Known devices, across restarts and reloads.
2. **Name from the phone alert**: a **Name it** button with a reply box. The
   reply is the name.
3. **Name from the settings**: pick an unknown device from a list (no MAC
   typing) and type a name.
4. **Naming writes to the existing Known devices list** as `MAC;name`. Being
   in that list is what makes a device known, so naming is also what takes it
   off the unknown list.

## Non-goals

- A type field when naming. Type stays optional and can still be added by
  editing the list.
- Dismissing or ignoring a device without naming it.
- Forgetting remembered devices or clearing the memory (other than when the
  entry is deleted).
- Alert channels other than the Home Assistant companion app. The event lets
  people build their own.
- Customizable alert wording.
- An entity or device_tracker per scanned device.

## Anti-goals (a failure even if it technically works)

- A flood of alerts right after updating, with every existing device "new".
- Naming that mangles the Known devices text: losing comments, blank lines,
  order, or other devices' lines.
- MAC addresses, names or hostnames from the memory leaking into diagnostics.
- Breaking existing setups: entity IDs, the `devices` attribute's keys and
  values, and the existing Configure fields all stay as they are.

## Constraints

- Home Assistant 2025.10+, as declared in `hacs.json`.
- Follow the integration's existing patterns: `DataUpdateCoordinator`,
  `OptionsFlowWithReload`, translated errors and exceptions, ruff, and
  `pytest-homeassistant-custom-component`.
- Known devices (the `devices` text option) stays the single source of names.
- Name rules match the list: required, stripped, and no `;` or line break
  (either would break the `MAC;name;type` format). MACs are normalized with
  `normalize_mac`.
- Only devices with a MAC address are remembered or alerted on, the same as
  only those are counted today.

## Approaches

- **A. Build it into the integration (chosen).** Persistent memory in Home
  Assistant's storage, an event, a settings screen, an action, and the
  phone alert. It is the only approach that meets all four
  goals.
- **B. Automations and helpers only, no code changes.** Helpers can't hold a
  long device memory reliably (an `input_text` holds 255 characters), and
  automations can't add a screen to the integration's settings. Rejected
  because it fails goal 3 and only partly meets goal 1.
- **C. An entity per device, like Home Assistant's `nmap_tracker`.** The
  entity registry would provide the memory, but it creates hundreds of
  entities over time, especially with phones that randomize their MAC, and it
  changes what this integration is. Rejected.

The owner chose "both" (phone alert and settings screen) and left the how to
Claude. Claude picked A.

Within A, there were two ways to deliver the phone alert:

- **A1. A blueprint** the owner imports and turns into an automation. Its
  wording is editable, but setup happens outside the integration, and the
  **Name it** button stops working after a timeout or a restart.
- **A2. Built into the integration (chosen by the owner).** A phone picker in
  Configure > Settings is the whole setup, and the reply is handled for as
  long as Home Assistant runs. The wording is fixed. The event remains for
  anyone who wants their own alert.

## Design

### 1. Device memory

- One `homeassistant.helpers.storage.Store` per config entry, key
  `network_scanner.<entry_id>`, version 1.
- For each MAC it keeps `first_seen`, `last_seen`, and the last `ip`,
  `vendor` and `hostname`.
- Loaded in `async_setup_entry` before the first scan starts.
- Updated after every successful scan and saved with a delayed save, so a
  scan does not cause an immediate disk write. A failed scan doesn't change
  the memory.
- Deleted in `async_remove_entry`.
- Entries are kept indefinitely, at roughly 150 bytes per device.

### 2. First run after installing or updating

If the entry has no stored memory yet, the first successful scan records
every device it finds **without firing any events**. Events fire from the
next scan on. This applies to a fresh install too. Devices already on the
network that are unknown still appear in the "Name a new device" list, so
they can be named.

### 3. Event `network_scanner_new_device`

- Fired once per MAC, the first time a scan finds it, if that MAC is not in
  Known devices. Several new devices in one scan fire several events.
- Event data: `config_entry_id`, `entry_title`, `mac`, `ip`, `vendor`,
  `hostname`.
- A MAC added to Known devices before it ever appears is remembered silently,
  with no event.
- A device that is removed from Known devices later becomes unknown again.
  It doesn't alert (it has been seen), but it shows up in the naming list.

### 4. Action `network_scanner.name_device`

- Fields: `mac` (required), `name` (required), `config_entry_id` (optional).
- Validation: the MAC must parse with `normalize_mac`. The name is stripped,
  must not be empty, and must not contain `;` or a line break. Failures raise
  `ServiceValidationError` with translated messages.
- Which entry it updates:
  1. The given `config_entry_id`, if any.
  2. Otherwise every loaded entry whose memory contains that MAC.
  3. Otherwise the only loaded entry, if there is exactly one.
  4. Otherwise an error asking for `config_entry_id`.
- Editing Known devices: if a line for that MAC exists, its name is replaced
  and its type kept. Otherwise `MAC;name` is appended at the end. Every other
  line (comments, blank lines, order, formatting) stays untouched. The MAC is
  written in the normalized `AA:BB:CC:DD:EE:FF` form.
- Side effect, intended: the same action can rename a known device.
- Registered once in `async_setup` (Home Assistant's rule for integration
  actions), with `services.yaml`, translations, and an icon in `icons.json`.

### 5. Settings screen

**Configure** opens a menu with two choices:

- **Settings**: today's form, with the same fields and behavior.
- **Name a new device**: a dropdown of this entry's unknown devices from its
  memory, most recently seen first, capped at 50. Each label shows vendor,
  hostname (if any), IP, MAC and when the device was last seen. Below it is a
  **Name** box. Submitting applies the same edit to Known devices as the
  action, and the entry reloads, as saving Settings does today. If there are
  no unknown devices, the step ends with a "no unknown devices to name"
  message.

Text sketch:

```
Name a new device
  Device   [ Apple · iPhone · 192.168.1.23 · AA:BB:…:EF · seen 5 min ago ▾ ]
  Name     [                                              ]
                                                        [ Submit ]
```

### 6. Phone alerts, built in

- **Setting:** Configure > Settings gets an optional field **Send new-device
  alerts to** (option `notify_devices`). It is a multi-select device selector
  limited to the `mobile_app` integration, empty by default. Empty means no
  alerts, including for entries upgraded from 2.0.
- **Sending:** for each `network_scanner_new_device` event, each chosen phone
  gets a notification through its `notify.mobile_app_*` action, resolved from
  the device when sending. A phone that no longer exists is skipped with a
  debug log.
- **Content:** the title is "New device on your network". The message has
  vendor, hostname (if any) and IP on one line and the MAC on the next. The
  notification has:
  - `tag` `network_scanner_<entry_id>_<mac>`, so it can be cleared later;
  - one action, **Name it**, with `behavior: textInput` and action ID
    `NETWORK_SCANNER_NAME_<entry_id>_<MAC without colons>`;
  - `url` (iOS) and `clickAction` (Android) set to
    `/config/integrations/integration/network_scanner`, so tapping the body
    opens the integration.
- **Replies:** one listener for `mobile_app_notification_action`, set up in
  `async_setup`, so it works whenever Home Assistant runs, including for
  alerts sent before a restart.
  - Action IDs with the prefix are matched to a loaded entry; unknown or
    deleted entries are ignored.
  - `reply_text` is stripped, and an empty reply does nothing. A `;` becomes
    `,` and line breaks become spaces, so the reply always fits the list
    format.
  - The name is saved through the same code as the action (section 4).
- **Clearing:** when a device is named by any path (a reply, the settings
  screen, or the action), its alert is cleared on every chosen phone by
  sending `clear_notification` with the same tag. That way two phones can't
  both name it.
- `manifest.json` gets `after_dependencies: ["mobile_app"]`.

### 7. Diagnostics

Add a `remembered_devices` count. No MACs, names or hostnames from the
memory.

### 8. Documentation, translations, version

- README: a new "New device alerts" section covering the phone setting, the
  settings screen, the action and the event, plus the known limits below.
  It is marked as beta until 2.1.0 is final.
- Translations for the menu, the new step, its errors, the action's fields
  and its exceptions.
- `manifest.json` version 2.1.0 (see Release).

## Tests

- First scan with no memory fires no events, and the memory then holds every
  device.
- A later scan with a new unknown MAC fires exactly one event with the right
  data. The next scan fires none.
- A new MAC that is already in Known devices fires no event.
- The memory survives a reload (via `hass_storage`), and a failed scan leaves
  it unchanged.
- Deleting the entry deletes its store.
- Action: appends a line; renaming keeps the type; comments and other lines
  are preserved; bad MACs and bad names are rejected; the entry-targeting
  rules hold.
- Options: the menu shows; the Settings step behaves as before; the naming
  step lists unknown devices newest first and saves the line; the step ends
  cleanly when there are none.
- Diagnostics include the count and no MACs from the memory.
- Alerts: a new unknown device notifies each chosen phone with the right
  title, message, tag and action. With no phones chosen, nothing is sent. A
  missing phone is skipped.
- Replies: a reply names the device. An empty reply does nothing. `;` and
  line breaks are replaced. Replies for unknown entries are ignored.
- Naming by any path clears the alert on every chosen phone.
- The Settings form saves and reloads with the new phone field, and an
  upgraded entry without the option works.

## Calls Claude made (the owner can overrule any)

- The first run is silent, with no alerts for devices already on the network.
- The memory is kept indefinitely and has no "forget" option.
- Naming is name-only, with no type field.
- The naming list shows at most the 50 most recently seen unknown devices.
- The action can also rename existing known devices, keeping their type.
- Without `config_entry_id`, the action updates every entry that remembers
  the MAC.
- Alerts are off until phones are chosen.
- Several phones can be chosen, and naming clears the alert on all of them.
- In a phone reply, `;` becomes `,` and line breaks become spaces, rather
  than rejecting the name.

## Left to the builder

- Whether the action applies the new name in place or reloads the entry.
  Either is fine, as long as the device list shows the new name right away.
- Exact dropdown label wording and time format.
- The store's save delay.

## Known limits

- Phones set to rotate their private Wi-Fi address show up as new devices
  each time their MAC changes.
- An alert can arrive up to one scan interval after the device joins.
- Two entries scanning overlapping ranges both alert for the same device.
- Alerts go only to phones with the Home Assistant app. Other channels
  (Telegram, Pushover and so on) need an automation on the event.

## Release

Ship as a beta first, the same way 2.0.0 was:

1. Build on branch `feature/new-device-alerts` and open a pull request to
   `main`.
2. Publish GitHub pre-release `v2.1.0-beta.1`, tagged on the branch, with
   `manifest.json` at `2.1.0`, as 2.0.0's betas did.
3. HACS users get it only after turning on **Show beta versions** for
   Network Scanner. Fixes ship as `v2.1.0-beta.2` and so on.
4. When the owner is happy, merge the pull request and release `v2.1.0`.

Pushing the branch, opening the pull request and publishing the pre-release
each need the owner's go-ahead at that point.
