# Active and Inactive Devices Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Split devices into an active list (the existing Devices sensor) and a new Inactive devices sensor for named devices that are away, add `status` and `last_seen` to every device, keep phones from flickering with a **Mark inactive after** grace period, and show both interval settings in minutes. Ship as `v3.0.0-beta.1`.

**Architecture:**
- **Lists:** after each successful scan, the coordinator builds both lists from three sources: that scan, the existing `DeviceMemory` (`last_seen` per MAC), and Known devices. They're stored on `ScanResult` (`devices` = active, `inactive`).
- **Name changes:** these rebuild both lists without a rescan.
- **Settings:** values stay stored in seconds. The options form converts to and from minutes.

**Tech Stack:** Python 3.13, Home Assistant custom integration (min 2025.10; tests on HA 2026.2.3 via `pytest-homeassistant-custom-component==0.13.316`), pytest, ruff.

**Spec:** `docs/superpowers/specs/2026-12-09-active-inactive-devices-design.md`

## Global Constraints

- **Storage:** options `scan_interval` and `inactive_after` are stored in **seconds**. The Settings form shows and takes **whole minutes**:
  - scan interval: 1–1440, step 1;
  - Mark inactive after: 5–1440, default 30.
- **No migration:** an entry without `inactive_after` behaves as 1800 seconds.
- **Active:** found in the latest successful scan, or `last_seen >= finished - inactive_after`.
- **Inactive:** only devices in Known devices that aren't active. Unknown devices never appear in it.
- **Device keys:** every device dict keeps `ip`, `mac`, `name`, `type`, `vendor`, `hostname`, and adds:
  - `status` (`"active"` / `"inactive"`);
  - `last_seen` (ISO 8601 string from `datetime.isoformat()`, or `None` for a named device never seen).
- **Entity IDs:** unchanged. The new sensor is `sensor.network_scanner_inactive_devices`: name "Inactive devices", unit "Devices", icon `mdi:lan-disconnect`, state class measurement, `devices` attribute unrecorded.
- **Version:** `manifest.json` `"version": "3.0.0"`.
- **Checks:** `ruff check custom_components tests` and `ruff format --check custom_components tests` pass. Run from the repo root with `. /home/claude/venv-ns/bin/activate`.

## Review Focus

1. **Entry upgraded from 2.x** (scan interval stored as 900 seconds, no `inactive_after`): Settings shows 15 and 30, and saving it unchanged stores 900 and 1800. Owner: Task 1.
2. **Stored scan interval that isn't whole minutes** (90 seconds): Settings shows 2, and saving it stores 120. Owner: Task 1.
3. **Naming between scans** (phone reply, action, Name a new device): moves a device between lists at once, without a scan. Owner: Task 3.
4. **First scan after updating** (memory still seeding): every active device still has a `last_seen` (the scan time), never `None`. Owner: Task 3.
5. **A failed scan after a good one:** both device sensors become unavailable, rather than showing stale lists. Owner: Task 4.

---

## File structure

| File | Change |
|---|---|
| `custom_components/network_scanner/const.py` | `CONF_INACTIVE_AFTER`, `DEFAULT_INACTIVE_AFTER`, `MIN_INACTIVE_AFTER`, `MAX_INACTIVE_AFTER` |
| `custom_components/network_scanner/config_flow.py` | Settings in minutes, the new field |
| `custom_components/network_scanner/memory.py` | `get`, `seen_since` |
| `custom_components/network_scanner/coordinator.py` | `ScanResult.inactive`, list building, grace |
| `custom_components/network_scanner/sensor.py` | `NetworkScannerInactiveDevicesSensor` |
| `custom_components/network_scanner/diagnostics.py` | `inactive_devices` count |
| `translations/en.json`, `icons.json`, `manifest.json`, `README.md` | Strings, icon, version, docs |
| `tests/test_config_flow.py`, `tests/test_memory.py`, `tests/test_init.py`; new `tests/test_presence.py` | Tests |

---

