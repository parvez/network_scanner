# 3.2.0 Presence, activity, ignore list, recognition — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Ship 3.2.0 with device trackers, back/left events and alerts, activity, ignore list, HA-registry recognition, uptime, response time and the new README cards.

**Architecture:** All new device data is computed in the coordinator when it builds the two lists, from the scan, the device memory (now also keeping online periods and activity) and Home Assistant's device registry. New entities (trackers, Last activity sensor) only read coordinator state.

**Tech Stack:** Home Assistant custom integration (2025.10+), python-nmap, pytest-homeassistant-custom-component, freezegun.

**Spec:** docs/superpowers/specs/2026-12-10-presence-activity-design.md

## Global Constraints

- Times exposed to users: ISO 8601 to the second (`isoformat(timespec="seconds")`).
- New `devices` fields are additive; existing keys keep their meaning and order.
- Device list attributes and the activity `entries` attribute are unrecorded.
- Version 3.2.0 in manifest.json; README describes 3.2 behaviour accurately.
- Run tests with `python -m pytest -q -p no:cacheprovider` in /home/claude/venv-ns; lint with `ruff check` and `ruff format --check` if configured.

## Review Focus

1. Restart, reload, Settings save or long outage: no burst of back/left events, activity entries or phone alerts.
2. A device ignored while it has an open alert, or in the active list: disappears at once and fires nothing later.
3. Two entries naming the same MAC: two trackers, no unique-ID collision.
4. nmap XML missing `<times>`, `srtt="-1"`, bytes vs str, or unparsable: response_time null, scan still succeeds.
5. Clock corrected backwards: periods and activity never show times in the future; uptime stays within 0–100.

---

### Task 1: Response time from nmap

**Files:** Modify `scanner.py` (ScannedHost, NmapScanner.scan), `tests/conftest.py` (FakePortScanner.get_nmap_last_output, FakeNmap.xml), `tests/test_scanner.py`.

**Interfaces — Produces:** `ScannedHost.response_time: float | None = None` (ms, 2 decimals); `parse_response_times(xml: str | bytes) -> dict[str, float]` (ipv4 → ms; skips srtt ≤ 0 or missing; {} on parse error).

Tests: `test_parse_response_times` (srtt 144 → 0.14, 22400 → 22.4, -1 skipped, missing times skipped), `test_parse_response_times_bad_xml` ({} for b"", "<nmaprun", bytes ok), `test_scan_reports_response_time` (fake XML for 192.168.1.10 → host.response_time == 0.14, others None).

### Task 2: Memory keeps online periods and activity

**Files:** Modify `memory.py`, `tests/test_memory.py`.

**Interfaces — Produces:**
- `_StoredDevice.periods: NotRequired[list[list[str]]]`; `_StoredData.history_since: NotRequired[str]`, `.activity: NotRequired[list[dict]]`.
- `record(...)` unchanged signature/return; additionally appends `[old online_since, old last_seen]` to `periods` when online_since restarts for a device that had one, prunes periods ending before `now - 24h`, sets `history_since` once.
- `RememberedDevice.periods: tuple[tuple[datetime, datetime], ...]` (closed periods).
- `history_since -> datetime | None` property.
- `add_activity(entries: list[ActivityEntry]) -> None` (prepend, keep newest 50, schedule save; no-op when closed).
- `activity -> list[ActivityEntry]` property, newest first. `ActivityEntry` TypedDict: time (str), event, mac, ip, away (int | None).
- `_cap_times` also caps period ends/starts and activity times.

Tests: `test_period_closed_when_device_returns`, `test_no_period_when_kept_by_grace`, `test_periods_pruned_after_a_day`, `test_history_since_set_once`, `test_activity_newest_first_capped_at_50`, `test_activity_and_periods_survive_reload` (save, new memory, load), `test_cap_times_caps_periods`.

### Task 3: Recognition from the device registry

**Files:** Create `recognition.py`, `tests/test_recognition.py`.

**Interfaces — Produces:** `recognize(hass, mac: str) -> dict[str, str | None]` with keys `manufacturer`, `model`, `ha_name`, `kind`; all None when no registry device has `(CONNECTION_NETWORK_MAC, mac.lower())`. `ha_name` = name_by_user or name. `kind` from the device's entity domains by priority (camera Camera, media_player Media player, climate Thermostat, vacuum Vacuum, lock Lock, alarm_control_panel Alarm, cover Cover, fan Fan, light Light, switch Switch, sensor/binary_sensor Sensor), else None.

