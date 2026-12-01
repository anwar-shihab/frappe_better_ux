"""Rule-by-rule tests for scripts/triage.py (R01-R14, X-rules), golden CSV and gaps."""
import csv
import json
import sys
import tempfile
import unittest
from pathlib import Path

from helpers import FIXTURES, SCRIPTS, last_json, run_py, script

sys.path.insert(0, str(SCRIPTS))
FX = FIXTURES / "discover"


def dt(name, fields=(), perms=(), **kw):
    fl = [{"fieldname": "f%d" % i, "fieldtype": t} for i, t in enumerate(fields)]
    d = {"name": name, "fields": fl, "field_count": len(fl), "permissions": list(perms)}
    d.update(kw)
    return d


def p(role, **kw):
    return dict({"role": role, "read": 1}, **kw)


class RuleTest(unittest.TestCase):
    def setUp(self):
        script("triage.py")
        import triage
        self.t = triage

    def rows(self, disc, cfg=None):
        rows, ctx = self.t.build_rows(disc, cfg or {})
        return {r["name"]: r for r in rows}, rows, ctx

    def test_rule_table_lists_r01_to_r14(self):
        ids = [r["id"] for r in self.t.RULES]
        for n in range(1, 15):
            self.assertIn("R%02d" % n, ids)

    def test_r01_single(self):
        r, *_ = self.rows({"doctypes": [dt("Foo Settings", ["Data"], issingle=1)]})
        self.assertEqual((r["Foo Settings"]["category"], r["Foo Settings"]["rule_id"], r["Foo Settings"]["confidence"]), ("configuration", "R01", "high"))

    def test_r02_settings_like(self):
        r, *_ = self.rows({"doctype": [], "doctypes": [dt("Shop Profile", ["Data"] * 4, [p("Mgr", write=1)])]})
        self.assertEqual((r["Shop Profile"]["category"], r["Shop Profile"]["rule_id"], r["Shop Profile"]["also_used_in"]), ("onboarding", "R02", "configuration"))

    def test_r03_code_list(self):
        r, *_ = self.rows({"doctypes": [dt("Tax Reason", ["Data", "Link"], [p("Mgr", write=1)])]})
        self.assertEqual((r["Tax Reason"]["category"], r["Tax Reason"]["rule_id"], r["Tax Reason"]["frequency"]), ("configuration", "R03", "yearly"))

    def test_r04_master_and_r05_submittable_touched(self):
        d = {"touched_doctypes": [{"name": "Item", "via": ["custom_field"]}, {"name": "Sales Invoice", "via": ["custom_field"], "is_submittable": 1},
                                  {"name": "Gadget", "via": ["custom_field"]}],
             "custom_fields": [{"dt": "Item", "fieldname": "x_a"}, {"dt": "Item", "fieldname": "x_b"}]}
        r, *_ = self.rows(d)
        self.assertEqual((r["Item form additions"]["rule_id"], r["Item form additions"]["category"]), ("R04", "onboarding"))
        self.assertIn("2 custom fields: x_a, x_b", r["Item form additions"]["notes"])
        self.assertEqual(r["Sales Invoice form additions"]["rule_id"], "R05")
        self.assertEqual(r["Gadget form additions"]["rule_id"], "R13")

    def test_r05_child_inherits_parent(self):
        parent = dt("Order", ["Table"], [p("Op", write=1, create=1)], is_submittable=1)
        parent["fields"][0]["options"] = "Order Line"
        r, *_ = self.rows({"doctypes": [parent, dt("Order Line", ["Data"], istable=1)]})
        self.assertEqual((r["Order Line"]["kind"], r["Order Line"]["category"], r["Order Line"]["rule_id"]), ("child table", "day_to_day", "R05"))

    def test_r06_r07_reports(self):
        d = {"reports": [{"name": "Run", "report_type": "Script Report", "filters": ["from_date", "company"]},
                         {"name": "Plain", "report_type": "Script Report", "filters": ["company"]},
                         {"name": "Builder", "report_type": "Report Builder", "filters": []}]}
        r, *_ = self.rows(d)
        self.assertEqual((r["Run"]["category"], r["Run"]["rule_id"]), ("cycle_close", "R06"))
        self.assertEqual((r["Plain"]["category"], r["Plain"]["rule_id"]), ("insight", "R07"))
        self.assertEqual(r["Builder"]["rule_id"], "R07")

    def test_r06_falls_back_when_no_cycle_category(self):
        d = {"reports": [{"name": "Run", "report_type": "Script Report", "filters": ["from_date"]}]}
        r, *_ = self.rows(d, {"categories": ["onboarding", "day_to_day", "insight", "configuration", "admin_tools"]})
        self.assertEqual(r["Run"]["category"], "insight")
        self.assertEqual(r["Run"]["rule_id"], "R06")

    def test_r08_insight(self):
        d = {"number_cards": [{"name": "N"}], "dashboard_charts": [{"name": "C"}], "dashboards": [{"name": "D"}]}
        r, *_ = self.rows(d)
        self.assertEqual({r[k]["category"] for k in "NCD"}, {"insight"})
        self.assertEqual({r[k]["confidence"] for k in "NCD"}, {"high"})

    def test_r09_admin_names(self):
        d = {"whitelisted_methods": [{"name": "fix_x", "path": "a.fix_x", "file": "a.py", "line": 1}, {"name": "get_x", "path": "a.get_x", "file": "a.py", "line": 5}],
             "form_buttons": [{"label": "Rebuild all", "doctype": "Foo", "file": "f.js", "line": 3}],
             "patches": [{"patch": "a.b"}], "commands": [{"name": "do-it", "file": "commands/x.py"}], "hooks": {"app": {"after_install": "a.install"}}}
        r, rows, _ = self.rows(d)
        self.assertEqual(r["a.fix_x"]["rule_id"], "R09")
        self.assertNotIn("a.get_x", r)
        self.assertEqual(r["Rebuild all (on Foo)"]["category"], "admin_tools")
        self.assertEqual({x["rule_id"] for x in rows}, {"R09"})

    def test_r10_roles(self):
        r, *_ = self.rows({"doctypes": [dt("Admin Thing", ["Data"] * 12, [p("System Manager", write=1)]), dt("Ref Data", ["Data"] * 12, [p("Auditor")])]})
        self.assertEqual((r["Admin Thing"]["category"], r["Admin Thing"]["rule_id"], r["Admin Thing"]["confidence"]), ("admin_tools", "R10", "low"))
        self.assertEqual((r["Ref Data"]["category"], r["Ref Data"]["rule_id"]), ("configuration", "R10"))

    def test_r11_doc_events(self):
        d = {"hooks": {"app": {"doc_events": {"Sales Invoice": {"validate": "a.v", "on_submit": ["a.s", "a.t"], "on_trash": "a.x"}, "*": {"validate": "a.all"}}}}}
        r, rows, _ = self.rows(d)
        self.assertEqual(sorted(r), ["Sales Invoice: on_submit checks", "Sales Invoice: validate checks"])
        self.assertEqual(r["Sales Invoice: on_submit checks"]["frequency"], "never (automatic)")
        self.assertIn("2 handlers", r["Sales Invoice: on_submit checks"]["notes"])

    def test_r12_settings_group_overrides_low_confidence(self):
        ws = {"name": "W", "summary": {"has_insight": False, "shortcut_count": 2, "link_count": 0, "number_card_count": 0, "chart_count": 0},
              "content_blocks": [{"type": "header", "ref": "Daily"}, {"type": "shortcut", "ref": "Plain"}, {"type": "header", "ref": "Setup"}, {"type": "shortcut", "ref": "Odd"}],
              "shortcuts": [{"label": "Plain", "type": "DocType", "link_to": "Plain"}, {"label": "Odd", "type": "DocType", "link_to": "Odd"}], "links": []}
        d = {"doctypes": [dt("Plain", ["Data"] * 12, [p("Op", write=1)]), dt("Odd", ["Data"] * 12, [p("Op", write=1)])], "workspaces": [ws],
             "navigation_targets": [{"kind": "DocType", "name": "Plain", "from": "w"}, {"kind": "DocType", "name": "Odd", "from": "w"}]}
        r, *_ = self.rows(d)
        self.assertEqual((r["Odd"]["category"], r["Odd"]["rule_id"]), ("configuration", "R12"))
        self.assertEqual((r["Plain"]["category"], r["Plain"]["frequency"]), ("day_to_day", "daily"))
        self.assertEqual(r["Plain"]["reachable_from_workspace"], "y")

    def test_r13_one_row_per_target_doctype(self):
        d = {"touched_doctypes": [{"name": "Customer", "via": ["custom_field"]}],
             "custom_fields": [{"dt": "Customer", "fieldname": "a"}, {"dt": "Customer", "fieldname": "b"}, {"dt": "Customer", "fieldname": "c"}]}
        _, rows, _ = self.rows(d)
        self.assertEqual(len([x for x in rows if x["kind"] == "form section"]), 1)

    def test_r14_gap_only_with_deadline_field_and_no_scheduler(self):
        base = {"doctypes": [dt("Lic", ["Date"], [p("Op", write=1)])]}
        base["doctypes"][0]["fields"][0]["fieldname"] = "valid_upto"
        for hooks, expect in (({}, True), ({"app": {"scheduler_events": {"daily": ["a.b"]}}}, False)):
            d = dict(base, hooks=hooks)
            rows, ctx = self.t.build_rows(d, {})
            gaps = self.t.build_gaps(d, rows, ctx)
            self.assertEqual(any(g["taxonomy"] == "no-reminders-or-jobs" for g in gaps), expect)

    def test_persona_mapping(self):
        d = {"doctypes": [dt("Doc", ["Data"] * 30, [p("Mgr", write=1, submit=1), p("System Manager", write=1)])]}
        r, *_ = self.rows(d, {"role_persona": {"Mgr": "owner"}})
        self.assertEqual(r["Doc"]["primary_user"], "owner")

    def test_unique_ids(self):
        d = {"form_buttons": [{"label": "Do", "doctype": "A", "file": "a.js", "line": 1}, {"label": "Do", "doctype": "A", "file": "b.js", "line": 1}]}
        _, rows, _ = self.rows(d)
        self.assertEqual(len({x["id"] for x in rows}), len(rows))