### Task 1: Settings in minutes, and Mark inactive after

**Files:**
- Modify: `const.py`, `config_flow.py` (`OPTIONS_SCHEMA`, `async_step_settings`), `translations/en.json`
- Test: `tests/test_config_flow.py`

**Interfaces:**
- Produces:
  - In `const.py`:
    - `CONF_INACTIVE_AFTER: Final = "inactive_after"`;
    - `DEFAULT_INACTIVE_AFTER: Final = 1800`;
    - `MIN_INACTIVE_AFTER: Final = 300`;
    - `MAX_INACTIVE_AFTER: Final = 86400` (all seconds).
  - `DEFAULT_OPTIONS` is unchanged. Readers use `.get(CONF_INACTIVE_AFTER, DEFAULT_INACTIVE_AFTER)`.
  - In `config_flow.py`:
    - `OPTIONS_SCHEMA`: `scan_interval` is a `NumberSelector(min=1, max=1440, step=1, unit_of_measurement="min", mode=BOX)` with default 15. It is followed by `vol.Required(CONF_INACTIVE_AFTER, default=30)`, a `NumberSelector(min=5, max=1440, step=1, unit_of_measurement="min", mode=BOX)`.
    - `def _options_in_minutes(options: Mapping[str, Any]) -> dict[str, Any]` returns `options` with both values as `round(seconds / 60)`. A missing `inactive_after` becomes 30.
    - It is used as the suggested values when the form first opens. A re-shown form keeps `user_input`.
    - On save, both are stored as `int(minutes) * 60`.
- `en.json` `options.step.settings`:
  - `data.scan_interval`: "Scan interval"
  - `data.inactive_after`: "Mark inactive after"
  - `data_description.scan_interval`: "Minutes between the end of one scan and the start of the next (1 to 1,440)."
  - `data_description.inactive_after`: "Minutes a device can go unseen before it counts as inactive, so phones that skip a scan don't flicker (5 to 1,440)."

- [ ] **Step 1: Update the existing options tests, then write the new failing tests.**
  - In `test_options_flow` and the 2.1.1 Settings tests, every submitted `CONF_SCAN_INTERVAL: 120` becomes `2`. Stored expectations stay `120`.
  - Expected saved options gain `CONF_INACTIVE_AFTER: 1800`, and `test_options_flow_clear_fields` gains it too.
  - `test_options_flow_errors` submits minutes.
  - New tests (`suggested(result)` returns `{str(key): key.description.get("suggested_value") for key in result["data_schema"].schema}`):

```python
async def test_settings_show_minutes(hass, fake_nmap, config_entry) -> None:   # Review Focus 1
    await setup_entry(hass, config_entry)            # stored scan_interval 900, no inactive_after
    result = await open_step(hass, config_entry, "settings")
    assert suggested(result)[CONF_SCAN_INTERVAL] == 15
    assert suggested(result)[CONF_INACTIVE_AFTER] == 30
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {CONF_SCAN_INTERVAL: 15, CONF_INACTIVE_AFTER: 30})
    await hass.async_block_till_done(wait_background_tasks=True)
    assert config_entry.options[CONF_SCAN_INTERVAL] == 900
    assert config_entry.options[CONF_INACTIVE_AFTER] == 1800

async def test_settings_save_minutes_as_seconds(hass, fake_nmap, config_entry) -> None:
    ...  # submit {CONF_SCAN_INTERVAL: 5, CONF_INACTIVE_AFTER: 15}
    assert config_entry.options[CONF_SCAN_INTERVAL] == 300
    assert config_entry.options[CONF_INACTIVE_AFTER] == 900

async def test_settings_round_odd_seconds(hass, fake_nmap, config_entry) -> None:  # Review Focus 2
    # options scan_interval 90 before setup (add_to_hass + async_update_entry + async_setup)
    assert suggested(result)[CONF_SCAN_INTERVAL] == 2
    ...  # submit suggested values unchanged
    assert config_entry.options[CONF_SCAN_INTERVAL] == 120

async def test_settings_inactive_after_minimum(hass, fake_nmap, config_entry) -> None:
    with pytest.raises(InvalidData):   # homeassistant.data_entry_flow.InvalidData
        await hass.config_entries.options.async_configure(
            result["flow_id"], {CONF_SCAN_INTERVAL: 15, CONF_INACTIVE_AFTER: 4})
```

