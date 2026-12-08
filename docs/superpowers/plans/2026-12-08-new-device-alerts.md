# New-Device Alerts and Naming Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Remember every device Network Scanner has seen, alert chosen phones once when an unknown device first appears, and let the owner name it from that alert, from a Configure screen, or with a `network_scanner.name_device` action. Ship it as beta `v2.1.0-beta.1`.

**Architecture:**
- **Memory:** a per-entry `DeviceMemory` (backed by Home Assistant's `Store`) records MACs after each successful scan. The coordinator fires `network_scanner_new_device` for MACs that are new and not in Known devices.
- **Alerts:** `alerts.py` listens to that event and notifies the phones chosen in options.
- **Naming:** `naming.py` writes a name into the Known devices text, applies it to the live device list without rescanning, and clears the alert. The action, the phone-reply listener and the options flow all use it.

**Tech Stack:** Python 3.13, Home Assistant custom integration (min 2025.10, tests on HA 2026.2.3 via `pytest-homeassistant-custom-component==0.13.316`), python-nmap, pytest, ruff.

**Spec:** `docs/superpowers/specs/2026-12-08-new-device-alerts-design.md`

## Global Constraints

- Home Assistant 2025.10+ (`hacs.json`). No new pip requirements.
- Known devices (option `devices`, `MAC;name;type` text) stays the single source of names; naming must leave every other line (comments, blank lines, order) untouched.
- Names: required, stripped, no `;` and no line break. MACs are normalized with `normalize_mac` (upper-case, colon-separated).
- Only devices with a MAC are remembered or alerted on.
- First successful scan of an entry with no stored memory fires no events.
- The `devices` attribute's keys/values, entity IDs and existing Configure fields stay unchanged.
- Diagnostics expose no MACs, names or hostnames from the memory.
- Alert text is fixed English: title `New device on your network`, button `Name it`.
- `manifest.json`: `"version": "2.1.0"`, `"after_dependencies": ["mobile_app"]`.
- Lint: `ruff check custom_components tests` and `ruff format --check custom_components tests` must pass (CI runs both).
- Run tests from the repo root with the venv active: `. /home/claude/venv-ns/bin/activate` (or create one: `python -m venv .venv && . .venv/bin/activate && pip install -r requirements_test.txt ruff`).

## Review Focus

1. **Reload within the save delay:** saving Configure right after a new device is seen must not alert for it again after the reload, because the memory is flushed on unload. Owner: Task 3.
2. **MACs unreadable at first:** if the first scans see no MACs (the missing-MAC repair) and later scans do, that must not flood alerts, because seeding waits for a scan with at least one device. Owners: Tasks 2 and 3.
3. **MAC spelled differently in the list:** naming a MAC written as `bc-14-14-f1-81-1b` renames that line rather than appending a duplicate. Owner: Task 1.
4. **A chosen phone that no longer exists, or whose notify call fails:** that phone is skipped and the others still get the alert, and the scan result still updates. Owner: Task 4.
5. **Two entries:** a reply goes to the entry in its action ID, and the action without `config_entry_id` updates every entry that remembers the MAC. Owner: Task 5.

---

## File structure

| File | Responsibility |
|---|---|
| `custom_components/network_scanner/const.py` (modify) | New option, event, action and storage constants |
| `custom_components/network_scanner/scanner.py` (modify) | `validate_device_name`, `set_device_name`: edits to the Known devices text |
| `custom_components/network_scanner/memory.py` (create) | `DeviceMemory`, `RememberedDevice`, `async_remove_memory` |
| `custom_components/network_scanner/coordinator.py` (modify) | Record scans in memory, fire the event, `async_apply_known_devices` |
| `custom_components/network_scanner/alerts.py` (create) | Phone notification build, send and clear; action-ID helpers |
| `custom_components/network_scanner/naming.py` (create) | `async_name_device`, reply listener, `clean_reply_name` |
| `custom_components/network_scanner/services.py` (create) | `network_scanner.name_device` registration and entry targeting |
| `custom_components/network_scanner/services.yaml` (create) | Action field definitions |
| `custom_components/network_scanner/config_flow.py` (modify) | Options menu, Settings step with phone picker, Name a new device step |
| `custom_components/network_scanner/__init__.py` (modify) | Wire memory, alerts, services and reply listener into setup/unload/remove |
| `custom_components/network_scanner/diagnostics.py` (modify) | `remembered_devices` count |
| `custom_components/network_scanner/translations/en.json`, `icons.json`, `manifest.json`, `README.md` (modify) | Strings, icon, version, docs |
| `tests/test_scanner.py`, `tests/test_init.py`, `tests/test_config_flow.py` (modify); `tests/test_memory.py`, `tests/test_alerts.py`, `tests/test_naming.py` (create) | Tests |

Constants added to `const.py` (each task adds the ones it uses; the full set is):

```python
CONF_NOTIFY_DEVICES: Final = "notify_devices"   # options; list of device IDs; absent == []
EVENT_NEW_DEVICE: Final = "network_scanner_new_device"
SERVICE_NAME_DEVICE: Final = "name_device"
ATTR_CONFIG_ENTRY_ID: Final = "config_entry_id"
ATTR_MAC: Final = "mac"
ATTR_NAME: Final = "name"
MAX_NAMEABLE_DEVICES: Final = 50
STORAGE_VERSION: Final = 1
STORAGE_SAVE_DELAY: Final = 30  # seconds
```

`CONF_NOTIFY_DEVICES` is **not** added to `DEFAULT_OPTIONS`: new, upgraded and migrated entries all read it with `.get(CONF_NOTIFY_DEVICES, [])`, so existing user-flow and migration tests keep their expectations.

---

### Task 1: Known-devices text helpers

**Files:**
- Modify: `custom_components/network_scanner/scanner.py` (after `parse_device_list`)
- Test: `tests/test_scanner.py`

**Interfaces:**
- Produces:
  - `validate_device_name(name: str) -> str | None`: the stripped name, or `None` if it's empty or contains `;`, `\n` or `\r`.
  - `set_device_name(text: str, mac: str, name: str) -> str`. `mac` is normalized and `name` already valid. Every non-comment line whose first field normalizes to `mac` becomes `<first field as written>;<name>` plus `;<type>` when that line had a non-empty third field. Fields are stripped. If no line matches, it appends `<mac>;<name>`, separated by one `\n` (no blank line added; the result has no trailing newline unless the input already had one, in which case it appends directly). All other lines, including comments that mention the MAC, are unchanged.

- [ ] **Step 1: Write the failing tests**

```python
NEW_MAC = "24:0A:C4:12:34:56"

@pytest.mark.parametrize(("name", "expected"), [
    ("  Kitchen plug ", "Kitchen plug"), ("", None), ("   ", None),
    ("a;b", None), ("a\nb", None), ("a\rb", None),
])
def test_validate_device_name(name: str, expected: str | None) -> None:
    assert validate_device_name(name) == expected

def test_set_device_name_appends() -> None:
    text = "# Printers\nbc:14:14:f1:81:1b;Brother Printer;Printer"
    assert set_device_name(text, NEW_MAC, "Kitchen plug") == (
        "# Printers\nbc:14:14:f1:81:1b;Brother Printer;Printer\n24:0A:C4:12:34:56;Kitchen plug"
    )

def test_set_device_name_empty_and_trailing_newline() -> None:
    assert set_device_name("", NEW_MAC, "Plug") == "24:0A:C4:12:34:56;Plug"
    assert set_device_name("aa:bb:cc:00:00:09;Phone\n", NEW_MAC, "Plug") == (
        "aa:bb:cc:00:00:09;Phone\n24:0A:C4:12:34:56;Plug"
    )

def test_set_device_name_renames_in_place() -> None:
    text = "# bc:14:14:f1:81:1b;Old\nBC-14-14-F1-81-1B ; Old name ; Printer\n\naa:bb:cc:00:00:09;Phone"
    assert set_device_name(text, "BC:14:14:F1:81:1B", "Brother") == (
        "# bc:14:14:f1:81:1b;Old\nBC-14-14-F1-81-1B;Brother;Printer\n\naa:bb:cc:00:00:09;Phone"
    )
    assert set_device_name("aa:bb:cc:00:00:09;Phone", "AA:BB:CC:00:00:09", "Ana") == (
        "aa:bb:cc:00:00:09;Ana"
    )
```

- [ ] **Step 2: Run them and confirm they fail.** Run `pytest tests/test_scanner.py -k "device_name" -v`. Expected: FAIL with ImportError on `validate_device_name`.
- [ ] **Step 3: Implement `validate_device_name` and `set_device_name` in `scanner.py`.**
- [ ] **Step 4: Run them and confirm they pass.** Run `pytest tests/test_scanner.py -v`. Expected: all PASS.
- [ ] **Step 5: Commit.**

```bash
git add custom_components/network_scanner/scanner.py tests/test_scanner.py
git commit -m "Add helpers to name a device in the known devices list"
```

---

### Task 2: Device memory

**Files:**
- Create: `custom_components/network_scanner/memory.py`
- Modify: `custom_components/network_scanner/const.py` (add `MAX_NAMEABLE_DEVICES`, `STORAGE_VERSION`, `STORAGE_SAVE_DELAY`)
- Test: `tests/test_memory.py`

**Interfaces:**
- Consumes: the device dicts from `NetworkScannerCoordinator._describe`, with keys `ip`, `mac`, `name`, `type`, `vendor` and `hostname`.
- Produces:
  - `@dataclass(frozen=True, slots=True) class RememberedDevice` with fields `mac: str`, `ip: str`, `vendor: str`, `hostname: str`, `first_seen: datetime` and `last_seen: datetime`.
  - `class DeviceMemory`:
    - `__init__(self, hass: HomeAssistant, entry_id: str) -> None` uses `Store(hass, STORAGE_VERSION, f"{DOMAIN}.{entry_id}")`.
    - `async def async_load(self) -> None`
    - `def record(self, devices: list[dict[str, Any]], now: datetime) -> list[str]` returns the MACs seen for the first time, in scan order. It returns `[]` until the memory is seeded. A memory loaded with no stored data is seeded by the first `record` call that has at least one device. It updates `first_seen` (new MACs only), `last_seen`, `ip`, `vendor` and `hostname`, then calls `async_delay_save(..., STORAGE_SAVE_DELAY)`.
    - `def unknown_devices(self, known: Container[str], limit: int = MAX_NAMEABLE_DEVICES) -> list[RememberedDevice]` returns MACs not in `known`, sorted by `last_seen` with the newest first, at most `limit`.
    - `def __contains__(self, mac: object) -> bool` and `def __len__(self) -> int`
    - `async def async_save(self) -> None` writes immediately and cancels any pending delayed save.
  - `async def async_remove_memory(hass: HomeAssistant, entry_id: str) -> None`
  - Stored format: `{"devices": {mac: {"ip", "vendor", "hostname", "first_seen", "last_seen"}}}`, with times as ISO strings.

- [ ] **Step 1: Write the failing tests** (`dev(mac, ip="192.168.1.9", vendor="Unknown", hostname="")` is a local helper returning a device dict; `NOW = datetime(2026, 12, 8, 12, 0, tzinfo=UTC)`; MACs `A`, `B`, `C` are distinct normalized MACs)

```python
async def test_first_record_is_silent(hass, hass_storage) -> None:
    memory = DeviceMemory(hass, "entry1"); await memory.async_load()
    assert memory.record([dev(A)], NOW) == []
    assert A in memory and len(memory) == 1
    assert memory.record([dev(A), dev(B)], NOW + timedelta(minutes=1)) == [B]
    assert memory.record([dev(A), dev(B)], NOW + timedelta(minutes=2)) == []

async def test_empty_scans_do_not_seed(hass, hass_storage) -> None:   # Review Focus 2
    memory = DeviceMemory(hass, "entry1"); await memory.async_load()
    assert memory.record([], NOW) == []
    assert memory.record([dev(A)], NOW) == []
    assert memory.record([dev(A), dev(B)], NOW) == [B]

async def test_memory_persists(hass, hass_storage) -> None:
    first = DeviceMemory(hass, "entry1"); await first.async_load()
    first.record([dev(A, vendor="Espressif Inc.")], NOW); await first.async_save()
    assert hass_storage["network_scanner.entry1"]["data"]["devices"][A]["vendor"] == "Espressif Inc."
    second = DeviceMemory(hass, "entry1"); await second.async_load()
    assert A in second
    assert second.record([dev(A), dev(C)], NOW) == [C]   # stored data exists: not silent

async def test_seen_times(hass, hass_storage) -> None:
    memory = DeviceMemory(hass, "entry1"); await memory.async_load()
    memory.record([dev(A, ip="192.168.1.9")], NOW)
    memory.record([dev(A, ip="192.168.1.50")], NOW + timedelta(hours=1))
    assert memory.unknown_devices(set()) == [RememberedDevice(
        mac=A, ip="192.168.1.50", vendor="Unknown", hostname="",
        first_seen=NOW, last_seen=NOW + timedelta(hours=1))]

async def test_unknown_devices_newest_first_and_capped(hass, hass_storage) -> None:
    memory = DeviceMemory(hass, "entry1"); await memory.async_load()
    macs = [f"AA:BB:CC:00:00:{i:02X}" for i in range(60)]
    for i, mac in enumerate(macs):
        memory.record([dev(mac)], NOW + timedelta(minutes=i))
    result = memory.unknown_devices({macs[59]})
    assert len(result) == 50
    assert [d.mac for d in result[:2]] == [macs[58], macs[57]]

async def test_remove_memory(hass, hass_storage) -> None:
    memory = DeviceMemory(hass, "entry1"); await memory.async_load()
    memory.record([dev(A)], NOW); await memory.async_save()
    await async_remove_memory(hass, "entry1")
    assert "network_scanner.entry1" not in hass_storage
```

- [ ] **Step 2: Run them and confirm they fail.** Run `pytest tests/test_memory.py -v`. Expected: FAIL with ModuleNotFoundError on `custom_components.network_scanner.memory`.
- [ ] **Step 3: Implement `memory.py` and the three constants.**
- [ ] **Step 4: Run them and confirm they pass.** Run `pytest tests/test_memory.py -v`. Expected: all PASS.
- [ ] **Step 5: Commit.**

```bash
git add custom_components/network_scanner/memory.py custom_components/network_scanner/const.py tests/test_memory.py
git commit -m "Add a persistent memory of devices each entry has seen"
```

---

### Task 3: Record scans and fire the new-device event

**Files:**
- Modify: `custom_components/network_scanner/coordinator.py`, `__init__.py`, `diagnostics.py`, `const.py` (add `EVENT_NEW_DEVICE`)
- Test: `tests/test_init.py`

**Interfaces:**
- Consumes: `DeviceMemory`, `async_remove_memory` (Task 2).
- Produces:
  - `NetworkScannerCoordinator.__init__(self, hass, entry, scanner, known_devices, memory: DeviceMemory)`, with a public `self.memory`.
  - `_async_update_data` calls `self.memory.record(devices, finished)` after a successful scan. For each returned MAC not in `self.known_devices`, it calls `self.hass.bus.async_fire(EVENT_NEW_DEVICE, {"config_entry_id", "entry_title", "mac", "ip", "vendor", "hostname"})`, with values from that device's dict and `entry_title = entry.title`. Failed scans don't touch memory.
  - `@callback def async_apply_known_devices(self, known_devices: dict[str, KnownDevice]) -> None` stores the new mapping. If `self.data` isn't `None`, it replaces `self.data` with a copy whose devices have `name`/`type` recomputed (same rules as `_describe`) and calls `self.async_update_listeners()`. It doesn't scan and doesn't reschedule.
  - `async_setup_entry`: builds `DeviceMemory(hass, entry.entry_id)`, awaits `async_load()` before creating the coordinator, then passes it in.
  - `async_unload_entry`: after platforms unload successfully, `await entry.runtime_data.memory.async_save()` (Review Focus 1).
  - `async_remove_entry`: also `await async_remove_memory(hass, entry.entry_id)`.
  - Diagnostics: top-level `"remembered_devices": len(coordinator.memory)`.

- [ ] **Step 1: Write the failing tests.** `NEW_MAC = "24:0A:C4:12:34:56"`. `add_new_host(fake_nmap)` sets `fake_nmap.hosts["192.168.1.47"] = host("192.168.1.47", NEW_MAC, "Espressif Inc.")`. `rescan(hass, entry)` is `await entry.runtime_data.async_refresh(); await hass.async_block_till_done()`.

```python
async def test_new_device_event(hass, fake_nmap, config_entry) -> None:
    events = async_capture_events(hass, EVENT_NEW_DEVICE)
    await setup_entry(hass, config_entry)
    assert events == []
    add_new_host(fake_nmap); await rescan(hass, config_entry)
    assert [e.data for e in events] == [{
        "config_entry_id": config_entry.entry_id, "entry_title": IP_RANGE,
        "mac": NEW_MAC, "ip": "192.168.1.47", "vendor": "Espressif Inc.", "hostname": ""}]
    await rescan(hass, config_entry)
    assert len(events) == 1

async def test_new_known_device_has_no_event(hass, fake_nmap, config_entry) -> None:
    # options devices gains f"\n{NEW_MAC};Plug" before setup
    ...; assert events == []

async def test_reload_does_not_realert(hass, fake_nmap, config_entry) -> None:  # Review Focus 1
    ...; add_new_host(fake_nmap); await rescan(hass, config_entry)
    await hass.config_entries.async_reload(config_entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert len(events) == 1

async def test_unreadable_macs_then_fixed_no_flood(hass, fake_nmap, config_entry) -> None:  # Review Focus 2
    fake_nmap.hosts = {"192.168.1.1": host("192.168.1.1"), "192.168.1.9": host("192.168.1.9")}
    await setup_entry(hass, config_entry)
    fake_nmap.hosts = dict(DEFAULT_HOSTS); await rescan(hass, config_entry)
    assert events == []
    add_new_host(fake_nmap); await rescan(hass, config_entry)
    assert [e.data["mac"] for e in events] == [NEW_MAC]

async def test_failed_scan_leaves_memory(hass, fake_nmap, config_entry) -> None:
    await setup_entry(hass, config_entry); add_new_host(fake_nmap)
    fake_nmap.scan_error = OSError("boom"); await rescan(hass, config_entry)
    assert NEW_MAC not in config_entry.runtime_data.memory

async def test_remove_entry_deletes_memory(hass, hass_storage, fake_nmap, config_entry) -> None:
    await setup_entry(hass, config_entry)
    await hass.config_entries.async_remove(config_entry.entry_id); await hass.async_block_till_done()
    assert f"network_scanner.{config_entry.entry_id}" not in hass_storage

async def test_apply_known_devices_without_rescan(hass, fake_nmap, config_entry) -> None:
    await setup_entry(hass, config_entry); scans = len(fake_nmap.scans)
    config_entry.runtime_data.async_apply_known_devices({"AA:BB:CC:00:00:09": KnownDevice("Phone", "")})
    devices = hass.states.get(DEVICES_SENSOR).attributes["devices"]
    assert {d["mac"]: (d["name"], d["type"]) for d in devices}["AA:BB:CC:00:00:09"] == ("Phone", "")
    assert {d["mac"]: d["name"] for d in devices}["BC:14:14:F1:81:1B"] == "Unknown Device"
    assert len(fake_nmap.scans) == scans
```

Also extend `test_diagnostics` with `assert diagnostics["remembered_devices"] == 3`.

- [ ] **Step 2: Run them and confirm they fail.** Run `pytest tests/test_init.py -v`. Expected: the new tests FAIL (no `EVENT_NEW_DEVICE` / `memory`), and existing tests still PASS.
- [ ] **Step 3: Implement the coordinator, setup, unload, remove and diagnostics changes listed in Interfaces.**
- [ ] **Step 4: Run the tests and confirm they pass.** Run `pytest -q`. Expected: all PASS, with no lingering-timer errors. If teardown reports the Store's delayed save as a lingering timer, unload the entry at the end of the affected tests.
- [ ] **Step 5: Commit.**

```bash
git add custom_components/network_scanner tests/test_init.py
git commit -m "Fire network_scanner_new_device the first time a device appears"
```

---

### Task 4: Phone alerts

**Files:**
- Create: `custom_components/network_scanner/alerts.py`
- Modify: `custom_components/network_scanner/__init__.py` (subscribe per entry), `const.py` (add `CONF_NOTIFY_DEVICES`)
- Modify: `tests/conftest.py` (add the `phone` fixture)
- Test: `tests/test_alerts.py`

**Interfaces:**
- Consumes: `EVENT_NEW_DEVICE` event data (Task 3).
- Produces (all in `alerts.py`):
  - Constants: `NOTIFICATION_TITLE = "New device on your network"`, `INTEGRATION_PAGE = "/config/integrations/integration/network_scanner"`, `ACTION_PREFIX = "NETWORK_SCANNER_NAME_"`, `NOTIFY_ACTION_EVENT = "mobile_app_notification_action"`.
  - `def alert_tag(entry_id: str, mac: str) -> str` returns `f"network_scanner_{entry_id}_{mac}"`.
  - `def action_id(entry_id: str, mac: str) -> str` returns `f"{ACTION_PREFIX}{entry_id}_{mac.replace(':', '')}"`.
  - `def parse_action_id(action: object) -> tuple[str, str] | None` returns `(entry_id, normalized mac)`. It returns `None` for anything without the prefix, without a `_` separator, or whose last part isn't a valid MAC. Entry IDs have no `_`; split on the last `_`.
  - `def alert_message(data: Mapping[str, Any]) -> str` returns `" · ".join(vendor, hostname if non-empty, ip) + "\n" + mac`.
  - `def notify_service_for_device(hass: HomeAssistant, device_id: str) -> str | None`. It finds the device in the device registry, then its `mobile_app` config entry, and builds `f"mobile_app_{slugify(entry.data['device_name'])}"`. It returns that only if `hass.services.has_service("notify", ...)`, otherwise `None`. It doesn't import `homeassistant.components.mobile_app`.
  - `async def async_send_alerts(hass: HomeAssistant, entry: NetworkScannerConfigEntry, data: Mapping[str, Any]) -> None`. For each ID in `entry.options.get(CONF_NOTIFY_DEVICES, [])`, it calls `notify.<service>` with `blocking=True` and the payload below. An unresolved phone gets a debug log and is skipped. A `HomeAssistantError` gets a warning log, and the loop continues.
  - `async def async_clear_alerts(hass: HomeAssistant, entry: NetworkScannerConfigEntry, mac: str) -> None` sends the same loop with `{"message": "clear_notification", "data": {"tag": alert_tag(...)}}`.
  - `@callback def async_listen_for_new_devices(hass: HomeAssistant, entry: NetworkScannerConfigEntry) -> CALLBACK_TYPE` listens to `EVENT_NEW_DEVICE` for this entry's `config_entry_id` and calls `async_send_alerts`. `async_setup_entry` registers it with `entry.async_on_unload(...)`.
- Exact alert payload:

```python
{"title": "New device on your network", "message": alert_message(data),
 "data": {"tag": alert_tag(entry_id, mac), "url": INTEGRATION_PAGE, "clickAction": INTEGRATION_PAGE,
          "actions": [{"action": action_id(entry_id, mac), "title": "Name it", "behavior": "textInput",
                       "textInputButtonTitle": "Save", "textInputPlaceholder": "Device name"}]}}
```

- [ ] **Step 1: Add the `phone` fixture to `conftest.py`.** It's an async fixture returning `(device_id, calls)`. It does three things:
  - adds `MockConfigEntry(domain="mobile_app", data={"device_name": "Pixel 8"})`;
  - creates its device with `dr.async_get(hass).async_get_or_create(config_entry_id=..., identifiers={("mobile_app", "pixel-8")})`;
  - sets `calls = async_mock_service(hass, "notify", "mobile_app_pixel_8")`.
  Also add `entry_with_phones(entry: MockConfigEntry, phone_ids: list[str]) -> MockConfigEntry` to `conftest.py`. It returns a **new** `MockConfigEntry` with the same domain, version, title, unique_id and data, and `options={**entry.options, CONF_NOTIFY_DEVICES: phone_ids}`. Tests rebind `config_entry = entry_with_phones(config_entry, [...])` before `setup_entry`. Then write the failing tests.

```python
async def test_alert_sent(hass, fake_nmap, config_entry, phone) -> None:
    phone_id, calls = phone
    config_entry = entry_with_phones(config_entry, [phone_id]); await setup_entry(hass, config_entry)
    add_new_host(fake_nmap); await rescan(hass, config_entry)
    eid = config_entry.entry_id
    assert [c.data for c in calls] == [{
        "title": "New device on your network",
        "message": "Espressif Inc. · 192.168.1.47\n24:0A:C4:12:34:56",
        "data": {"tag": f"network_scanner_{eid}_24:0A:C4:12:34:56",
                 "url": "/config/integrations/integration/network_scanner",
                 "clickAction": "/config/integrations/integration/network_scanner",
                 "actions": [{"action": f"NETWORK_SCANNER_NAME_{eid}_240AC4123456", "title": "Name it",
                              "behavior": "textInput", "textInputButtonTitle": "Save",
                              "textInputPlaceholder": "Device name"}]}}]

def test_alert_message_with_hostname() -> None:
    assert alert_message({"vendor": "Apple", "hostname": "Annas-iPhone", "ip": "192.168.1.23",
                          "mac": "AA:BB:CC:00:00:23"}) == "Apple · Annas-iPhone · 192.168.1.23\nAA:BB:CC:00:00:23"

async def test_no_phones_no_alert(hass, fake_nmap, config_entry, phone) -> None:
    ...; assert phone[1] == []

async def test_missing_phone_skipped(hass, fake_nmap, config_entry, phone) -> None:  # Review Focus 4
    config_entry = entry_with_phones(config_entry, ["gone", phone[0]]); await setup_entry(hass, config_entry)
    add_new_host(fake_nmap); await rescan(hass, config_entry)
    assert len(phone[1]) == 1
    assert hass.states.get(DEVICES_SENSOR).state == "4"

async def test_notify_error_logged(hass, fake_nmap, config_entry, caplog) -> None:  # Review Focus 4
    # phone whose mock service raises: async_mock_service(..., raise_exception=HomeAssistantError("offline"))
    ...; assert hass.states.get(DEVICES_SENSOR).state == "4"; assert "offline" in caplog.text

def test_parse_action_id() -> None:
    assert parse_action_id(action_id("01JABC", "24:0A:C4:12:34:56")) == ("01JABC", "24:0A:C4:12:34:56")
    assert parse_action_id("OTHER_ACTION") is None
    assert parse_action_id("NETWORK_SCANNER_NAME_01JABC_nothex") is None
    assert parse_action_id(None) is None

async def test_clear_alerts(hass, fake_nmap, config_entry, phone) -> None:
    config_entry = entry_with_phones(config_entry, [phone[0]]); await setup_entry(hass, config_entry)
    await async_clear_alerts(hass, config_entry, NEW_MAC)
    assert phone[1][-1].data == {"message": "clear_notification",
                                 "data": {"tag": f"network_scanner_{config_entry.entry_id}_{NEW_MAC}"}}
```

Move `NEW_MAC`, `add_new_host`, `rescan` and `DEVICES_SENSOR` from Task 3 into `conftest.py` too, so Tasks 3 to 6 share them.

- [ ] **Step 2: Run them and confirm they fail.** Run `pytest tests/test_alerts.py -v`. Expected: FAIL with ModuleNotFoundError on `alerts`.
- [ ] **Step 3: Implement `alerts.py`, `CONF_NOTIFY_DEVICES` and the per-entry subscription in `async_setup_entry`.**
- [ ] **Step 4: Run the tests and confirm they pass.** Run `pytest -q`. Expected: all PASS.
- [ ] **Step 5: Commit.**

```bash
git add custom_components/network_scanner tests
git commit -m "Send new-device alerts to chosen phones"
```

---

### Task 5: Naming, the name_device action and phone replies

**Files:**
- Create: `custom_components/network_scanner/naming.py`, `services.py`, `services.yaml`
- Modify: `__init__.py` (`async_setup` calls `async_setup_services(hass)` and `async_setup_reply_listener(hass)`), `const.py` (add `SERVICE_NAME_DEVICE`, `ATTR_*`), `translations/en.json`, `icons.json`
- Test: `tests/test_naming.py`

**Interfaces:**
- Consumes:
  - from Task 1: `set_device_name`, `validate_device_name`, `parse_device_list`, `normalize_mac`;
  - from Task 3: `async_apply_known_devices`, `memory`;
  - from Task 4: `async_clear_alerts`, `parse_action_id`, `NOTIFY_ACTION_EVENT`.
- Produces:
  - `naming.py`:
    - `async def async_name_device(hass: HomeAssistant, entry: NetworkScannerConfigEntry, mac: str, name: str) -> None`. Its arguments are already normalized and valid. It does three things:
      - `hass.config_entries.async_update_entry(entry, options={**entry.options, CONF_DEVICES: set_device_name(...)})`;
      - `entry.runtime_data.async_apply_known_devices(parse_device_list(new_text)[0])`;
      - `await async_clear_alerts(hass, entry, mac)`.
    - `def clean_reply_name(text: str) -> str` replaces `;` with `,`, collapses all whitespace (including line breaks) to single spaces, and strips.
    - `@callback def async_setup_reply_listener(hass: HomeAssistant) -> None` listens to `NOTIFY_ACTION_EVENT` and parses `event.data.get("action")`. It ignores the event when:
      - the action ID doesn't parse;
      - the entry is missing, isn't `DOMAIN`, or isn't `ConfigEntryState.LOADED`;
      - `clean_reply_name(event.data.get("reply_text") or "")` is empty.
      Otherwise it calls `async_name_device`.
  - `services.py`: `@callback def async_setup_services(hass: HomeAssistant) -> None` registers `DOMAIN.name_device` with schema `{vol.Required("mac"): cv.string, vol.Required("name"): cv.string, vol.Optional("config_entry_id"): cv.string}`. The handler:
    1. normalizes the MAC, or raises `ServiceValidationError(translation_domain=DOMAIN, translation_key="invalid_mac")`;
    2. validates the name, or raises `translation_key="invalid_name"`;
    3. targets the given `config_entry_id`, which must be a loaded `DOMAIN` entry, or raises `"entry_not_found"`;
    4. otherwise targets every loaded entry whose `runtime_data.memory` contains the MAC;
    5. otherwise targets the single loaded entry;
    6. otherwise raises `"entry_required"`.
    It then awaits `async_name_device` for each targeted entry. Loaded entries come from `hass.config_entries.async_loaded_entries(DOMAIN)`.
  - `services.yaml`:
    - `mac`: required, text selector, example `24:0A:C4:12:34:56`;
    - `name`: required, text selector, example `Kitchen smart plug`;
    - `config_entry_id`: optional, `config_entry` selector with `integration: network_scanner`.
  - `icons.json`: `"services": {"name_device": {"service": "mdi:tag-edit-outline"}}`.
  - `en.json`, exact strings:

```json
"services": {"name_device": {
  "name": "Name device",
  "description": "Adds a device to Known devices with a name, or renames it if it's already there. It's then no longer unknown.",
  "fields": {
    "mac": {"name": "MAC address", "description": "The device's MAC address, in any common notation."},
    "name": {"name": "Name", "description": "The name to show for the device. Can't contain ; or line breaks."},
    "config_entry_id": {"name": "Network", "description": "Optional. The Network Scanner entry to update. By default, every entry that has seen this device."}}}},
"exceptions" += {
  "invalid_mac": {"message": "That isn't a valid MAC address."},
  "invalid_name": {"message": "Enter a name without ; or line breaks."},
  "entry_not_found": {"message": "No loaded Network Scanner entry has that ID."},
  "entry_required": {"message": "No Network Scanner entry has seen this device. Choose which network to add it to."}}
```

- [ ] **Step 1: Write the failing tests.** `name_device(hass, **data)` calls `hass.services.async_call(DOMAIN, "name_device", data, blocking=True)`. `devices_text(entry)` is `entry.options[CONF_DEVICES]`.

```python
async def test_name_device_appends_without_rescan(hass, fake_nmap, config_entry, phone) -> None:
    config_entry = entry_with_phones(config_entry, [phone[0]]); await setup_entry(hass, config_entry)
    add_new_host(fake_nmap); await rescan(hass, config_entry); scans = len(fake_nmap.scans)
    await name_device(hass, mac="24-0a-c4-12-34-56", name=" Kitchen plug ")
    assert devices_text(config_entry) == "bc:14:14:f1:81:1b;Brother Printer;Printer\n24:0A:C4:12:34:56;Kitchen plug"
    names = {d["mac"]: d["name"] for d in hass.states.get(DEVICES_SENSOR).attributes["devices"]}
    assert names[NEW_MAC] == "Kitchen plug"
    assert len(fake_nmap.scans) == scans
    assert phone[1][-1].data["message"] == "clear_notification"

async def test_name_device_renames_keeping_type(hass, fake_nmap, config_entry) -> None:
    await setup_entry(hass, config_entry)
    await name_device(hass, mac="BC:14:14:F1:81:1B", name="Office printer")
    assert devices_text(config_entry) == "bc:14:14:f1:81:1b;Office printer;Printer"

@pytest.mark.parametrize(("data", "key"), [
    ({"mac": "nope", "name": "x"}, "invalid_mac"),
    ({"mac": NEW_MAC, "name": "a;b"}, "invalid_name"),
    ({"mac": NEW_MAC, "name": "  "}, "invalid_name"),
    ({"mac": NEW_MAC, "name": "x", "config_entry_id": "missing"}, "entry_not_found"),
])
async def test_name_device_rejects(hass, fake_nmap, config_entry, data, key) -> None:
    await setup_entry(hass, config_entry)
    with pytest.raises(ServiceValidationError) as err:
        await name_device(hass, **data)
    assert err.value.translation_key == key

async def test_name_device_entry_targeting(hass, fake_nmap, config_entry) -> None:  # Review Focus 5
    other = MockConfigEntry(domain=DOMAIN, version=2, title="10.0.0.0/24", unique_id="10.0.0.0/24",
                            data={CONF_IP_RANGE: "10.0.0.0/24"},
                            options={CONF_DEVICES: "", CONF_SCAN_INTERVAL: 900, CONF_EXTRA_ARGUMENTS: ""})
    await setup_entry(hass, config_entry); await setup_entry(hass, other)
    await name_device(hass, mac="AA:BB:CC:00:00:09", name="Phone")          # both remember it
    assert devices_text(other) == "AA:BB:CC:00:00:09;Phone"
    assert devices_text(config_entry).endswith("\nAA:BB:CC:00:00:09;Phone")
    await name_device(hass, mac="AA:BB:CC:00:00:01", name="Router", config_entry_id=other.entry_id)
    assert "Router" not in devices_text(config_entry)
    with pytest.raises(ServiceValidationError) as err:
        await name_device(hass, mac="11:22:33:44:55:66", name="New")      # seen by neither
    assert err.value.translation_key == "entry_required"

async def test_reply_names_device(hass, fake_nmap, config_entry, phone) -> None:
    config_entry = entry_with_phones(config_entry, [phone[0]]); await setup_entry(hass, config_entry)
    add_new_host(fake_nmap); await rescan(hass, config_entry)
    hass.bus.async_fire("mobile_app_notification_action",
                        {"action": action_id(config_entry.entry_id, NEW_MAC), "reply_text": "Kitchen; plug\nleft"})
    await hass.async_block_till_done()
    assert devices_text(config_entry).endswith("\n24:0A:C4:12:34:56;Kitchen, plug left")
    assert phone[1][-1].data["message"] == "clear_notification"

@pytest.mark.parametrize("event_data", [
    {"action": "ACTION_ID", "reply_text": "   "},
    {"action": "ACTION_ID"},
    {"action": "NETWORK_SCANNER_NAME_01UNKNOWNENTRY_240AC4123456", "reply_text": "Plug"},
    {"action": "SOMETHING_ELSE", "reply_text": "Plug"},
])
async def test_reply_ignored(hass, fake_nmap, config_entry, event_data) -> None:
    # "ACTION_ID" is replaced with action_id(config_entry.entry_id, NEW_MAC)
    ...; assert devices_text(config_entry) == "bc:14:14:f1:81:1b;Brother Printer;Printer"

def test_clean_reply_name() -> None:
    assert clean_reply_name(" a;b\n c ") == "a,b c"
```

- [ ] **Step 2: Run them and confirm they fail.** Run `pytest tests/test_naming.py -v`. Expected: FAIL with ModuleNotFoundError on `naming`.
- [ ] **Step 3: Implement `naming.py`, `services.py`, `services.yaml`, the translations, the icon and the `async_setup` wiring.**
- [ ] **Step 4: Run the tests and confirm they pass.** Run `pytest -q`. Expected: all PASS.
- [ ] **Step 5: Commit.**

```bash
git add custom_components/network_scanner tests/test_naming.py
git commit -m "Add name_device action and name devices from phone replies"
```

---

### Task 6: Configure menu, phone picker and Name a new device

**Files:**
- Modify: `custom_components/network_scanner/config_flow.py`, `translations/en.json`
- Test: `tests/test_config_flow.py`

**Interfaces:**
- Consumes:
  - from Task 1: `validate_device_name`, `set_device_name`;
  - from Task 2: `memory.unknown_devices`;
  - from Task 4: `async_clear_alerts`, `CONF_NOTIFY_DEVICES`.
- Produces (`NetworkScannerOptionsFlow`, still `OptionsFlowWithReload`):
  - `async_step_init` returns `self.async_show_menu(step_id="init", menu_options=["settings", "name_device"])`.
  - `async_step_settings` is today's `async_step_init` form and validation, with one extra field: `vol.Optional(CONF_NOTIFY_DEVICES): DeviceSelector(DeviceSelectorConfig(filter=DeviceFilterSelectorConfig(integration="mobile_app"), multiple=True))`. It saves `CONF_NOTIFY_DEVICES: user_input.get(CONF_NOTIFY_DEVICES, [])` alongside the three existing keys. Suggested values come from `self.config_entry.options`.
  - `async_step_name_device` aborts with `reason="no_unknown_devices"` when the entry isn't `LOADED` or `runtime_data.memory.unknown_devices(runtime_data.known_devices)` is empty. Otherwise it shows the form:
    - `vol.Required("device")`: a `SelectSelector` (`mode=DROPDOWN`) with options `[{"value": d.mac, "label": device_label(d)}]` in `unknown_devices` order;
    - `vol.Required("name")`: a `TextSelector()`.
    On submit, an invalid name gives `errors={"name": "invalid_name"}`. A valid one gives `await async_clear_alerts(...)`, then `self.async_create_entry(data={**self.config_entry.options, CONF_DEVICES: set_device_name(...)})`, and the reload applies it.
  - `def device_label(device: RememberedDevice) -> str` returns `" · ".join(vendor, hostname if non-empty, ip, mac, f"seen {dt_util.get_age(min(device.last_seen, dt_util.utcnow()))} ago")`. The `min` guards `get_age`'s `ValueError` on future times.
- `en.json` `options` section, exact strings (keep existing `settings` data and descriptions, moved from `init`):

```json
"step": {
  "init": {"title": "Network Scanner options", "menu_options": {"settings": "Settings", "name_device": "Name a new device"}},
  "settings": {"title": "Settings", "data": {"devices": "Known devices", "scan_interval": "Scan interval",
      "extra_arguments": "Extra nmap arguments", "notify_devices": "Send new-device alerts to"},
    "data_description": {"...existing three...": "...",
      "notify_devices": "Phones with the Home Assistant app. Each gets an alert, with a Name it button, the first time an unknown device joins. Leave empty for no alerts."}},
  "name_device": {"title": "Name a new device",
    "description": "Unknown devices Network Scanner has seen, most recent first. The name is added to Known devices.",
    "data": {"device": "Device", "name": "Name"},
    "data_description": {"name": "Can't contain ; or line breaks."}}},
"error": {"invalid_name": "Enter a name without ; or line breaks.", "...existing...": "..."},
"abort": {"no_unknown_devices": "There are no unknown devices to name. Devices show up here after a scan finds them."}
```

- [ ] **Step 1: Update the existing options tests to go through the menu, and write the new failing tests.** Every existing options test starts with:

```python
result = await hass.config_entries.options.async_init(config_entry.entry_id)
assert result["type"] is FlowResultType.MENU
assert result["menu_options"] == ["settings", "name_device"]
result = await hass.config_entries.options.async_configure(result["flow_id"], {"next_step_id": "settings"})
assert result["step_id"] == "settings"
```

Saved options in `test_options_flow` and `test_options_flow_clear_fields` gain `CONF_NOTIFY_DEVICES: []`. New tests:

```python
async def test_settings_saves_phones(hass, fake_nmap, config_entry, phone) -> None:
    ...  # settings step with {CONF_SCAN_INTERVAL: 900, CONF_NOTIFY_DEVICES: [phone[0]]}
    assert config_entry.options[CONF_NOTIFY_DEVICES] == [phone[0]]

async def test_name_device_step(hass, fake_nmap, config_entry, phone, freezer) -> None:
    config_entry = entry_with_phones(config_entry, [phone[0]]); await setup_entry(hass, config_entry)
    freezer.tick(60)
    fake_nmap.hosts = {"192.168.1.10": DEFAULT_HOSTS["192.168.1.10"]}; add_new_host(fake_nmap)
    await rescan(hass, config_entry)
    result = await open_step(hass, config_entry, "name_device")   # menu -> next_step_id
    options = selector_options(result, "device")                   # list of {"value", "label"}
    assert options[0] == {"value": NEW_MAC, "label": "Espressif Inc. · 192.168.1.47 · 24:0A:C4:12:34:56 · seen 0 seconds ago"}
    assert {o["value"] for o in options} == {NEW_MAC, "AA:BB:CC:00:00:01", "AA:BB:CC:00:00:09"}
    result = await hass.config_entries.options.async_configure(result["flow_id"], {"device": NEW_MAC, "name": "Kitchen plug"})
    await hass.async_block_till_done(wait_background_tasks=True)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert config_entry.options[CONF_DEVICES].endswith("\n24:0A:C4:12:34:56;Kitchen plug")
    assert config_entry.options[CONF_NOTIFY_DEVICES] == [phone[0]]
    assert phone[1][-1].data["message"] == "clear_notification"

async def test_name_device_step_invalid_name(hass, fake_nmap, config_entry) -> None:
    ...  # {"device": "AA:BB:CC:00:00:09", "name": "a;b"}
    assert result["type"] is FlowResultType.FORM and result["errors"] == {"name": "invalid_name"}

async def test_name_device_step_nothing_to_name(hass, fake_nmap, config_entry) -> None:
    # options devices names all three DEFAULT_HOSTS MACs
    ...; assert result["type"] is FlowResultType.ABORT and result["reason"] == "no_unknown_devices"
```

- [ ] **Step 2: Run them and confirm they fail.** Run `pytest tests/test_config_flow.py -v`. Expected: the menu and new tests FAIL, because `init` is still a form.
- [ ] **Step 3: Implement the menu, `async_step_settings`, `async_step_name_device`, `device_label` and the translations.**
- [ ] **Step 4: Run the tests and confirm they pass.** Run `pytest -q`. Expected: all PASS.
- [ ] **Step 5: Commit.**

```bash
git add custom_components/network_scanner tests/test_config_flow.py
git commit -m "Add Configure menu with phone picker and Name a new device"
```

---

### Task 7: Version, manifest and README

**Files:**
- Modify: `custom_components/network_scanner/manifest.json`, `README.md`

**Interfaces:** none new.

- [ ] **Step 1: Update `manifest.json`.** Set `"version": "2.1.0"` and add `"after_dependencies": ["mobile_app"]`, with keys still sorted as hassfest requires: domain and name first, then alphabetical.
- [ ] **Step 2: Add a `## New device alerts (beta)` section to the README, after "Entities".** It covers:
  1. **Beta:** turn on **Show beta versions** for Network Scanner in HACS to get 2.1.0-beta.
  2. **Alerts:** Configure › Settings › **Send new-device alerts to**. Pick phones with the Home Assistant app. Each phone gets one alert the first time an unknown device joins, with a **Name it** reply. Devices already on the network when you update are remembered without alerting.
  3. **Naming:** Configure › **Name a new device**.
  4. **The `network_scanner.name_device` action:** its fields, plus a YAML example.
  5. **The `network_scanner_new_device` event:** its data fields, plus an example automation for Telegram or Pushover users.
  6. **Known limits** (copied from the spec):
     - rotating private Wi-Fi addresses alert again;
     - an alert can arrive up to one scan interval late;
     - overlapping entries both alert;
     - only phones with the Home Assistant app can be picked.
  Also update the Features list and the "Changing settings" section, since **Configure** now opens a menu.
- [ ] **Step 3: Verify.** Run `python -c "import json; json.load(open('custom_components/network_scanner/manifest.json'))" && pytest -q`. Expected: no error, all PASS.
- [ ] **Step 4: Commit.**

```bash
git add custom_components/network_scanner/manifest.json README.md
git commit -m "Document new device alerts and bump version to 2.1.0"
```

---

### Task 8: Whole-branch verification

**Files:** none (fix-ups only)

- [ ] **Step 1: Lint and format.** Run `ruff check custom_components tests && ruff format --check custom_components tests`. Expected: no output from check, and "files already formatted".
- [ ] **Step 2: Run the full test suite.** Run `pytest -q`. Expected: all PASS (89 existing plus the new tests).
- [ ] **Step 3: Check consistency.** Run the script below. Expected: `ok`.

```bash
python - <<'EOF'
import json, yaml
t = json.load(open("custom_components/network_scanner/translations/en.json"))
s = yaml.safe_load(open("custom_components/network_scanner/services.yaml"))
assert set(s) == set(t["services"]) == set(json.load(open("custom_components/network_scanner/icons.json"))["services"])
for name, svc in s.items():
    assert set(svc["fields"]) == set(t["services"][name]["fields"])
for key in ("invalid_mac", "invalid_name", "entry_not_found", "entry_required"):
    assert key in t["exceptions"]
print("ok")
EOF
```

- [ ] **Step 4: Spec walk-through.** Check every Design section (1 to 8), the Tests list and the "Calls Claude made" list against the code. Fix any gap, and commit as `Fix gaps found in spec review`.

---

### Task 9: Beta release (each step needs the owner's go-ahead at that point)

**Files:** none

- [ ] **Step 1: Get push access.** Ask the owner to push. On a yes, call `add_repo` for `parvez/network_scanner` with `access: "push"`, then clone fresh at `/home/claude/network_scanner` and fetch this branch's commits into it.
- [ ] **Step 2: Push the branch.** Run `git push -u origin feature/new-device-alerts`. Expected: the branch exists on GitHub, and the Tests, Validate and hassfest workflows go green. Check with `gh run list --branch feature/new-device-alerts`.
- [ ] **Step 3: Open the pull request.** Ask first. Run `gh pr create --base main --title "2.1.0: New device alerts and naming" --body ...`. The body summarizes the feature, links the spec, and ends with the attribution line from the session.
- [ ] **Step 4: Publish the pre-release.** Ask first. Run `gh release create v2.1.0-beta.1 --target feature/new-device-alerts --prerelease --title "v2.1.0-beta.1" --notes ...`. The notes say how to opt in (HACS › Network Scanner › Show beta versions), what's new, and the known limits. Expected: `gh release view v2.1.0-beta.1 --json isPrerelease` prints `true`.