class GoldenTest(unittest.TestCase):
    def setUp(self):
        script("triage.py")
        self.tmp = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.tmp.cleanup()

    def triage(self, name):
        out = Path(self.tmp.name) / name / "screen_map.csv"
        r = run_py("triage.py", "--discovery", str(FX / "discovery_acme.json"), "--out", str(out))
        self.assertEqual(r.returncode, 0, r.stderr)
        return out, r

    def test_golden_csv_and_gaps_and_stability(self):
        a, r = self.triage("a")
        b, _ = self.triage("b")
        self.assertEqual(a.read_bytes(), (FX / "screen_map_expected.csv").read_bytes())
        self.assertEqual(a.read_bytes(), b.read_bytes())
        self.assertEqual((a.parent / "gaps.json").read_bytes(), (FX / "gaps_expected.json").read_bytes())
        s = last_json(r.stdout)
        self.assertEqual(s["rows"], 19)
        self.assertEqual(s["needs_llm"], 9)

    def test_csv_shape(self):
        a, _ = self.triage("c")
        rows = list(csv.DictReader(a.open(newline="")))
        self.assertEqual(list(rows[0]), "id,category,also_used_in,name,kind,status,primary_user,frequency,where,purpose,why,rule_id,confidence,reachable_from_workspace,lane,notes".split(","))
        self.assertTrue(all(r["purpose"] == "" and r["why"] == "" for r in rows))
        self.assertTrue(all(r["status"] == "built" for r in rows))
        self.assertEqual({r["rule_id"] for r in rows} >= {"R01", "R02", "R03", "R04", "R05", "R06", "R07", "R08", "R09", "R10", "R11"}, True)

    def test_list_rules_and_usage(self):
        r = run_py("triage.py", "--list-rules")
        self.assertEqual(r.returncode, 0)
        self.assertEqual(json.loads(r.stdout)[0]["id"], "R01")
        self.assertEqual(run_py("triage.py").returncode, 2)
        self.assertEqual(run_py("triage.py", "--discovery", "/nonexistent", "--out", "/tmp/x.csv").returncode, 2)


if __name__ == "__main__":
    unittest.main()
