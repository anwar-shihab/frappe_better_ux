"""Shared helpers for tests. Standard library only."""
from __future__ import annotations

import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL = ROOT / "skills" / "frappe-better-ux"
SCRIPTS = SKILL / "scripts"
TEMPLATES = SKILL / "templates"
FIXTURES = ROOT / "tests" / "fixtures"


def script(name: str) -> Path:
    """Return the script path or skip the test when the lane has not delivered it yet."""
    p = SCRIPTS / name
    if not p.is_file():
        raise unittest.SkipTest(f"{name} not built yet")
    return p


def run_py(name: str, *args: str, cwd: Path | None = None, timeout: int = 120):
    p = script(name)
    return subprocess.run([sys.executable, str(p), *args], capture_output=True, text=True,
                          cwd=str(cwd or ROOT), timeout=timeout)


def last_json(stdout: str) -> dict:
    lines = [ln for ln in stdout.strip().splitlines() if ln.strip()]
    return json.loads(lines[-1])