- [ ] **Step 2: Run them and confirm they fail.** Run `pytest tests/test_config_flow.py -q`. Expected: the updated and new tests FAIL (the form still takes seconds, and `CONF_INACTIVE_AFTER` is missing).
- [ ] **Step 3: Implement the constants, the schema, `_options_in_minutes`, the save conversion and the strings.**
- [ ] **Step 4: Run the full suite and confirm it passes.** Run `pytest -q`. Expected: all PASS.
- [ ] **Step 5: Commit** with the message `Show scan interval in minutes and add Mark inactive after`.

---

### Task 2: Memory lookups

**Files:**
- Modify: `custom_components/network_scanner/memory.py`
- Test: `tests/test_memory.py`

**Interfaces:**
- Produces:
  - `DeviceMemory.get(self, mac: str) -> RememberedDevice | None`
  - `DeviceMemory.seen_since(self, cutoff: datetime) -> list[RememberedDevice]` returns devices with `last_seen >= cutoff`, most recently seen first.
  - Both build `RememberedDevice` the same way `unknown_devices` does. Factor out a private `_remembered(mac, stored)`.

- [ ] **Step 1: Write the failing tests.**

```python
async def test_get(hass, hass_storage) -> None:
    memory = await loaded_memory(hass)
    memory.record([dev(A, ip="192.168.1.9")], NOW)
    assert memory.get(A) == RememberedDevice(mac=A, ip="192.168.1.9", vendor="Unknown",
                                             hostname="", first_seen=NOW, last_seen=NOW)
    assert memory.get(B) is None

async def test_seen_since(hass, hass_storage) -> None:
    memory = await loaded_memory(hass)
    memory.record([dev(A)], NOW)
    memory.record([dev(B)], NOW + timedelta(minutes=10))
    memory.record([dev(C)], NOW + timedelta(minutes=20))
    assert [d.mac for d in memory.seen_since(NOW + timedelta(minutes=10))] == [C, B]
```

- [ ] **Step 2: Run them and confirm they fail.** Run `pytest tests/test_memory.py -q`. Expected: FAIL with AttributeError on `get`.
- [ ] **Step 3: Implement `get` and `seen_since`.**
- [ ] **Step 4: Run them and confirm they pass.** Run `pytest -q`. Expected: all PASS.
- [ ] **Step 5: Commit** with the message `Add memory lookups by MAC and by last seen`.

---

### Task 3: Active and inactive lists

**Files:**
- Modify: `custom_components/network_scanner/coordinator.py`
- Test: `tests/test_presence.py` (new)

**Interfaces:**
- Consumes: from Task 1, `CONF_INACTIVE_AFTER` and `DEFAULT_INACTIVE_AFTER`; from Task 2, `memory.get` and `memory.seen_since`.
- Produces:
  - `ScanResult` gains `inactive: list[dict[str, Any]]`, after `finished`. `devices` now means the active list.
  - The coordinator keeps the latest scan's described devices (before status) as `self._scanned: list[dict[str, Any]]`.
  - It reads `self.inactive_after = timedelta(seconds=entry.options.get(CONF_INACTIVE_AFTER, DEFAULT_INACTIVE_AFTER))`.
  - `def _build_lists(self, scanned: list[dict[str, Any]], now: datetime) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]` returns `(active, inactive)`:
    1. The `scanned` devices, in order, with `status="active"` and `last_seen=now.isoformat()`. The scan time is always used, never memory (Review Focus 4).
    2. Then `memory.seen_since(now - self.inactive_after)` for MACs not in `scanned`. Each entry takes `ip`, `vendor` and `hostname` from memory, and `name` and `type` from Known devices or `UNKNOWN_DEVICE` (the same rule as `_describe`). It gets `status="active"` and `last_seen=device.last_seen.isoformat()`.
    3. Inactive: every Known devices MAC not in active, with `status="inactive"`.
       - When `memory.get(mac)` exists: its `ip`, `vendor`, `hostname` and `last_seen.isoformat()`.
       - Otherwise: `ip=""`, `vendor=""`, `hostname=""` and `last_seen=None`.
       - Order: seen devices by `last_seen` with the newest first, then never-seen devices in Known devices order.
  - `_async_update_data` builds both lists with `now = finished`, after `memory.record`.
  - `async_apply_known_devices` rebuilds both lists from `self._scanned` and `self.data.finished`, and sets `self.data = replace(self.data, devices=active, inactive=inactive)`.

