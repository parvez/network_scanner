"""Tests for the memory of devices an entry has seen."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

from homeassistant.core import HomeAssistant

from custom_components.network_scanner.memory import (
    DeviceMemory,
    RememberedDevice,
    async_remove_memory,
)

NOW = datetime(2026, 12, 8, 12, 0, tzinfo=UTC)
A = "AA:BB:CC:00:00:0A"
B = "AA:BB:CC:00:00:0B"
C = "AA:BB:CC:00:00:0C"
STORAGE_KEY = "network_scanner.entry1"


def dev(
    mac: str, ip: str = "192.168.1.9", vendor: str = "Unknown", hostname: str = ""
) -> dict[str, Any]:
    """Return a device the way the coordinator describes it."""
    return {
        "ip": ip,
        "mac": mac,
        "name": "Unknown Device",
        "type": "Unknown Device",
        "vendor": vendor,
        "hostname": hostname,
    }


async def loaded_memory(hass: HomeAssistant) -> DeviceMemory:
    """Return a loaded memory for entry1."""
    memory = DeviceMemory(hass, "entry1")
    await memory.async_load()
    return memory


async def test_first_record_is_silent(
    hass: HomeAssistant, hass_storage: dict[str, Any]
) -> None:
    """The first scan is remembered without reporting anything as new."""
    memory = await loaded_memory(hass)
    assert memory.record([dev(A)], NOW) == []
    assert A in memory
    assert len(memory) == 1
    assert memory.record([dev(A), dev(B)], NOW + timedelta(minutes=1)) == [B]
    assert memory.record([dev(A), dev(B)], NOW + timedelta(minutes=2)) == []


async def test_empty_scans_do_not_seed(
    hass: HomeAssistant, hass_storage: dict[str, Any]
) -> None:
    """Scans that see no MAC addresses don't count as the first scan."""
    memory = await loaded_memory(hass)
    assert memory.record([], NOW) == []
    assert memory.record([dev(A)], NOW) == []
    assert memory.record([dev(A), dev(B)], NOW) == [B]


async def test_memory_persists(
    hass: HomeAssistant, hass_storage: dict[str, Any]
) -> None:
    """Saved devices are loaded again, and stored data means no silent first scan."""
    first = await loaded_memory(hass)
    first.record([dev(A, vendor="Espressif Inc.")], NOW)
    await first.async_save()
    assert hass_storage[STORAGE_KEY]["data"]["devices"][A]["vendor"] == "Espressif Inc."

    second = await loaded_memory(hass)
    assert A in second
    assert second.record([dev(A), dev(C)], NOW) == [C]


async def test_seen_times(hass: HomeAssistant, hass_storage: dict[str, Any]) -> None:
    """first_seen stays put; last_seen and the address follow the latest scan."""
    memory = await loaded_memory(hass)
    memory.record([dev(A, ip="192.168.1.9")], NOW)
    memory.record([dev(A, ip="192.168.1.50")], NOW + timedelta(hours=1))
    assert memory.unknown_devices(set()) == [
        RememberedDevice(
            mac=A,
            ip="192.168.1.50",
            vendor="Unknown",
            hostname="",
            first_seen=NOW,
            last_seen=NOW + timedelta(hours=1),
            online_since=NOW + timedelta(hours=1),  # back after an hour away
            periods=((NOW, NOW),),
        )
    ]


async def test_unknown_devices_newest_first_and_capped(
    hass: HomeAssistant, hass_storage: dict[str, Any]
) -> None:
    """Unknown devices are listed newest first, at most 50, known ones left out."""
    memory = await loaded_memory(hass)
    macs = [f"AA:BB:CC:00:00:{i:02X}" for i in range(60)]
    for minute, mac in enumerate(macs):
        memory.record([dev(mac)], NOW + timedelta(minutes=minute))

    result = memory.unknown_devices({macs[59]})
    assert len(result) == 50
    assert [device.mac for device in result[:2]] == [macs[58], macs[57]]


async def test_remove_memory(hass: HomeAssistant, hass_storage: dict[str, Any]) -> None:
    """Removing the memory deletes its stored file."""
    memory = await loaded_memory(hass)
    memory.record([dev(A)], NOW)
    await memory.async_save()
    assert STORAGE_KEY in hass_storage

    await async_remove_memory(hass, "entry1")
    assert STORAGE_KEY not in hass_storage


