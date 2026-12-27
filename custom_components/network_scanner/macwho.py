"""Names from macwho (https://github.com/parvez/macwho), if installed.

Like nmap, macwho isn't shipped with the integration. It keeps its own list of
IEEE registrations up to date, so it can name makers that nmap's copy misses.
"""

from __future__ import annotations

import json
import logging
import os
import re
import shutil
import subprocess
from typing import Any

_LOGGER = logging.getLogger(__name__)

# The first run downloads the list, so allow more than a lookup needs.
TIMEOUT: float = 30

# The first version that can say what a Bluetooth broadcast means.
BLUETOOTH_VERSION = (0, 6, 0)

# The version of each macwho seen, by its path and when the file last changed.
_versions: dict[tuple[str, float], tuple[int, ...] | None] = {}


def find(config_dir: str) -> str | None:
    """Return the newest macwho on PATH or in the configuration folder.

    Some ways to install Home Assistant include one, which can be old. A copy
    in the configuration folder can then replace it.
    """
    found = [path] if (path := shutil.which("macwho")) else []
    local = os.path.join(config_dir, "macwho")
    if os.path.isfile(local) and os.access(local, os.X_OK):
        found.append(local)
    # The first one wins if they are equally new.
    return max(found, key=_rank) if len(found) > 1 else next(iter(found), None)


def _rank(path: str) -> tuple[int, tuple[int, ...]]:
    """Return how new a macwho is, to compare it with another."""
    try:
        version = _version(path)
    except (OSError, subprocess.SubprocessError):
        return 0, ()
    # One without a number was built by hand, so somebody wants to use it.
    return (2, ()) if version is None else (1, version)


def vendors(path: str, macs: list[str]) -> dict[str, str]:
    """Return the vendor of each MAC address that macwho can name.

    Never raises: a scan must work without it.
    """
    try:
        result = subprocess.run(
            [path, "--json", "--quiet", *macs],
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=TIMEOUT,
            check=False,
        )
        # 1 means some addresses have no vendor; the others are still listed.
        if result.returncode not in (0, 1):
            _LOGGER.warning(
                "macwho failed, using nmap's vendor names: %s",
                result.stderr.strip() or f"exit code {result.returncode}",
            )
            return {}
        answers = [json.loads(line) for line in result.stdout.splitlines()]
        return {
            answer["input"]: answer["vendor"]
            for answer in answers
            # "Private" is a registration with its owner hidden.
            if answer["vendor"] not in ("", "Private")
        }
    except (OSError, subprocess.SubprocessError, ValueError, KeyError) as err:
        _LOGGER.warning("macwho failed, using nmap's vendor names: %s", err)
        return {}


def _run(path: str, *args: str, text: str = "") -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [path, *args],
        input=text,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=TIMEOUT,
        check=False,
    )


def _version(path: str) -> tuple[int, ...] | None:
    """Return macwho's version, or None if it doesn't say."""
    key = (path, os.path.getmtime(path))
    if key not in _versions:
        found = re.match(r"v(\d+)\.(\d+)\.(\d+)", _run(path, "version").stdout)
        _versions[key] = tuple(map(int, found.groups())) if found else None
    return _versions[key]


def for_bluetooth(config_dir: str) -> tuple[str | None, str]:
    """Return a macwho that knows Bluetooth, and "ok", "missing" or "old"."""
    if (path := find(config_dir)) is None:
        return None, "missing"
    try:
        version = _version(path)
    except (OSError, subprocess.SubprocessError) as err:
        _LOGGER.warning("macwho doesn't run: %s", err)
        return None, "failed"
    # A version that you built yourself has no number.
    if version is not None and version < BLUETOOTH_VERSION:
        return None, "old"
    return path, "ok"


_MEANING = ("id", "registry", "name", "type", "message", "status", "confidence")


def look_up(path: str, inputs: list[str]) -> dict[str, dict[str, Any]] | None:
    """Return what macwho says about addresses and Bluetooth packets.

    None if it failed. It never raises.
    """
    try:
        result = _run(path, "--json", "--quiet", text="\n".join(inputs) + "\n")
        if result.returncode not in (0, 1):
            _LOGGER.warning(
                "macwho failed, so Bluetooth devices have no names: %s",
                result.stderr.strip() or f"exit code {result.returncode}",
            )
            return None
        answers: dict[str, dict[str, Any]] = {}
        for line in result.stdout.splitlines():
            answer = json.loads(line)
            if "messages" in answer:
                answers[answer["input"]] = {
                    "messages": [
                        {
                            **{key: message[key] for key in _MEANING},
                            # From 0.7.0, such as a battery level.
                            "values": [
                                {"name": value["name"], "value": value["value"]}
                                for value in message.get("values", [])
                            ],
                        }
                        for message in answer["messages"]
                    ],
                    "packet": [
                        {"name": part["name"] or part["type"], "value": part["value"]}
                        for part in answer.get("packet", [])
                    ],
                }
            elif answer["vendor"] not in ("", "Private"):
                answers[answer["input"]] = {"vendor": answer["vendor"]}
    except (
        OSError,
        subprocess.SubprocessError,
        ValueError,
        KeyError,
        TypeError,
    ) as err:
        _LOGGER.warning("macwho failed, so Bluetooth devices have no names: %s", err)
        return None
    return answers
