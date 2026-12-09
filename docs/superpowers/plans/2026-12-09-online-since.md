# Online Since Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add `online_since` to active devices, kept across short gaps and restarts, and document it. Ship as 3.1.0.

**Architecture:** `DeviceMemory.record` maintains `online_since` per MAC using the grace period passed in by the coordinator. `_build_lists` copies it into active device dicts, and sets `None` for inactive ones.

**Tech Stack:** Python 3.13, Home Assistant custom integration, pytest, ruff.

**Spec:** `docs/superpowers/specs/2026-12-09-online-since-design.md`

## Global Constraints

- Times are ISO strings to the second (`isoformat(timespec="seconds")`), the same as `last_seen`.
- Every existing device key is unchanged. `online_since` is added after `last_seen`.
- Lint passes: `ruff check custom_components tests` and `ruff format --check custom_components tests`.

## Review Focus

1. **Memories saved by 3.0.x** (no `online_since`): the next scan sets it, with no crash. Owner: Task 1.
2. **A device within the grace period** keeps its `online_since`. Owner: Task 2.
3. **A device back after being inactive** gets a new `online_since`. Owner: Task 2.
4. **Reload:** `online_since` survives it. Owner: Task 2.
5. **Clock corrected backwards:** an `online_since` in the future is capped. Owner: Task 1.

### Task 1: Memory tracks online_since

**Files:** `custom_components/network_scanner/memory.py`, `tests/test_memory.py`

**Interfaces:**
- Produces:
  - `RememberedDevice.online_since: datetime | None`, the last field.
  - `DeviceMemory.record(self, devices, now, inactive_after: timedelta = timedelta(seconds=DEFAULT_INACTIVE_AFTER)) -> list[str]`, with the rule in the spec.
  - Stored entries gain `"online_since"`, which may be missing in data saved by 3.0.x.

- [ ] **Step 1: Write the failing tests.**
  - `test_online_since_first_seen`
  - `test_online_since_kept_within_grace`
  - `test_online_since_reset_after_absence`
  - `test_online_since_added_to_old_memory`
  - `test_online_since_capped`
- [ ] **Step 2: Run them.** Run `pytest tests/test_memory.py -q`. Expected: the new tests FAIL.
- [ ] **Step 3: Implement it.**
- [ ] **Step 4: Run the full suite.** Run `pytest -q`. Expected: all PASS.
- [ ] **Step 5: Commit.**

### Task 2: Device lists carry online_since

**Files:** `custom_components/network_scanner/coordinator.py`, `tests/test_presence.py`, `tests/test_init.py`

**Interfaces:**
- Consumes: from Task 1, `record(..., inactive_after)` and `RememberedDevice.online_since`.
- Produces:
  - Active dicts have `"online_since"`, an ISO string to the second.
  - Inactive dicts have `"online_since": None`.
  - The coordinator passes `self.inactive_after` to `record`.

- [ ] **Step 1: Write the failing tests.**
  - `test_online_since_on_active_devices`
  - `test_online_since_kept_through_grace`
  - `test_online_since_resets_when_device_returns`
  - `test_online_since_survives_reload`
  - `test_inactive_devices_have_no_online_since`
  - Update `test_setup_and_first_scan` and `test_named_device_goes_inactive_after_grace` to include the key.
- [ ] **Step 2: Run them.** Run `pytest tests/test_presence.py -q`. Expected: FAIL with KeyError `online_since`.
- [ ] **Step 3: Implement it.**
- [ ] **Step 4: Run the full suite.** Run `pytest -q`. Expected: all PASS.
- [ ] **Step 5: Commit.**

### Task 3: Docs and version

**Files:** `README.md`, `manifest.json` (`"version": "3.1.0"`)

- [ ] **Step 1: Document `online_since`.**
  - In "Active and inactive devices", add the field and its rule.
  - In the compact active card, make the Details column show "Online · <duration>" from `online_since`.
  - Check the card formulas with Node against sample devices.
- [ ] **Step 2: Verify.** Run `pytest -q` and ruff. Expected: clean.
- [ ] **Step 3: Commit.**

### Task 4: Review and release

- [ ] Whole-branch review, then the fix pass.
- [ ] Push, open the pull request, wait for CI to pass, then ask the owner about merging and releasing.