async def test_unseeded_memory_is_not_saved(
    hass: HomeAssistant, hass_storage: dict[str, Any]
) -> None:
    """Saving before any device was seen writes nothing, so seeding still waits."""
    memory = await loaded_memory(hass)
    memory.record([], NOW)
    await memory.async_save()
    assert STORAGE_KEY not in hass_storage


async def test_empty_stored_memory_is_unseeded(
    hass: HomeAssistant, hass_storage: dict[str, Any]
) -> None:
    """A stored memory without devices doesn't count as seeded."""
    hass_storage[STORAGE_KEY] = {
        "version": 1,
        "minor_version": 1,
        "key": STORAGE_KEY,
        "data": {"devices": {}},
    }
    memory = await loaded_memory(hass)
    assert memory.record([dev(A)], NOW) == []
    assert memory.record([dev(A), dev(B)], NOW) == [B]


async def test_closed_memory_records_nothing(
    hass: HomeAssistant, hass_storage: dict[str, Any]
) -> None:
    """After closing, scans that finish late are ignored and nothing is written."""
    memory = await loaded_memory(hass)
    memory.record([dev(A)], NOW)
    await memory.async_save()
    memory.close()

    assert memory.record([dev(A), dev(B)], NOW) == []
    assert B not in memory
    await memory.async_save()
    assert B not in hass_storage[STORAGE_KEY]["data"]["devices"]


async def test_get(hass: HomeAssistant, hass_storage: dict[str, Any]) -> None:
    """A remembered device can be looked up by MAC."""
    memory = await loaded_memory(hass)
    memory.record([dev(A, ip="192.168.1.9")], NOW)
    assert memory.get(A) == RememberedDevice(
        mac=A,
        ip="192.168.1.9",
        vendor="Unknown",
        hostname="",
        first_seen=NOW,
        last_seen=NOW,
        online_since=NOW,
    )
    assert memory.get(B) is None


async def test_seen_since(hass: HomeAssistant, hass_storage: dict[str, Any]) -> None:
    """Devices seen at or after a time are listed, most recently seen first."""
    memory = await loaded_memory(hass)
    memory.record([dev(A)], NOW)
    memory.record([dev(B)], NOW + timedelta(minutes=10))
    memory.record([dev(C)], NOW + timedelta(minutes=20))
    assert [
        device.mac for device in memory.seen_since(NOW + timedelta(minutes=10))
    ] == [
        C,
        B,
    ]


async def test_future_times_are_capped(
    hass: HomeAssistant, hass_storage: dict[str, Any]
) -> None:
    """After the clock goes back, remembered times are no later than now."""
    memory = await loaded_memory(hass)
    ahead = NOW + timedelta(hours=1)
    memory.record([dev(A)], ahead)
    memory.record([dev(B)], NOW)
    assert memory.get(A).last_seen == NOW
    assert memory.get(A).first_seen == NOW
    assert [d.mac for d in memory.seen_since(NOW - timedelta(minutes=30))] == [A, B]


async def test_online_since_first_seen(
    hass: HomeAssistant, hass_storage: dict[str, Any]
) -> None:
    """A device seen for the first time has been online since then."""
    memory = await loaded_memory(hass)
    memory.record([dev(A)], NOW)
    assert memory.get(A).online_since == NOW


async def test_online_since_kept_within_grace(
    hass: HomeAssistant, hass_storage: dict[str, Any]
) -> None:
    """Missing scans within the grace period doesn't restart the clock."""
    memory = await loaded_memory(hass)
    grace = timedelta(minutes=30)
    memory.record([dev(A)], NOW, grace)
    memory.record([dev(B)], NOW + timedelta(minutes=15), grace)
    memory.record([dev(A), dev(B)], NOW + timedelta(minutes=29), grace)
    assert memory.get(A).online_since == NOW


async def test_online_since_reset_after_absence(
    hass: HomeAssistant, hass_storage: dict[str, Any]
) -> None:
    """A device back after being away longer than the grace period restarts."""
    memory = await loaded_memory(hass)
    grace = timedelta(minutes=30)
    memory.record([dev(A)], NOW, grace)
    memory.record([dev(B)], NOW + timedelta(minutes=20), grace)
    back = NOW + timedelta(minutes=45)
    memory.record([dev(A), dev(B)], back, grace)
    assert memory.get(A).online_since == back
    assert memory.get(B).online_since == NOW + timedelta(minutes=20)


