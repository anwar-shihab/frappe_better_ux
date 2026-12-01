"""Tests for scripts/plan_states.py (capture planning). Fictional data only."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "skills" / "frappe-better-ux" / "scripts"
sys.path.insert(0, str(SCRIPTS))
import plan_states as ps  # noqa: E402

DISC = {
    "doctypes": [
        {"name": "Lease", "fields": [
            {"fieldname": "kind", "fieldtype": "Select", "label": "Kind", "options": "Fixed\nPeriodic", "in_standard_filter": 1},
            {"fieldname": "end_date", "fieldtype": "Date", "label": "End date", "depends_on": "eval:doc.kind=='Fixed'"},
            {"fieldname": "flag", "fieldtype": "Check", "label": "Flag"},
            {"fieldname": "note", "fieldtype": "Data", "label": "Note", "depends_on": "eval:doc.flag"},
            {"fieldname": "tab_two", "fieldtype": "Tab Break", "label": "Tab Two"},
            {"fieldname": "tab_three", "fieldtype": "Tab Break", "label": "Tab Three"},
            {"fieldname": "more", "fieldtype": "Section Break", "label": "More Options", "collapsible": 1},
        ]},
        {"name": "Lease Row", "istable": 1, "fields": []},
        {"name": "Rent Settings", "issingle": 1, "fields": []},
    ],
    "reports": [{"name": "Rent Roll", "report_type": "Script Report",
                 "filters": [{"fieldname": "company", "reqd": 1}, {"fieldname": "as_of", "reqd": 1, "default": "Today"}]}],
    "workspaces": [{"name": "Acme Rent"}],
    "pages": ["rent-setup"],
}
CFG = {"capture": {"hints": {"Lease": {"seed": "LEASE-0001", "fill": {"kind": "Fixed"}},
                              "Rent Roll": {"filters_ok": {"company": "Acme Co"}, "filters_bad": [{"as_of": "not-a-date"}]}}}}


def states(plan, lane):
    return [s["state"] for ln in plan["lanes"] if ln["id"] == lane for s in ln["steps"]]


class PlanStatesTest(unittest.TestCase):
    def test_form_states(self):
        plan = ps.build_plan(DISC, CFG, {})
        got = states(plan, "all_forms")
        for want in ["new_empty", "tab_tab_three", "section_more_options", "dep_end_date_when_kind_fixed",
                     "dep_note_when_flag_1", "save_error_mandatory", "filled_unsaved", "existing_seed",
                     "list_default", "list_filtered", "list_report_view", "single_default"]:
            self.assertIn(want, got)
        self.assertNotIn("Lease Row", json.dumps(plan))  # child tables get no screen of their own

    def test_report_workspace_page(self):
        plan = ps.build_plan(DISC, CFG, {})
        self.assertEqual(states(plan, "all_reports"), ["initial", "filters_set", "missing_required_company",
                                                      "bad_filter_1_as_of", "menu_open"])
        self.assertEqual(states(plan, "all_workspaces"), ["full_page", "full_page_long", "mobile"])
        pages = [ln for ln in plan["lanes"] if ln["id"] == "all_pages"][0]["steps"]
        self.assertEqual(pages[0]["url"], "/app/rent-setup")

    def test_numbering_and_ids(self):
        plan = ps.build_plan(DISC, CFG, {})
        for lane in plan["lanes"]:
            self.assertEqual([s["n"] for s in lane["steps"]], list(range(1, len(lane["steps"]) + 1)))
        self.assertEqual(plan["stats"]["steps"], sum(len(ln["steps"]) for ln in plan["lanes"]))

    def test_categories_from_map_and_split(self):
        plan = ps.build_plan(DISC, CFG, {"lease": "day_to_day", "rent roll": "cycle_close"}, max_steps=5)
        ids = [ln["id"] for ln in plan["lanes"]]
        self.assertIn("day_to_day_forms", ids)
        self.assertIn("day_to_day_forms_2", ids)
        self.assertIn("cycle_close_reports", ids)
        self.assertIn("uncategorised_workspaces", ids)

    def test_after_and_changed(self):
        plan = ps.build_plan(DISC, CFG, {}, after=True, changed={"acme rent"})
        self.assertEqual(plan["phase"], "after")
        self.assertEqual([ln["id"] for ln in plan["lanes"]], ["all_workspaces"])

    def test_cli_is_deterministic(self):
        with tempfile.TemporaryDirectory() as d:
            disc, cfg = Path(d, "d.json"), Path(d, "c.json")
            disc.write_text(json.dumps(DISC))
            cfg.write_text(json.dumps(CFG))
            outs = []
            for i in range(2):
                out = Path(d, f"p{i}.json")
                r = subprocess.run([sys.executable, str(SCRIPTS / "plan_states.py"), "--discovery", str(disc),
                                    "--resolved", str(cfg), "--out", str(out)], capture_output=True, text=True)
                self.assertEqual(r.returncode, 0, r.stderr)
                outs.append(out.read_bytes())
            self.assertEqual(outs[0], outs[1])
            missing = subprocess.run([sys.executable, str(SCRIPTS / "plan_states.py"), "--discovery", "/nope.json",
                                      "--out", str(Path(d, "x.json"))], capture_output=True, text=True)
            self.assertEqual(missing.returncode, 2)


if __name__ == "__main__":
    unittest.main()
