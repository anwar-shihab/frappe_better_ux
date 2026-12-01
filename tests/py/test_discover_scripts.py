"""Tests for scripts/discover.py: offline parse, golden output, probe, live protocol, fields CSV."""
import ast
import base64
import json
import sys
import tempfile
import unittest
import zlib
from pathlib import Path

from helpers import FIXTURES, SCRIPTS, last_json, run_py, script

sys.path.insert(0, str(SCRIPTS))
FX = FIXTURES / "discover"


def offline(out: Path):
    return run_py("discover.py", "offline", "--repo", str(FX / "acme_rent"), "--app", "acme_rent",
                  "--also-scan", str(FX / "core_stub"), "--out", str(out))


class OfflineTest(unittest.TestCase):
    def setUp(self):
        script("discover.py")
        self.tmp = tempfile.TemporaryDirectory()
        self.out = Path(self.tmp.name) / "d.json"
        r = offline(self.out)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.doc = json.loads(self.out.read_text())

    def tearDown(self):
        self.tmp.cleanup()

    def test_golden_bytes_and_repeat(self):
        self.assertEqual(self.out.read_bytes(), (FX / "discovery_acme.json").read_bytes())
        again = Path(self.tmp.name) / "again.json"
        offline(again)
        self.assertEqual(self.out.read_bytes(), again.read_bytes())

    def test_summary_line_is_one_json(self):
        r = offline(Path(self.tmp.name) / "x.json")
        self.assertEqual(len(r.stdout.strip().splitlines()), 1)
        self.assertTrue(last_json(r.stdout)["ok"])

    def test_no_personal_hook_values(self):
        text = self.out.read_text()
        for needle in ("dev@example.com", "Example Publisher", "Fictional rent roll app"):
            self.assertNotIn(needle, text)
        self.assertNotIn("app_email", self.doc["hooks"]["acme_rent"])

    def test_doctypes_and_flags(self):
        dts = {d["name"]: d for d in self.doc["doctypes"]}
        self.assertEqual(sorted(dts), ["Audit Note", "Landlord Profile", "Landlord Settings", "Lease", "Lease Template", "Rent Schedule"])
        self.assertEqual(dts["Lease"]["is_submittable"], 1)
        self.assertEqual(dts["Landlord Settings"]["issingle"], 1)
        self.assertEqual(dts["Rent Schedule"]["istable"], 1)
        self.assertEqual(dts["Lease"]["field_count"], 5)
        self.assertEqual(dts["Lease"]["permissions"][0]["role"], "Acme Manager")

    def test_workspace_blocks_parsed(self):
        ws = self.doc["workspaces"][0]
        self.assertEqual([b["type"] for b in ws["content_blocks"]], ["header", "shortcut", "shortcut", "shortcut", "header", "shortcut", "shortcut"])
        self.assertEqual(ws["content_blocks"][0]["ref"], "Daily")
        self.assertEqual(ws["summary"]["shortcut_count"], 5)
        self.assertFalse(ws["summary"]["has_insight"])
        self.assertEqual(len(self.doc["navigation_targets"]), 5)

    def test_source_scans(self):
        names = {w["name"]: w for w in self.doc["whitelisted_methods"]}
        self.assertEqual(sorted(names), ["fix_orphan_schedules", "get_rent_due", "ping_public"])
        self.assertEqual(names["ping_public"]["allow_guest"], 1)
        buttons = {b["label"]: b for b in self.doc["form_buttons"]}
        self.assertEqual(buttons["Link to lease"]["doctype"], "Sales Invoice")
        self.assertEqual(self.doc["patches"][0], {"app": "acme_rent", "patch": "acme_rent.patches.v1.rename_old_field", "section": "pre_model_sync"})
        self.assertEqual(len(self.doc["banner_calls"]), 1)
        self.assertEqual(self.doc["reports"][0]["filters"], ["from_date", "to_date", "company"])

    def test_touched_doctypes_use_core_flags(self):
        t = {x["name"]: x for x in self.doc["touched_doctypes"]}
        self.assertEqual(t["Sales Invoice"]["is_submittable"], 1)
        self.assertEqual(sorted(t["Sales Invoice"]["via"]), ["custom_field", "hook:doc_events", "hook:doctype_js"])
        self.assertEqual(t["Customer"]["custom_field_count"], 1)

    def test_fields_csv(self):
        out = Path(self.tmp.name) / "f.csv"
        r = run_py("discover.py", "fields", "--discovery", str(FX / "discovery_acme.json"), "--out", str(out))
        self.assertEqual(r.returncode, 0, r.stderr)
        lines = out.read_text().splitlines()
        self.assertTrue(lines[0].startswith("doctype,origin,idx,fieldname"))
        self.assertEqual(last_json(r.stdout)["rows"], len(lines) - 1)
        self.assertTrue(any(ln.startswith("Customer,custom_field:fixture,1,acme_tenant_ref") for ln in lines))

    def test_bad_repo_exits_2(self):
        r = run_py("discover.py", "offline", "--repo", self.tmp.name, "--app", "nope", "--out", str(self.out))
        self.assertEqual(r.returncode, 2)

    def test_usage_exit_2(self):
        self.assertEqual(run_py("discover.py").returncode, 2)