async def test_online_since_added_to_old_memory(
    hass: HomeAssistant, hass_storage: dict[str, Any]
) -> None:
    """Memories saved before online_since existed get it at the next scan."""
    hass_storage[STORAGE_KEY] = {
        "version": 1,
        "minor_version": 1,
        "key": STORAGE_KEY,
        "data": {
            "devices": {
                A: {
                    "ip": "192.168.1.9",
                    "vendor": "Unknown",
                    "hostname": "",
                    "first_seen": NOW.isoformat(),
                    "last_seen": NOW.isoformat(),
                }
            }
        },
    }
    memory = await loaded_memory(hass)
    assert memory.get(A).online_since is None
    later = NOW + timedelta(minutes=5)
    memory.record([dev(A)], later)
    assert memory.get(A).online_since == later


async def test_online_since_capped(
    hass: HomeAssistant, hass_storage: dict[str, Any]
) -> None:
    """After the clock goes back, online_since is no later than now."""
    memory = await loaded_memory(hass)
    memory.record([dev(A)], NOW + timedelta(hours=1))
    memory.record([dev(B)], NOW)
    assert memory.get(A).online_since == NOW


async def test_online_since_kept_when_found_every_scan(
    hass: HomeAssistant, hass_storage: dict[str, Any]
) -> None:
    """Found at every scan, a device keeps its time even if scans are far apart."""
    memory = await loaded_memory(hass)
    grace = timedelta(minutes=30)
    memory.record([dev(A)], NOW, grace)
    memory.record([dev(A)], NOW + timedelta(hours=1), grace, NOW)
    memory.record([dev(A)], NOW + timedelta(hours=2), grace, NOW + timedelta(hours=1))
    assert memory.get(A).online_since == NOW


async def test_online_since_boundary(
    hass: HomeAssistant, hass_storage: dict[str, Any]
) -> None:
    """Unseen for exactly the grace period by the previous scan is still active."""
    memory = await loaded_memory(hass)
    grace = timedelta(minutes=30)
    memory.record([dev(A)], NOW, grace)
    previous = NOW + grace
    memory.record([dev(B)], previous, grace, NOW)
    memory.record([dev(A), dev(B)], previous + timedelta(minutes=15), grace, previous)
    assert memory.get(A).online_since == NOW


def activity(time: datetime, mac: str = A, event: str = "new") -> dict[str, Any]:
    """Return an activity entry."""
    return {
        "time": time.isoformat(),
        "event": event,
        "mac": mac,
        "ip": "",
        "away": None,
    }


GRACE = timedelta(minutes=30)


async def test_period_closed_when_device_returns(
    hass: HomeAssistant, hass_storage: dict[str, Any]
) -> None:
    """Coming back after being inactive closes the previous online period."""
    memory = await loaded_memory(hass)
    memory.record([dev(A)], NOW, GRACE)
    memory.record([dev(A)], NOW + timedelta(minutes=10), GRACE)
    memory.record([dev(B)], NOW + timedelta(minutes=45), GRACE)
    back = NOW + timedelta(minutes=60)
    memory.record([dev(A), dev(B)], back, GRACE, NOW + timedelta(minutes=45))
    assert memory.get(A).periods == ((NOW, NOW + timedelta(minutes=10)),)
    assert memory.get(A).online_since == back
    assert memory.get(B).periods == ()


async def test_no_period_when_kept_by_grace(
    hass: HomeAssistant, hass_storage: dict[str, Any]
) -> None:
    """A device that skips a scan within the grace period stays in one period."""
    memory = await loaded_memory(hass)
    memory.record([dev(A)], NOW, GRACE)
    memory.record([dev(B)], NOW + timedelta(minutes=15), GRACE)
    memory.record([dev(A), dev(B)], NOW + timedelta(minutes=29), GRACE)
    assert memory.get(A).periods == ()


