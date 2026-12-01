"""Tests for scripts/render_map.py and scripts/coverage.py."""
import csv
import json
import re
import shutil
import tempfile
import unittest
from pathlib import Path

from helpers import FIXTURES, last_json, run_py, script

FX = FIXTURES / "discover"
CSV = FX / "screen_map_expected.csv"


class RenderTest(unittest.TestCase):
    def setUp(self):
        script("render_map.py")
        self.tmp = tempfile.TemporaryDirectory()
        self.d = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def render(self, csv_path=CSV, out="out", *extra):
        return run_py("render_map.py", "--csv", str(csv_path), "--out-dir", str(self.d / out), "--app", "acme_rent", *extra)

    def test_counts_recomputed_and_stable(self):
        r1 = self.render(CSV, "a")
        self.render(CSV, "b")
        self.assertEqual(r1.returncode, 0, r1.stderr)
        a = (self.d / "a" / "SCREEN_MAP.md").read_bytes()
        self.assertEqual(a, (self.d / "b" / "SCREEN_MAP.md").read_bytes())
        self.assertEqual((self.d / "a" / "GAPS.md").read_bytes(), (self.d / "b" / "GAPS.md").read_bytes())
        text = a.decode()
        rows = list(csv.DictReader(CSV.open(newline="")))
        self.assertIn("Rows: %d." % len(rows), text)
        total = re.search(r"\| Total \|(.*)\|", text).group(1).split("|")
        self.assertEqual(int(total[-1]), len(rows))
        self.assertNotIn("{{", text)
        self.assertEqual(last_json(r1.stdout)["unfilled_placeholders"], 0)

    def test_gaps_doc_has_ranked_table_and_journeys(self):
        shutil.copy(FX / "gaps_expected.json", self.d / "gaps.json")
        shutil.copy(CSV, self.d / "screen_map.csv")
        r = run_py("render_map.py", "--csv", str(self.d / "screen_map.csv"), "--out-dir", str(self.d / "o"))
        self.assertEqual(r.returncode, 0, r.stderr)
        g = (self.d / "o" / "GAPS.md").read_text()
        self.assertIn("| 1 | no-reminders-or-jobs", g)
        self.assertIn("## Journeys per persona", g)
        self.assertIn("### Acme Manager", g)

    def test_missing_column_and_duplicate_id_fail(self):
        bad = self.d / "bad.csv"
        lines = CSV.read_text().splitlines()
        bad.write_text("\n".join([lines[0].replace(",notes", ""), *[ln.rsplit(",", 1)[0] for ln in lines[1:]]]) + "\n")
        self.assertEqual(self.render(bad).returncode, 1)
        dup = self.d / "dup.csv"
        dup.write_text("\n".join(lines + [lines[1]]) + "\n")
        self.assertEqual(self.render(dup).returncode, 1)

    def test_strict_requires_purpose(self):
        self.assertEqual(self.render(CSV, "s", "--strict").returncode, 1)
        self.assertEqual(self.render(CSV, "t").returncode, 0)

    def test_cycle_label_rename(self):
        cfg = self.d / "r.json"
        cfg.write_text(json.dumps({"cycle_label": "Month-end"}))
        self.assertEqual(self.render(CSV, "c", "--resolved", str(cfg)).returncode, 0)
        self.assertIn("### Month-end (1)", (self.d / "c" / "SCREEN_MAP.md").read_text())


class CoverageTest(unittest.TestCase):
    def setUp(self):
        script("coverage.py")
        self.tmp = tempfile.TemporaryDirectory()
        self.d = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_discover_gate(self):
        args = ("discover", "--discovery", str(FX / "discovery_acme.json"), "--repo", str(FX / "acme_rent"))
        r = run_py("coverage.py", *args)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        doc = json.loads((FX / "discovery_acme.json").read_text())
        doc["doctypes"] = [d for d in doc["doctypes"] if d["name"] != "Lease"]
        doc["custom_fields"] = []
        (self.d / "d.json").write_text(json.dumps(doc))
        r = run_py("coverage.py", "discover", "--discovery", str(self.d / "d.json"), "--repo", str(FX / "acme_rent"))
        self.assertEqual(r.returncode, 1)
        out = last_json(r.stdout)
        self.assertEqual(out["missing"]["doctypes"], ["Lease"])
        self.assertEqual(len(out["missing"]["custom_fields"]), 2)

    def test_map_gate(self):
        r = run_py("coverage.py", "map", "--discovery", str(FX / "discovery_acme.json"), "--csv", str(CSV))
        self.assertEqual(r.returncode, 0, r.stdout)
        rows = [ln for ln in CSV.read_text().splitlines() if ",Lease," not in ln]
        (self.d / "m.csv").write_text("\n".join(rows) + "\n")
        r = run_py("coverage.py", "map", "--discovery", str(FX / "discovery_acme.json"), "--csv", str(self.d / "m.csv"))
        self.assertEqual(r.returncode, 1)
        self.assertEqual(last_json(r.stdout)["missing"]["doctypes"], ["Lease"])

    def test_inventory_gate(self):
        plan = {"steps": [{"surface": "Lease"}, {"surface": "DT-landlord-settings"}]}
        (self.d / "plan.json").write_text(json.dumps(plan))
        r = run_py("coverage.py", "inventory", "--csv", str(CSV), "--plan", str(self.d / "plan.json"))
        self.assertEqual(r.returncode, 1)
        miss = last_json(r.stdout)["missing"]["rows_without_capture"]
        self.assertTrue(any("Lease Template" in m for m in miss))
        self.assertFalse(any("(Lease)" in m for m in miss))
        self.assertFalse(any("Landlord Settings" in m for m in miss))
        (self.d / "reg.jsonl").write_text(json.dumps({"lane": "x", "title": "Month-end Rent Run", "path": "a/b.png", "state": "s"}) + "\n")
        r = run_py("coverage.py", "inventory", "--csv", str(CSV), "--plan", str(self.d / "plan.json"), "--register", str(self.d / "reg.jsonl"))
        self.assertNotIn("Month-end Rent Run", json.dumps(last_json(r.stdout)["missing"]))

    def test_usage_errors_exit_2(self):
        self.assertEqual(run_py("coverage.py").returncode, 2)
        self.assertEqual(run_py("coverage.py", "map", "--discovery", "/nope", "--csv", "/nope").returncode, 2)
        self.assertEqual(run_py("coverage.py", "inventory", "--csv", str(CSV)).returncode, 2)


if __name__ == "__main__":
    unittest.main()
