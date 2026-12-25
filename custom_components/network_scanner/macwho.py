"""Vendor names from macwho (https://github.com/parvez/macwho), if installed.

Like nmap, macwho isn't shipped with the integration. It keeps its own list of
IEEE registrations up to date, so it can name makers that nmap's copy misses.
"""

from __future__ import annotations

import json
import logging
import os
import shutil
import subprocess

_LOGGER = logging.getLogger(__name__)

# The first run downloads the list, so allow more than a lookup needs.
TIMEOUT: float = 30


def find(config_dir: str) -> str | None:
    """Return the macwho program on PATH or in the configuration folder."""
    if path := shutil.which("macwho"):
        return path
    local = os.path.join(config_dir, "macwho")
    if os.path.isfile(local) and os.access(local, os.X_OK):
        return local
    return None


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