async def test_periods_pruned_after_a_day(
    hass: HomeAssistant, hass_storage: dict[str, Any]
) -> None:
    """Periods that ended more than 24 hours ago are forgotten."""
    memory = await loaded_memory(hass)
    memory.record([dev(A)], NOW, GRACE)
    memory.record([dev(A)], NOW + timedelta(minutes=10), GRACE)
    memory.record([dev(A)], NOW + timedelta(hours=2), GRACE)
    memory.record([dev(A)], NOW + timedelta(hours=2, minutes=10), GRACE)
    memory.record([dev(A)], NOW + timedelta(hours=26), GRACE)
    assert memory.get(A).periods == (
        (NOW + timedelta(hours=2), NOW + timedelta(hours=2, minutes=10)),
    )


async def test_history_since_set_once(
    hass: HomeAssistant, hass_storage: dict[str, Any]
) -> None:
    """The memory notes when it started keeping online periods, once."""
    memory = await loaded_memory(hass)
    assert memory.history_since is None
    memory.record([dev(A)], NOW)
    memory.record([dev(A)], NOW + timedelta(hours=1))
    assert memory.history_since == NOW


async def test_history_since_added_to_old_memory(
    hass: HomeAssistant, hass_storage: dict[str, Any]
) -> None:
    """A memory saved by 3.1 starts keeping periods at its next scan."""
    seen = NOW.isoformat()
    hass_storage[STORAGE_KEY] = {
        "version": 1,
        "key": STORAGE_KEY,
        "data": {
            "devices": {
                A: {
                    "ip": "192.168.1.9",
                    "vendor": "Unknown",
                    "hostname": "",
                    "first_seen": seen,
                    "last_seen": seen,
                    "online_since": seen,
                }
            }
        },
    }
    memory = await loaded_memory(hass)
    later = NOW + timedelta(minutes=15)
    memory.record([dev(A)], later)
    assert memory.history_since == later
    assert memory.activity == []


async def test_activity_newest_first_capped_at_50(
    hass: HomeAssistant, hass_storage: dict[str, Any]
) -> None:
    """Activity keeps the newest 50 entries, newest first."""
    memory = await loaded_memory(hass)
    memory.record([dev(A)], NOW)
    for minute in range(60):
        memory.add_activity([activity(NOW + timedelta(minutes=minute))])
    entries = memory.activity
    assert len(entries) == 50
    assert entries[0]["time"] == (NOW + timedelta(minutes=59)).isoformat()
    assert entries[-1]["time"] == (NOW + timedelta(minutes=10)).isoformat()


async def test_closed_memory_adds_no_activity(
    hass: HomeAssistant, hass_storage: dict[str, Any]
) -> None:
    """A closed memory ignores activity."""
    memory = await loaded_memory(hass)
    memory.record([dev(A)], NOW)
    memory.close()
    memory.add_activity([activity(NOW)])
    assert memory.activity == []


async def test_activity_and_periods_survive_reload(
    hass: HomeAssistant, hass_storage: dict[str, Any]
) -> None:
    """Periods, activity and the start of history are saved."""
    memory = await loaded_memory(hass)
    memory.record([dev(A)], NOW, GRACE)
    memory.record([dev(B)], NOW + timedelta(hours=1), GRACE)
    memory.record([dev(A), dev(B)], NOW + timedelta(hours=2), GRACE)
    memory.add_activity([activity(NOW + timedelta(hours=2), event="back")])
    await memory.async_save()

    reloaded = await loaded_memory(hass)
    assert reloaded.get(A).periods == ((NOW, NOW),)
    assert reloaded.activity == memory.activity
    assert reloaded.history_since == NOW


async def test_future_periods_and_activity_are_capped(
    hass: HomeAssistant, hass_storage: dict[str, Any]
) -> None:
    """After the clock goes back, periods and activity aren't in the future."""
    memory = await loaded_memory(hass)
    ahead = NOW + timedelta(hours=3)
    memory.record([dev(A)], ahead, GRACE)
    memory.record([dev(B)], ahead + timedelta(hours=1), GRACE)
    memory.record([dev(A), dev(B)], ahead + timedelta(hours=2), GRACE)
    memory.add_activity([activity(ahead + timedelta(hours=2))])
    memory.record([dev(C)], NOW, GRACE)
    assert memory.get(A).periods == ((NOW, NOW),)
    assert memory.activity[0]["time"] == NOW.isoformat()
    assert memory.history_since == NOW