class PureHelpersTest(unittest.TestCase):
    def setUp(self):
        script("discover.py")
        import discover
        self.d = discover

    def test_pick_drops_falsy(self):
        self.assertEqual(self.d.pick({"a": 0, "b": "x", "c": None, "d": []}, ("a", "b", "c", "d")), {"b": "x"})
        self.assertEqual(self.d.pick({"a": 0}, ("a",), always=("a",)), {"a": 0})

    def test_scrub(self):
        self.assertEqual(self.d.scrub("Acme Rent-Roll"), "acme_rent_roll")

    def test_parse_content_variants(self):
        self.assertEqual(self.d.parse_content(""), [])
        self.assertEqual(self.d.parse_content("not json"), [{"type": "invalid_json"}])
        blocks = self.d.parse_content(json.dumps([{"type": "number_card", "data": {"number_card_name": "X", "col": 4}}]))
        self.assertEqual(blocks, [{"type": "number_card", "ref": "X", "col": 4}])

    def test_lit_handles_dynamic(self):
        node = ast.parse('{"a": _("Hello"), "b": some.call(), "c": [1, -2]}', mode="eval").body
        self.assertEqual(self.d.lit(node), {"a": "Hello", "b": "<expr: some.call()>", "c": [1, -2]})

    def test_payload_round_trip(self):
        payload = self.d.build_payload(["acme_rent"], [], "acme")
        lines = payload.strip().splitlines()
        self.assertEqual(len(lines), 2)
        self.assertEqual(lines[1], "exit()")
        ast.parse(lines[0])
        blob = lines[0].split("b64decode('")[1].split("'")[0]
        self.assertEqual(zlib.decompress(base64.b64decode(blob)).decode(), (SCRIPTS / "discover.py").read_text())

    def test_code_custom_fields_ignores_plain_dict_keys(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "x.py").write_text('F = {"Customer": [{"fieldname": "a", "fieldtype": "Data"}], "fields": [{"fieldname": "b"}]}\n')
            rows = self.d.code_custom_fields(Path(d))
        self.assertEqual([(r["dt"], r["fieldname"]) for r in rows], [("Customer", "a")])


class LiveProtocolTest(unittest.TestCase):
    """Run the real payload through a fake console (no bench needed)."""

    def setUp(self):
        script("discover.py")
        self.tmp = tempfile.TemporaryDirectory()
        self.pkg = str(FX / "acme_rent")

    def tearDown(self):
        self.tmp.cleanup()

    def run_live(self, *extra):
        out = Path(self.tmp.name) / "live.json"
        cmd = "%s %s %s %s" % (sys.executable, FX / "fake_console.py", self.pkg, " ".join(extra))
        r = run_py("discover.py", "live", "--bench-cmd", cmd, "--bench", "/unused", "--site", "s", "--apps", "acme_rent", "--out", str(out))
        return r, out

    def test_live_reads_marked_json(self):
        r, out = self.run_live()
        self.assertEqual(r.returncode, 0, r.stderr)
        doc = json.loads(out.read_text())
        self.assertEqual(doc["mode"], "live")
        self.assertEqual(doc["frappe_version"], "16.0.0-test")
        self.assertEqual(doc["modules"], ["Acme Rent"])
        self.assertEqual(len(doc["whitelisted_methods"]), 3)
        self.assertEqual(doc["doctypes"], [])  # the fake site has no DocType rows

    def test_live_payload_error_exits_1(self):
        r, out = self.run_live("--fail")
        self.assertEqual(r.returncode, 1)
        self.assertFalse(out.exists())
        self.assertFalse(last_json(r.stdout)["ok"])

    def test_dry_run_runs_nothing(self):
        r = run_py("discover.py", "live", "--dry-run", "--bench", "/b", "--site", "s", "--apps", "a", "--out", "/nonexistent/x.json")
        self.assertEqual(r.returncode, 0)
        self.assertTrue(last_json(r.stdout)["dry_run"])


class ProbeTest(unittest.TestCase):
    def setUp(self):
        script("discover.py")
        self.tmp = tempfile.TemporaryDirectory()
        self.fr = Path(self.tmp.name) / "apps" / "frappe" / "frappe"
        (self.fr / "desk/doctype/sidebar").mkdir(parents=True)
        (self.fr / "desk/doctype/sidebar/sidebar.json").write_text("{}")
        (self.fr / "desk/doctype/workspace_sidebar").mkdir(parents=True)
        (self.fr / "desk/doctype/workspace_sidebar/workspace_sidebar.py").write_text("# inert archive, nothing reads this\n")
        (self.fr / "public/js/frappe/ui/components").mkdir(parents=True)
        (self.fr / "public/js/frappe/ui/components/stepper.js").write_text("class Stepper {}\n")
        (self.fr / "public/scss").mkdir(parents=True)
        (self.fr / "public/scss/v.scss").write_text(":root {\n  --surface-base: #fff;\n}\n")
        (self.fr / "__init__.py").write_text('__version__ = "16.9.9"\n')

    def tearDown(self):
        self.tmp.cleanup()

    def test_probe_findings_have_evidence(self):
        out = Path(self.tmp.name) / "caps.json"
        r = run_py("discover.py", "probe", "--bench", self.tmp.name, "--out", str(out))
        self.assertEqual(r.returncode, 0, r.stderr)
        caps = json.loads(out.read_text())
        m = caps["mechanisms"]
        self.assertEqual(caps["frappe_version"], "16.9.9")
        self.assertTrue(m["doctype:Sidebar"]["present"])
        self.assertFalse(m["doctype:Dock"]["present"])
        self.assertTrue(m["workspace_sidebar_inert"]["present"])
        self.assertEqual(m["workspace_sidebar_inert"]["evidence"], "frappe/desk/doctype/workspace_sidebar/workspace_sidebar.py:1")
        self.assertTrue(m["js_stepper"]["present"])
        self.assertEqual(m["token:--surface-base"]["evidence"].rsplit(":", 1)[1], "2")
        self.assertFalse(m["icons_lucide_sprite"]["present"])

    def test_probe_not_a_bench_exits_2(self):
        self.assertEqual(run_py("discover.py", "probe", "--bench", "/nonexistent").returncode, 2)


if __name__ == "__main__":
    unittest.main()