- [ ] **Step 1: Write the failing tests.**
  - Use `freezer` and `config_entry`. The fixture's Known devices name only `BC:14:14:F1:81:1B` (Brother Printer, at 192.168.1.10). The default hosts are `AA:BB:CC:00:00:01` and `AA:BB:CC:00:00:09`, and `192.168.1.2` has no MAC.
  - Helpers: `active(hass)` returns the Devices sensor's `devices` list, and `inactive(hass)` returns `hass.states.get("sensor.network_scanner_inactive_devices")`. Until Task 4 adds that sensor, read `config_entry.runtime_data.data.inactive` instead.
  - `named(entry, text)` sets Known devices before setup (`add_to_hass`, then `async_update_entry`, then `async_setup`).

```python
async def test_active_devices_have_status_and_last_seen(hass, fake_nmap, config_entry) -> None:  # Review Focus 4
    await setup_entry(hass, config_entry)
    finished = config_entry.runtime_data.data.finished
    assert {(d["status"], d["last_seen"]) for d in active(hass)} == {("active", finished.isoformat())}

async def test_device_stays_active_within_grace(hass, fake_nmap, config_entry, freezer) -> None:
    await setup_entry(hass, config_entry); first = config_entry.runtime_data.data.finished
    freezer.tick(timedelta(minutes=10)); del fake_nmap.hosts["192.168.1.10"]
    await rescan(hass, config_entry)
    printer = next(d for d in active(hass) if d["mac"] == "BC:14:14:F1:81:1B")
    assert printer["status"] == "active" and printer["last_seen"] == first.isoformat()
    assert printer["name"] == "Brother Printer" and printer["ip"] == "192.168.1.10"
    assert len(active(hass)) == 3

async def test_named_device_goes_inactive_after_grace(hass, fake_nmap, config_entry, freezer) -> None:
    await setup_entry(hass, config_entry); first = config_entry.runtime_data.data.finished
    del fake_nmap.hosts["192.168.1.10"]; freezer.tick(timedelta(minutes=31))
    await rescan(hass, config_entry)
    assert len(active(hass)) == 2
    assert config_entry.runtime_data.data.inactive == [{
        "ip": "192.168.1.10", "mac": "BC:14:14:F1:81:1B", "name": "Brother Printer",
        "type": "Printer", "vendor": <vendor from DEFAULT_HOSTS>, "hostname": <hostname from DEFAULT_HOSTS>,
        "status": "inactive", "last_seen": first.isoformat()}]

async def test_unknown_device_never_inactive(hass, fake_nmap, config_entry, freezer) -> None:
    await setup_entry(hass, config_entry)
    del fake_nmap.hosts["192.168.1.9"]; freezer.tick(timedelta(minutes=31))
    await rescan(hass, config_entry)
    assert "AA:BB:CC:00:00:09" not in {d["mac"] for d in active(hass)}
    assert config_entry.runtime_data.data.inactive == []

async def test_inactive_order_and_never_seen(hass, fake_nmap, config_entry, freezer) -> None:
    # Known devices: "11:22:33:44:55:66;Spare phone\naa:bb:cc:00:00:01;Router\nbc:14:14:f1:81:1b;Brother Printer;Printer"
    # remove router at t0+0 (after setup scan), printer one scan later, then tick past grace
    assert [d["mac"] for d in config_entry.runtime_data.data.inactive] == [
        "BC:14:14:F1:81:1B", "AA:BB:CC:00:00:01", "11:22:33:44:55:66"]
    assert config_entry.runtime_data.data.inactive[-1]["last_seen"] is None
    assert config_entry.runtime_data.data.inactive[-1]["ip"] == ""

async def test_grace_follows_setting(hass, fake_nmap, config_entry, freezer) -> None:
    # options inactive_after 300 before setup; remove printer; tick 6 min; rescan
    assert [d["mac"] for d in config_entry.runtime_data.data.inactive] == ["BC:14:14:F1:81:1B"]

async def test_naming_moves_device_without_rescan(hass, fake_nmap, config_entry) -> None:  # Review Focus 3
    await setup_entry(hass, config_entry); scans = len(fake_nmap.scans)
    config_entry.runtime_data.async_apply_known_devices({
        "BC:14:14:F1:81:1B": KnownDevice("Brother Printer", "Printer"),
        "11:22:33:44:55:66": KnownDevice("Spare phone", "")})
    assert [d["mac"] for d in config_entry.runtime_data.data.inactive] == ["11:22:33:44:55:66"]
    assert len(fake_nmap.scans) == scans
```

