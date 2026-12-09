# Online since: design

- Date: 2026-12-09
- Status: approved by the owner in conversation
- Target version: 3.1.0

## Why

The owner wants the device table to show how long each device has been online ("● Online · 3 h"). Devices only carry `last_seen`, so nothing records when a device came online.

## Goals

- Every active device has `online_since`, the time it last came online, to the second like `last_seen`.
- A device that skips scans within the grace period (**Mark inactive after**) keeps its `online_since`.
- `online_since` survives restarts and reloads.

## Non-goals

- History of past online periods.
- An "offline since" field: inactive devices already show `last_seen`.

## Design

- **Memory:** `DeviceMemory` stores `online_since` per MAC.
  - `record(devices, now, inactive_after)` sets it to `now` when the device is seen for the first time, when the stored entry has none (memories from before 3.1.0), or when the device was last seen more than `inactive_after` before `now` (it had become inactive).
  - Otherwise it keeps its value.
  - It is capped at `now` like the other times.
- **Device lists:**
  - Active devices get `online_since` as an ISO string to the second.
  - Inactive devices get `online_since: null`.
- **After updating:** devices start counting from the first scan after the update, because older memories don't have the field.
- **Docs:** the README documents the field, and the compact active card's Details column shows "Online · 3 h".

## Approaches

There is one sensible way to do this: record the field where `last_seen` is already recorded.

- A card can't work it out, because it only sees the latest lists.
- Home Assistant's history can't help either, because the device list isn't recorded.

## Claude's calls

- **What counts as away (corrected after review):** "came online" means found by a scan after being inactive at the previous scan, that is, unseen for longer than **Mark inactive after** as of that scan. The first version compared the gap between two sightings, which restarted devices that only skipped a scan.
- **Version:** 3.1.0, a new feature with no breaking change.
