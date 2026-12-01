"""Smoke-level contract tests for triage, render_map and plan_states. Skipped until the scripts exist."""
import tempfile
import unittest
from pathlib import Path

from helpers import FIXTURES, run_py, script

CSV_COLUMNS = ("id,category,also_used_in,name,kind,status,primary_user,frequency,where,purpose,why,"
               "rule_id,confidence,reachable_from_workspace,lane,notes")


class TriageTest(unittest.TestCase):
    def setUp(self):
        script("triage.py")
        if not (FIXTURES / "discovery_acme.json").is_file():
            self.skipTest("fixture discovery_acme.json missing")

    def test_header_and_stable_bytes(self):
        with tempfile.TemporaryDirectory() as d:
            a, b = Path(d) / "a.csv", Path(d) / "b.csv"
            for out in (a, b):
                r = run_py("triage.py", "--discovery", str(FIXTURES / "discovery_acme.json"), "--out", str(out))
                self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(a.read_bytes(), b.read_bytes())
            self.assertEqual(a.read_text().splitlines()[0], CSV_COLUMNS)


class RenderMapTest(unittest.TestCase):
    def setUp(self):
        script("render_map.py")
        if not (FIXTURES / "screen_map_acme.csv").is_file():
            self.skipTest("fixture screen_map_acme.csv missing")

    def test_stable_bytes(self):
        with tempfile.TemporaryDirectory() as d:
            outs = []
            for n in ("one", "two"):
                od = Path(d) / n
                r = run_py("render_map.py", "--csv", str(FIXTURES / "screen_map_acme.csv"), "--out-dir", str(od))
                self.assertEqual(r.returncode, 0, r.stderr)
                outs.append((od / "SCREEN_MAP.md").read_bytes())
            self.assertEqual(outs[0], outs[1])


class PlanStatesTest(unittest.TestCase):
    def setUp(self):
        script("plan_states.py")
        for f in ("discovery_acme.json", "screen_map_acme.csv"):
            if not (FIXTURES / f).is_file():
                self.skipTest(f"fixture {f} missing")

    def test_idempotent(self):
        with tempfile.TemporaryDirectory() as d:
            a, b = Path(d) / "a.json", Path(d) / "b.json"
            for out in (a, b):
                r = run_py("plan_states.py", "--discovery", str(FIXTURES / "discovery_acme.json"),
                           "--map", str(FIXTURES / "screen_map_acme.csv"), "--out", str(out))
                self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(a.read_bytes(), b.read_bytes())


if __name__ == "__main__":
    unittest.main()