Tests: `test_recognize_unknown_mac`, `test_recognize_registry_device` (Shelly / Plus 1PM / name_by_user wins / light+switch → Light), `test_recognize_device_without_entities` (kind None).

### Task 4: New fields and the ignore list in the lists

**Files:** Modify `const.py` (CONF_IGNORED_DEVICES="ignored_devices", CONF_BACK_ALERT_AFTER="back_alert_after", MAX 2592000, UPTIME_WINDOW 24 h, MAX_ACTIVITY 50, events), `scanner.py` (`parse_ignored_list(text) -> tuple[set[str], list[int]]`, `add_ignored(text, mac) -> str`), `coordinator.py`, `tests/test_init.py` & `tests/test_presence.py` (full-dict expectations gain the new keys), new `tests/test_fields.py`.

**Interfaces — Produces:** coordinator `ignored: set[str]`; `_build_lists` adds `first_seen`, `in_latest_scan`, `response_time`, `manufacturer`, `model`, `ha_name`, `kind`, `online_periods`, `uptime` to every entry and skips ignored, unnamed MACs; `async_apply_ignored(ignored: set[str])` rebuilds lists live; `_describe` keeps response_time.

Tests (test_fields.py): `test_first_seen_and_in_latest_scan`, `test_grace_device_not_in_latest_scan`, `test_response_time_field`, `test_recognition_fields`, `test_online_periods_and_uptime` (freezer: on 2 h, off, back → two periods, uptime %), `test_uptime_counts_from_first_seen`, `test_never_seen_named_device_fields` (nulls, uptime None), `test_ignored_device_hidden`, `test_known_wins_over_ignored`, `test_ignored_device_fires_no_new_device_event`.

### Task 5: Back/left events, activity sensor, logbook

**Files:** Modify `coordinator.py`, `sensor.py` (NetworkScannerActivitySensor key "activity", translation "last_activity", TIMESTAMP), `const.py`, `translations/en.json`, `icons.json`; create `logbook.py`, `tests/test_activity.py`.

**Interfaces — Produces:** events `EVENT_DEVICE_BACK="network_scanner_device_back"`, `EVENT_DEVICE_LEFT="network_scanner_device_left"`; coordinator `activity_entries() -> list[dict]`; `format_duration(seconds: int) -> str` in `alerts.py`.

Tests: `test_back_event_after_inactive` (away seconds, last_seen), `test_no_back_within_grace`, `test_left_event`, `test_no_back_or_left_on_first_scan_after_reload`, `test_activity_sensor_entries` (new/back/left newest first, current names, state = newest time), `test_activity_skips_ignored`, `test_new_activity_for_named_first_sighting`, `test_logbook_descriptions`, `test_format_duration`.

### Task 6: Back alerts, Ignore button, ignore_device action

**Files:** Modify `alerts.py`, `naming.py` (`async_ignore_device`), `services.py`, `services.yaml`, `translations/en.json`, `icons.json`, `__init__.py` (listener); tests `tests/test_alerts.py`, new `tests/test_ignore.py`.

Tests: `test_back_alert_sent_when_away_long_enough`, `test_no_back_alert_when_off`, `test_no_back_alert_when_short`, `test_new_device_alert_has_ignore_button`, `test_ignore_button_ignores_and_clears`, `test_ignore_device_action`, `test_ignore_device_action_invalid_mac`, `test_ignored_hidden_from_name_device_list`, `test_alert_message_uses_ha_name`.

### Task 7: Settings fields

**Files:** Modify `config_flow.py`, `translations/en.json`, `tests/test_config_flow.py`.

Tests: `test_settings_saves_ignored_and_back_alert`, `test_settings_rejects_invalid_ignored_line`, `test_settings_keeps_ignored_from_phone` (merge), `test_settings_defaults_back_alert_off`.

### Task 8: Device trackers

**Files:** Create `device_tracker.py`; modify `__init__.py` (PLATFORMS), `tests/test_device_tracker.py`.

Tests: `test_tracker_per_known_device`, `test_tracker_home_and_away`, `test_tracker_added_when_named_live`, `test_tracker_removed_when_unnamed`, `test_trackers_for_two_entries_same_mac`, `test_tracker_before_first_scan_uses_memory`, `test_tracker_enabled_by_default`, `test_tracker_attaches_to_registry_device`.

### Task 9: Diagnostics, README, version

**Files:** `diagnostics.py` (+ignored, activity count, history_since), `manifest.json` 3.2.0, `README.md`; verify card formulas in Node.

### Task 10: Final review, PR, beta link
