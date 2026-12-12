"""The manifest and both test requirement files must ask for the same packages.

Home Assistant installs what manifest.json lists, but Dependabot only reads the
requirements_test*.txt files. If Dependabot raises a version there, this test
fails until manifest.json is raised too, so the fix can't merge half-done while
Home Assistant keeps installing the old version.
"""

from __future__ import annotations

import json
from pathlib import Path
import re

import pytest

ROOT = Path(__file__).parent.parent
MANIFEST = ROOT / "custom_components" / "network_scanner" / "manifest.json"
REQUIREMENT_FILES = ["requirements_test.txt", "requirements_test_oldest.txt"]


def _normalise(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def _pins(lines: list[str]) -> dict[str, str]:
    """Return {package: version} for each `package==version` line."""
    pins = {}
    for line in lines:
        line = line.split("#", 1)[0].strip()
        if "==" in line:
            name, version = line.split("==", 1)
            pins[_normalise(name)] = version.strip()
    return pins


def _manifest_pins() -> dict[str, str]:
    requirements = json.loads(MANIFEST.read_text())["requirements"]
    pins = _pins(requirements)
    # Every manifest requirement must be pinned exactly for this check to work.
    assert len(pins) == len(requirements), requirements
    return pins


@pytest.mark.parametrize("filename", REQUIREMENT_FILES)
def test_requirement_files_match_manifest(filename: str) -> None:
    """Each manifest requirement appears with the same version in the file."""
    file_pins = _pins((ROOT / filename).read_text().splitlines())
    for name, version in _manifest_pins().items():
        assert file_pins.get(name) == version, (
            f"{filename} has {name}=={file_pins.get(name)}, "
            f"manifest.json has {name}=={version}"
        )