- [ ] **Step 2: Run them and confirm they fail.** Run `pytest tests/test_presence.py -q`. Expected: FAIL (`status` key missing, and `ScanResult` has no `inactive`).
- [ ] **Step 3: Implement the `ScanResult.inactive` field, `_build_lists`, `self._scanned`, `self.inactive_after`, and the rebuild in `async_apply_known_devices`.**
- [ ] **Step 4: Run the full suite and confirm it passes.** Run `pytest -q`. Expected: all PASS. The existing `test_apply_known_devices_without_rescan` still passes, because `name` and `type` behave as before.
- [ ] **Step 5: Commit** with the message `Track active and inactive devices with a grace period`.

---

### Task 4: Inactive devices sensor and diagnostics

**Files:**
- Modify: `sensor.py`, `diagnostics.py`, `translations/en.json` (`entity.sensor.inactive_devices.name`: "Inactive devices"), `icons.json` (`entity.sensor.inactive_devices.default`: `mdi:lan-disconnect`)
- Test: `tests/test_presence.py`, plus `tests/test_init.py` (`test_diagnostics`)

**Interfaces:**
- Consumes: from Task 3, `ScanResult.inactive`.
- Produces:
  - `class NetworkScannerInactiveDevicesSensor(NetworkScannerEntity, SensorEntity)` with key `"inactive_devices"`, `_attr_translation_key = "inactive_devices"`, unit "Devices", `SensorStateClass.MEASUREMENT`, and `_unrecorded_attributes = frozenset({ATTR_DEVICES})`.
  - `native_value` is `len(data.inactive)`, and `extra_state_attributes` is `{ATTR_DEVICES: data.inactive}`, both following the Devices sensor's `None` handling.
  - Diagnostics gain `"inactive_devices": len(coordinator.data.inactive) if coordinator.data else 0`.
  - The Task 3 tests switch from `runtime_data.data.inactive` to the sensor's state and `devices` attribute.

- [ ] **Step 1: Write the failing tests.**

```python
async def test_inactive_sensor(hass, fake_nmap, config_entry, freezer) -> None:
    ...  # printer gone past grace, as in test_named_device_goes_inactive_after_grace
    state = hass.states.get("sensor.network_scanner_inactive_devices")
    assert state.state == "1"
    assert state.attributes["unit_of_measurement"] == "Devices"
    assert [d["mac"] for d in state.attributes["devices"]] == ["BC:14:14:F1:81:1B"]

async def test_failed_scan_makes_both_lists_unavailable(hass, fake_nmap, config_entry) -> None:  # Review Focus 5
    await setup_entry(hass, config_entry)
    fake_nmap.scan_error = OSError("boom"); await rescan(hass, config_entry)
    assert hass.states.get("sensor.network_scanner_devices").state == "unavailable"
    assert hass.states.get("sensor.network_scanner_inactive_devices").state == "unavailable"
```

Also extend `test_diagnostics` with `assert diagnostics["inactive_devices"] == 0`.

- [ ] **Step 2: Run them and confirm they fail.** Run `pytest tests/test_presence.py tests/test_init.py -q`. Expected: the new tests FAIL (no entity, no diagnostics key).
- [ ] **Step 3: Implement the sensor, its registration in `async_setup_entry`, the strings, the icon and diagnostics.** Then switch the Task 3 helper `inactive()` to read the sensor.
- [ ] **Step 4: Run the full suite and confirm it passes.** Run `pytest -q`. Expected: all PASS.
- [ ] **Step 5: Commit** with the message `Add Inactive devices sensor`.

---

### Task 5: Version and README

**Files:** `manifest.json` (`"version": "3.0.0"`), `README.md`

- [ ] **Step 1: Update the README.**
  1. **Features:** add a "**New in 3.0:**" bullet about active and inactive devices and last seen, linking to `#active-and-inactive-devices`.
  2. **Changing settings:**
     - the scan interval is "1 minute to 1 day", in minutes;
     - add **Mark inactive after** (default 30 minutes): a device that stops answering stays active this long.
  3. **Entities:**
     - Devices now counts active devices, and its `devices` items gain `status` and `last_seen`;
     - add a row for `sensor.network_scanner_inactive_devices`.
  4. **New `## Active and inactive devices` section, after Entities:**
     - the active and inactive rule and the grace period;
     - that only named devices appear as inactive;
     - that `last_seen` is `null` for a named device never seen.
  5. **Displaying devices:**
     - give the Markdown and Flex Table examples a Last seen column;
     - add an Inactive devices example of each, pointing at the new sensor.
  6. **New `## Upgrading to 3.0` section, before "Upgrading to 2.0":**
     - no changes are needed;
     - the count now includes devices within the grace period;
     - the scan interval is shown in minutes, and a value that isn't whole minutes is rounded when you next save Settings;
     - there is a new sensor.
  7. **Troubleshooting:** add "A device shows inactive while it's on": raise **Mark inactive after**.
  8. **Known limits:** check that nothing contradicts the above.
- [ ] **Step 2: Verify.** Run `grep -n "seconds\|(60 to" README.md` and expect no settings text that still says seconds. Then run `python -c "import json; json.load(open('custom_components/network_scanner/manifest.json'))" && pytest -q`. Expected: no error, all PASS.
- [ ] **Step 3: Commit** with the message `Document active and inactive devices, version 3.0.0`.

---

### Task 6: Whole-branch verification and review

- [ ] **Step 1: Lint and test.** Run `ruff check custom_components tests && ruff format --check custom_components tests && pytest -q`. Expected: clean, all PASS.
- [ ] **Step 2: Check strings.** Run a script confirming:
  - the strings in `translations/en.json` match `icons.json` and the sensor translation keys;
  - every options `data` key has a `data_description`.
- [ ] **Step 3: Spec walk-through.** Check every section of the spec against the code, and fix any gaps.
- [ ] **Step 4: Fresh whole-branch review** on the review package, then the fix pass, as in 2.1.

---

### Task 7: Beta release (each step needs the owner's go-ahead)

- [ ] **Step 1: Push and open the pull request.** Push `feature/v3-active-inactive`, open a pull request to `main` through the REST API, and wait for CI to pass.
- [ ] **Step 2: Hand over the release form.** Give the owner a pre-filled link for pre-release `v3.0.0-beta.1`, targeting `feature/v3-active-inactive`, with `prerelease=1` and the notes. The notes say to turn on Network Scanner's **Pre-release** switch in HACS.
