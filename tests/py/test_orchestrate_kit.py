"""Tests for fbux_config.py, swarmkit.py and wait_for.sh (lane b-orchestrate). Standard library only."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from helpers import ROOT, SCRIPTS, TEMPLATES, run_py

sys.path.insert(0, str(SCRIPTS))
try:
    import fbux_config as C
    import swarmkit as S
except ImportError:  # lane not built yet
    C = S = None


def need_kit():
    if C is None:
        raise unittest.SkipTest("orchestrate scripts not built yet")


ACME = {
    "app": "acme_rent",
    "product": "Rent roll for small landlords",
    "benches": {"v16": {"path": "/srv/b16", "site": "a16.localhost", "url": "http://a16.localhost:8000"},
                "v15": {"path": "/srv/b15", "site": "a15.localhost", "url": "http://a15.localhost:8001"}},
}


def plan_units(*specs):
    """specs: (id, deps, outputs[, extra]) -> unit dicts with an inline body."""
    out = []
    for sp in specs:
        u = {"id": sp[0], "deps": sp[1], "outputs": sp[2], "body": "Role body of {{id}} for {{app}}."}
        if len(sp) > 3:
            u.update(sp[3])
        out.append(u)
    return out


class Work:
    """Temporary run workspace with a JSON plan."""

    def __init__(self, units, extra=None, cfg=None):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "run"
        self.root.mkdir()
        plan = {"version": 1, "name": "t", "units": units}
        plan.update(extra or {})
        self.plan = self.root / "units.json"
        self.plan.write_text(json.dumps(plan))
        self.cfg = Path(self.tmp.name) / "fbux.json"
        c = dict(ACME, root=str(self.root))
        c.update(cfg or {})
        self.cfg.write_text(json.dumps(c))

    def run(self, *args, check=None):
        flags = ["--config", str(self.cfg), "--cpus", "4", "--ram-gb", "16"]
        r = run_py("swarmkit.py", args[0], *flags, *args[1:])
        if check is not None:
            assert r.returncode == check, (r.returncode, r.stdout, r.stderr)
        return r

    def out(self, *args, check=0):
        r = self.run(*args, check=check)
        return json.loads(r.stdout.strip().splitlines()[-1])

    def done(self, *ids):
        d = self.root / "status" / "done"
        d.mkdir(parents=True, exist_ok=True)
        for i in ids:
            (d / (i + ".done")).write_text("2026-01-01T00:00:00Z ok\n")

    def close(self):
        self.tmp.cleanup()


class ConfigTest(unittest.TestCase):
    def setUp(self):
        need_kit()

    def test_auto_per_workflow(self):
        self.assertEqual([C.auto_per_workflow(n) for n in (1, 2, 4, 8, 18, 64)], [1, 1, 2, 6, 16, 16])

    def test_auto_max_workflows_from_ram(self):
        self.assertEqual(C.auto_max_workflows(16, 2), 4)
        self.assertEqual(C.auto_max_workflows(15, 2), 3)
        self.assertEqual(C.auto_max_workflows(1, 8), 1)

    def test_validate_reports_typo_with_hint(self):
        errs, _ = C.validate(dict(ACME, benchs={}))
        self.assertTrue(any("benches" in e for e in errs), errs)

    def test_validate_rejects_password_and_bad_fallback(self):
        errs, _ = C.validate(dict(ACME, login={"password": "x"}, target={"version": 15, "fallback": 15}))
        self.assertTrue(any("never store a password" in e for e in errs))
        self.assertTrue(any("cannot have a fallback" in e for e in errs))

    def test_custom_category_needs_question(self):
        errs, _ = C.validate(dict(ACME, categories=["onboarding", {"id": "partner_portal"}]))
        self.assertTrue(any("needs a 'question'" in e for e in errs), errs)

    def test_resolve_defaults_labels_and_cycle_label(self):
        cfg = C.resolve(dict(ACME, cycle_label="Month-end"), "/w", cpus=4, ram_gb=16)
        self.assertEqual(cfg["category_labels"]["cycle_close"], "Month-end")
        self.assertEqual(cfg["category_labels"]["day_to_day"], "Day-to-day")
        self.assertEqual(cfg["concurrency"]["per_workflow"], 2)
        self.assertEqual(cfg["concurrency"]["max_workflows"], 4)
        self.assertEqual(cfg["prefix"], "acme")
        self.assertEqual(cfg["root"], "/w/fbux-work")

    def test_resolve_is_deterministic(self):
        a = C.dumps(C.resolve(dict(ACME), "/w", cpus=4, ram_gb=16))
        b = C.dumps(C.resolve(dict(ACME), "/w", cpus=4, ram_gb=16))
        self.assertEqual(a, b)

    def test_explicit_concurrency_is_kept(self):
        cfg = C.resolve(dict(ACME, concurrency={"per_workflow": 5, "max_workflows": 7}), "/w", cpus=2, ram_gb=2)
        self.assertEqual((cfg["concurrency"]["per_workflow"], cfg["concurrency"]["max_workflows"]), (5, 7))

    def test_cli_error_is_json_and_exit_2(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "c.json"
            p.write_text(json.dumps({"app": "Bad Name"}))
            r = run_py("fbux_config.py", "check", "--config", str(p))
            self.assertEqual(r.returncode, 2)
            self.assertFalse(json.loads(r.stdout)["ok"])


class GraphTest(unittest.TestCase):
    def setUp(self):
        need_kit()

    def test_topo_levels_and_order(self):
        order, level, cycle = S.topo({"a": [], "b": ["a"], "c": ["a"], "d": ["b", "c"]})
        self.assertEqual(order, ["a", "b", "c", "d"])
        self.assertEqual(level, {"a": 0, "b": 1, "c": 1, "d": 2})
        self.assertEqual(cycle, [])

    def test_cycle_is_printed_closed(self):
        _, _, cycle = S.topo({"a": ["c"], "b": ["a"], "c": ["b"], "x": []})
        self.assertEqual(cycle[0], cycle[-1])
        self.assertEqual(set(cycle), {"a", "b", "c"})

    def test_critical_path_prefers_longest_then_smallest_id(self):
        deps = {"a": [], "b": ["a"], "c": ["a"], "d": ["b", "c"]}
        order, _, _ = S.topo(deps)
        self.assertEqual(S.critical_path(order, deps), (["a", "b", "d"], 3))

    def test_paths_conflict(self):
        self.assertTrue(S.paths_conflict("notes/a/", "notes/a/x.md"))
        self.assertTrue(S.paths_conflict("notes/a.md", "notes/a.md"))
        self.assertFalse(S.paths_conflict("notes/a.md", "notes/ab.md"))
        self.assertFalse(S.paths_conflict("notes/a/", "notes/ab/"))

    def test_effective_levels(self):
        deps = {"a": [], "b": ["a"], "c": ["b"]}
        self.assertEqual(S.effective_levels(deps, set()), {"a": 0, "b": 1, "c": 2})
        self.assertEqual(S.effective_levels(deps, {"a"}), {"b": 0, "c": 1})


class ValidateGenTest(unittest.TestCase):
    def setUp(self):
        need_kit()
        self.w = []

    def tearDown(self):
        for w in self.w:
            w.close()

    def work(self, units, **kw):
        w = Work(units, **kw)
        self.w.append(w)
        return w

    def test_valid_plan_reports_sizing(self):
        w = self.work(plan_units(("a", [], ["notes/a.md"]), ("b", ["a"], ["notes/b.md"])))
        d = w.out("validate")
        self.assertTrue(d["ok"])
        self.assertEqual(d["critical_path"], ["a", "b"])
        self.assertEqual(d["sizing"]["per_workflow"], 2)
        self.assertEqual(d["sizing"]["agents_at_once"], 8)

    def test_errors_exit_1(self):
        cases = {
            "is not a unit": plan_units(("a", ["zz"], ["notes/a.md"])),
            "duplicate unit id": plan_units(("a", [], ["notes/a.md"]), ("a", [], ["notes/b.md"])),
            "dependency cycle": plan_units(("a", ["b"], ["x"]), ("b", ["a"], ["y"])),
            "outputs overlap": plan_units(("a", [], ["notes/"]), ("b", [], ["notes/b.md"])),
            "outside its lane": plan_units(("a", [], ["plans/a.md"], {"lane": ["notes/"]})),
            "unresolved placeholders": plan_units(("a", [], ["x.md"], {"body": "needs {{nope}}"})),
            "relative path under the run root": plan_units(("a", [], ["../x.md"])),
        }
        for needle, units in cases.items():
            with self.subTest(needle):
                w = self.work(units)
                r = w.run("validate", check=1)
                self.assertIn(needle, r.stdout)

    def test_unknown_unit_key_is_an_error(self):
        w = self.work(plan_units(("a", [], ["x.md"], {"colour": "red"})))
        self.assertIn("unknown key", w.run("validate", check=1).stdout)

    def test_warnings_long_chain_and_many_deps(self):
        chain = [("u%02d" % i, ["u%02d" % (i - 1)] if i else [], ["n/u%02d.md" % i]) for i in range(10)]
        w = self.work(plan_units(*chain), extra={"wait_cap_min": 60})
        d = w.out("validate")
        self.assertTrue(any("exceeds the wait cap" in x for x in d["warnings"]))
        many = [("d%02d" % i, [], ["n/d%02d.md" % i]) for i in range(13)] + [("z", ["d%02d" % i for i in range(13)], ["n/z.md"])]
        w2 = self.work(plan_units(*many))
        self.assertTrue(any("more than 12" in x for x in w2.out("validate")["warnings"]))
        self.assertEqual(w2.run("validate", "--strict").returncode, 1)

    def test_gen_is_byte_identical_and_complete(self):
        w = self.work(plan_units(("a", [], ["notes/a.md"]), ("b", ["a"], ["notes/b.md"])))
        d1 = w.out("gen")
        self.assertEqual(d1["written"], ["a", "b"])
        first = {p.name: p.read_bytes() for p in (w.root / "specs").iterdir()}
        d2 = w.out("gen")
        self.assertEqual(d2["written"], [])
        self.assertEqual(d2["unchanged"], ["a", "b"])
        self.assertEqual(first, {p.name: p.read_bytes() for p in (w.root / "specs").iterdir()})
        a, b = first["a.md"].decode(), first["b.md"].decode()
        self.assertFalse(a.startswith("STEP 0"))
        self.assertTrue(b.startswith("STEP 0 - WAIT FOR DEPENDENCIES."))
        self.assertIn(str(w.root / "status" / "done" / "a.done"), b.splitlines()[0])
        for text, uid in ((a, "a"), (b, "b")):
            last = text.rstrip().splitlines()[-1]
            self.assertTrue(last.startswith("FINISH:"))
            self.assertIn("%s.done" % uid, last)
            self.assertNotIn("{{", text)
        self.assertIn("Role body of b for acme_rent.", b)

    def test_gen_pending_skips_done_units(self):
        w = self.work(plan_units(("a", [], ["notes/a.md"]), ("b", ["a"], ["notes/b.md"])))
        w.done("a")
        d = w.out("gen", "--pending")
        self.assertEqual((d["written"], d["skipped_done"]), (["b"], ["a"]))
        self.assertFalse((w.root / "specs" / "a.md").exists())

    def test_gen_dry_run_writes_nothing(self):
        w = self.work(plan_units(("a", [], ["notes/a.md"])))
        self.assertEqual(w.out("gen", "--dry-run")["written"], ["a"])
        self.assertFalse((w.root / "specs").exists())

    def test_wait_cap_comes_from_plan(self):
        w = self.work(plan_units(("a", [], ["a.md"]), ("b", ["a"], ["b.md"])), extra={"wait_cap_min": 77})
        w.out("gen")
        self.assertIn("for up to 77 minutes in total", (w.root / "specs" / "b.md").read_text())

    def test_custom_preamble_and_role_file(self):
        w = self.work([{"id": "a", "deps": [], "outputs": ["a.md"], "role": "r/role.md"}],
                      extra={"preamble": "r/pre.md"})
        (w.root / "r").mkdir()
        (w.root / "r" / "role.md").write_text("ROLE {{id}}\n")
        (w.root / "r" / "pre.md").write_text("PRE {{root}}\n")
        w.out("gen")
        text = (w.root / "specs" / "a.md").read_text()
        self.assertTrue(text.startswith("PRE %s\n\nROLE a\n\nFINISH:" % w.root), text)

    def test_structure_only_validation_without_root(self):
        r = run_py("swarmkit.py", "validate", "--units", str(ROOT / "tests" / "fixtures" / "units_ok.yaml"))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


class LaunchStatusTest(unittest.TestCase):
    def setUp(self):
        need_kit()
        units = plan_units(("p1", [], ["n/p1.md"]), ("p2", [], ["n/p2.md"]), ("p3", [], ["n/p3.md"]),
                           ("p4", [], ["n/p4.md"]), ("w1", ["p1"], ["n/w1.md"]), ("w2", ["p2"], ["n/w2.md"]),
                           ("deep", ["w1"], ["n/deep.md"], {"model": "opus"}))
        self.w = Work(units)

    def tearDown(self):
        self.w.close()

    def test_bins_mix_ready_first_and_cap_waiters(self):
        d = self.w.out("launch")
        self.assertEqual(d["per_workflow"], 2)
        for b in d["bins"]:
            self.assertLessEqual(len(b["units"]), 2)
            self.assertEqual(b["units"], b["ready"] + b["waiting"])
        flat = [u for b in d["bins"] for u in b["units"]]
        self.assertEqual(sorted(flat), sorted(set(flat)))
        self.assertEqual(d["waiter_budget"], 2)  # floor(2 per workflow x 4 workflows x 0.33)
        self.assertEqual(sum(len(b["waiting"]) for b in d["bins"]), 2)
        self.assertTrue(all(len(b["waiting"]) <= 1 for b in d["bins"]))
        self.assertNotIn("deep", flat)
        reasons = {x["id"]: x["reason"] for x in d["deferred"]}
        self.assertIn("not yet within one level", reasons["deep"])

    def test_workflow_args_match_runner(self):
        d = self.w.out("launch")
        for b in d["bins"]:
            a = b["workflow"]["args"]
            self.assertEqual(b["workflow"]["script"], "run_units.js")
            self.assertEqual(a["units"], b["units"])
            self.assertEqual(a["root"], str(self.w.root))
            self.assertEqual(a["name"], b["name"])

    def test_record_then_relaunch_skips_launched(self):
        first = self.w.out("launch", "--record", "--now", "2026-01-01T00:00:00Z")
        self.assertEqual(self.w.out("launch")["bins"], [])  # everything ready is already launched
        self.w.done("p1", "p2", "p3", "p4")
        self.assertEqual(self.w.out("launch")["bins"], [])  # w1 and w2 already run as waiters; deep waits for w1
        self.w.done("w1")
        second = self.w.out("launch")
        b = {u for bn in second["bins"] for u in bn["units"]}
        self.assertEqual(b, {"deep"})
        self.assertTrue(second["bins"][0]["name"].endswith("-%02d" % (len(first["bins"]) + 1)))
        again = self.w.out("launch", "--relaunch")
        self.assertIn("w2", {u for bn in again["bins"] for u in bn["units"]})

    def test_markers_unlock_dependents(self):
        self.w.done("p1", "p2", "p3", "p4")
        d = self.w.out("launch")
        flat = [u for b in d["bins"] for u in b["units"]]
        self.assertTrue({"w1", "w2"} <= set(flat))
        self.assertTrue(set(flat).isdisjoint({"p1", "p2", "p3", "p4"}))

    def test_max_workflows_defers_the_rest(self):
        d = self.w.out("launch", "--max-workflows", "1")
        self.assertEqual(len(d["bins"]), 1)
        self.assertTrue(any("capacity" in x["reason"] for x in d["deferred"]))

    def test_opus_units_listed(self):
        self.w.done("p1", "p2", "p3", "p4", "w1", "w2")
        d = self.w.out("launch")
        self.assertEqual(d["bins"][0]["opus"], ["deep"])

    def test_status_states_and_stuck(self):
        self.w.done("p1")
        st = {u["id"]: u["state"] for u in self.w.out("status", "--json")["units"]}
        self.assertEqual((st["p1"], st["p2"], st["w1"], st["deep"]), ("done", "ready", "ready", "blocked"))
        # a launched waiter whose producer was never launched is stuck
        (self.w.root / "status").mkdir(exist_ok=True)
        (self.w.root / "status" / "launched.json").write_text(json.dumps({"bins": 1, "units": {"w2": "2026-01-01T00:00:00Z"}}))
        r = self.w.run("status", "--json", "--now", "2026-01-01T00:30:00Z")
        d = json.loads(r.stdout.strip().splitlines()[-1])
        st = {u["id"]: u for u in d["units"]}
        self.assertEqual(st["w2"]["state"], "stuck")
        self.assertEqual(st["w2"]["age_min"], 30)
        self.assertEqual(r.returncode, 1)
        self.assertEqual(d["oldest_waiter_min"], 30)

    def test_status_reads_register_and_swarm_files(self):
        s = self.w.root / "status"
        s.mkdir(exist_ok=True)
        (s / "screenshots.jsonl").write_text('{"swarm":"x","state":"real"}\nnot json\n{"swarm":"x","state":"proposed"}\n')
        (s / "x.json").write_text(json.dumps({"swarm": "x", "state": "in_progress", "updated": "t"}))
        d = self.w.out("status", "--json")
        self.assertEqual(d["screenshots"], {"bad_lines": 1, "by_state": {"proposed": 1, "real": 1}, "by_swarm": {"x": 2}, "total": 2})
        self.assertEqual(d["swarms"][0]["state"], "in_progress")

    def test_pending_lists_in_topological_order(self):
        self.w.done("p1")
        r = self.w.run("pending", "--plain", check=0)
        lines = r.stdout.split()
        self.assertNotIn("p1", lines)
        self.assertLess(lines.index("w1"), lines.index("deep"))
        self.assertEqual(sorted(lines), ["deep", "p2", "p3", "p4", "w1", "w2"])


class NoticeInitTest(unittest.TestCase):
    def setUp(self):
        need_kit()
        self.w = Work(plan_units(("a", [], ["a.md"])))

    def tearDown(self):
        self.w.close()

    def test_init_creates_workspace_and_context(self):
        d = self.w.out("init")
        self.assertIn("CONTEXT.md", d["wrote"])
        for sub in ("status/done", "specs", "notes", "contracts", "screens/real"):
            self.assertTrue((self.w.root / sub).is_dir(), sub)
        ctx = (self.w.root / "CONTEXT.md").read_text()
        self.assertNotIn("{{", ctx)
        self.assertIn("acme_rent", ctx)
        self.assertEqual(self.w.out("init")["wrote"], [])  # idempotent

    def test_notice_prepends_newest_first_and_is_idempotent(self):
        self.w.out("init")
        self.w.out("notice", "First rule.", "--now", "2026-02-03T00:00:00Z")
        self.w.out("notice", "Second rule.", "--now", "2026-02-04T00:00:00Z")
        again = self.w.out("notice", "Second rule.", "--now", "2026-02-04T00:00:00Z")
        self.assertFalse(again["added"])
        text = (self.w.root / "CONTEXT.md").read_text()
        self.assertTrue(text.startswith(S.CONTEXT_BEGIN))
        self.assertLess(text.index("Second rule."), text.index("First rule."))
        self.assertLess(text.index("First rule."), text.index(S.CONTEXT_END))
        self.assertIn("NOTICE 2026-02-04:", text)


class PlanTest(unittest.TestCase):
    def setUp(self):
        need_kit()
        if not (TEMPLATES / "roles" / "journeys.md").is_file():
            raise unittest.SkipTest("role templates not built yet")
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "run"

    def tearDown(self):
        self.tmp.cleanup()

    def cfg(self, **kw):
        c = dict(ACME, root=str(self.root))
        c.update(kw)
        p = Path(self.tmp.name) / "fbux.json"
        p.write_text(json.dumps(c))
        return ["--config", str(p), "--cpus", "4", "--ram-gb", "16"]

    def test_default_plan_validates_and_renders_every_spec(self):
        f = self.cfg()
        r = run_py("swarmkit.py", "plan", *f, "--out", str(self.root / "units.json"))
        self.assertEqual(r.returncode, 0, r.stderr)
        r = run_py("swarmkit.py", "validate", *f)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        r = run_py("swarmkit.py", "gen", *f)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        plan = json.loads((self.root / "units.json").read_text())
        ids = [u["id"] for u in plan["units"]]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(len(list((self.root / "specs").glob("*.md"))), len(ids))
        by = {u["id"]: u for u in plan["units"]}
        self.assertNotIn("fnd-benchmark", by)  # reference_app is null
        self.assertEqual(by["fnd-synthesis"]["model"], "opus")
        self.assertEqual(by["replan"]["deps"], ["review-a11y", "review-frappe", "review-product"])
        self.assertEqual(by["depmap"]["deps"][-1], "onboarding-lead")
        self.assertIn("insight-lead", by["depmap"]["deps"])
        self.assertEqual(sorted(by["insight-journeys"]["deps"]), sorted(
            "%s-lead" % c for c in ("onboarding", "day-to-day", "cycle-close", "configuration", "admin-tools")))
        self.assertIn("cap-day-to-day-v15", by)

    def test_plan_is_byte_identical_and_refuses_overwrite(self):
        f = self.cfg()
        out = self.root / "units.json"
        run_py("swarmkit.py", "plan", *f, "--out", str(out))
        first = out.read_bytes()
        r = run_py("swarmkit.py", "plan", *f, "--out", str(out))
        self.assertEqual(r.returncode, 2)
        run_py("swarmkit.py", "plan", *f, "--out", str(out), "--force")
        self.assertEqual(first, out.read_bytes())

    def test_lanes_chain_per_bench_limit(self):
        f = self.cfg(capture={"max_lanes_per_bench": 2}, benches={"v16": ACME["benches"]["v16"]})
        out = self.root / "units.json"
        run_py("swarmkit.py", "plan", *f, "--out", str(out), "--lanes", "a,b,c,d,e")
        by = {u["id"]: u for u in json.loads(out.read_text())["units"]}
        self.assertEqual(by["cap-a"]["deps"], [])
        self.assertEqual(by["cap-c"]["deps"], ["cap-a"])
        self.assertEqual(by["cap-e"]["deps"], ["cap-c"])
        self.assertNotIn("cap-a-v15", by)  # no v15 bench configured

    def test_skip_capture_and_triage_and_reference_app(self):
        f = self.cfg(reference_app="/srv/ref", categories=["onboarding", "day_to_day"])
        out = self.root / "units.json"
        run_py("swarmkit.py", "plan", *f, "--out", str(out), "--skip", "capture,triage,reviews")
        by = {u["id"]: u for u in json.loads(out.read_text())["units"]}
        self.assertFalse([i for i in by if i.startswith(("cap-", "triage-", "review-"))])
        self.assertEqual(by["fnd-capabilities"]["deps"], [])
        self.assertIn("fnd-benchmark", by)
        self.assertEqual(by["replan"]["deps"], ["depmap"])
        self.assertNotIn("insight-lead", by)

    def test_map_csv_defines_lanes(self):
        f = self.cfg()
        out = self.root / "units.json"
        csv = Path(self.tmp.name) / "map.csv"
        csv.write_text("id,lane\n1,Masters\n2,masters\n3,Reports\n4,\n")
        run_py("swarmkit.py", "plan", *f, "--out", str(out), "--map", str(csv), "--skip", "reviews")
        ids = [u["id"] for u in json.loads(out.read_text())["units"]]
        self.assertIn("cap-masters", ids)
        self.assertIn("cap-reports", ids)
        self.assertNotIn("cap-onboarding", ids)


class WavesContractsTest(unittest.TestCase):
    def setUp(self):
        need_kit()
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "contracts").mkdir()
        (self.root / "plans").mkdir()

    def tearDown(self):
        self.tmp.cleanup()

    def contract(self, name, tasks):
        (self.root / "contracts" / name).write_text(json.dumps({"swarm": name[:-5], "build_tasks": tasks}))

    def test_waves_split_shared_files_and_order_by_dependency(self):
        self.contract("one.json", [
            {"id": "T1", "files": ["a.py"], "depends_on": [], "effort_days": 1},
            {"id": "T2", "files": ["a.py", "b.py"], "depends_on": [], "effort_days": 2},
            {"id": "T3", "files": ["c.py"], "depends_on": ["T1"], "effort_days": 1}])
        self.contract("two.json", [{"id": "U1", "files": ["d.py"], "depends_on": ["T2"], "effort_days": 5}])
        r = run_py("swarmkit.py", "waves", "--root", str(self.root))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        doc = json.loads((self.root / "plans" / "BUILD_WAVES.json").read_text())
        self.assertEqual([w["tasks"] for w in doc["waves"]], [["T1"], ["T2"], ["T3", "U1"]])
        self.assertEqual(doc["waves"][1]["files_owned_by_task"], {"T2": ["a.py", "b.py"]})
        self.assertEqual(doc["critical_path"], ["T2", "U1"])
        self.assertEqual([w["id"] for w in doc["waves"]], ["W01", "W02", "W03"])
        for w in doc["waves"]:  # no file owned twice in one wave
            files = [f for fs in w["files_owned_by_task"].values() for f in fs]
            self.assertEqual(len(files), len(set(files)))

    def test_waves_output_is_byte_identical(self):
        self.contract("one.json", [{"id": "T1", "files": ["a"], "depends_on": []}])
        run_py("swarmkit.py", "waves", "--root", str(self.root))
        a = (self.root / "plans" / "BUILD_WAVES.json").read_bytes()
        run_py("swarmkit.py", "waves", "--root", str(self.root))
        self.assertEqual(a, (self.root / "plans" / "BUILD_WAVES.json").read_bytes())

    def test_waves_errors_exit_1(self):
        self.contract("one.json", [{"id": "T1", "files": [], "depends_on": ["T9"]}])
        self.assertEqual(run_py("swarmkit.py", "waves", "--root", str(self.root)).returncode, 1)
        self.contract("one.json", [{"id": "T1", "files": [], "depends_on": ["T2"]}, {"id": "T2", "files": [], "depends_on": ["T1"]}])
        r = run_py("swarmkit.py", "waves", "--root", str(self.root))
        self.assertEqual(r.returncode, 1)
        self.assertIn("cycle", r.stdout)
        self.contract("one.json", [{"id": "T1", "files": []}])
        self.contract("two.json", [{"id": "T1", "files": []}])
        self.assertIn("duplicate task id", run_py("swarmkit.py", "waves", "--root", str(self.root)).stdout)

    def test_schema_subset(self):
        schema = {"type": "object", "required": ["a"], "additionalProperties": False,
                  "properties": {"a": {"type": "integer", "minimum": 1}, "b": {"enum": ["x", "y"]},
                                 "c": {"type": "array", "items": {"type": "string", "pattern": "^p"}, "minItems": 1}}}
        self.assertEqual(S.schema_errors({"a": 2, "b": "x", "c": ["p1"]}, schema), [])
        errs = S.schema_errors({"a": 0, "b": "z", "c": [], "d": 1}, schema)
        self.assertEqual(len(errs), 4, errs)
        self.assertTrue(S.schema_errors({"a": True}, schema))  # bool is not an integer
        self.assertTrue(S.schema_errors({}, schema))

    def test_shipped_examples_validate(self):
        ex = TEMPLATES / "contracts" / "examples"
        if not ex.is_dir():
            raise unittest.SkipTest("contract examples not built yet")
        names = {"build_waves.example.json": "build_waves.schema.json", "category.example.json": "category.schema.json",
                 "foundation.example.json": "foundation.schema.json",
                 "health_catalogue.example.json": "health_catalogue.schema.json",
                 "metrics_catalogue.example.json": "metrics_catalogue.schema.json",
                 "register_line.example.json": "register_line.schema.json"}
        for example, schema in names.items():
            with self.subTest(example):
                if not (ex / example).is_file():
                    continue
                r = run_py("swarmkit.py", "contracts", "--root", str(self.root), "--file", str(ex / example), "--schema", schema)
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_contracts_folder_and_register(self):
        if not (TEMPLATES / "contracts" / "category.schema.json").is_file():
            raise unittest.SkipTest("schemas not built yet")
        (self.root / "contracts" / "bad.json").write_text("{}")
        reg = self.root / "reg.jsonl"
        reg.write_text('{"path":"p.png","title":"t","state":"mock","version":"v16"}\n')
        r = run_py("swarmkit.py", "contracts", "--root", str(self.root), "--register", str(reg))
        self.assertEqual(r.returncode, 1)
        self.assertIn("screenshots.jsonl line 1", r.stdout)
        self.assertIn("bad.json", r.stdout)


class WaitForTest(unittest.TestCase):
    SH = SCRIPTS / "wait_for.sh"

    def setUp(self):
        if not self.SH.is_file():
            raise unittest.SkipTest("wait_for.sh not built yet")
        self.tmp = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.tmp.cleanup()

    def run_sh(self, *a):
        return subprocess.run(["bash", str(self.SH), *a], capture_output=True, text=True, timeout=30,
                              env=dict(os.environ, TMPDIR=self.tmp.name))

    def test_present_waiting_timeout_and_usage(self):
        f = Path(self.tmp.name) / "x.done"
        st = str(Path(self.tmp.name) / "state")
        r = self.run_sh("--interval", "0.1", "--chunk-sec", "1", "--total-sec", "100", "--state", st, str(f))
        self.assertEqual((r.returncode, r.stdout.startswith("WAITING:")), (10, True))
        f.write_text("ok\n")
        r = self.run_sh("--state", st, str(f))
        self.assertEqual((r.returncode, r.stdout.strip()), (0, "ALL_PRESENT"))
        self.assertFalse(Path(st).exists())
        f.unlink()
        r = self.run_sh("--interval", "0.1", "--chunk-sec", "1", "--total-sec", "0", "--state", st, str(f))
        self.assertEqual((r.returncode, r.stdout.startswith("TIMEOUT:")), (1, True))
        self.assertEqual(self.run_sh().returncode, 2)
        self.assertEqual(self.run_sh("--help").returncode, 0)


if __name__ == "__main__":
    unittest.main()


class AcmeExampleTest(unittest.TestCase):
    """examples/acme-rent must equal what tests/make_example.sh generates (files only)."""

    def test_example_is_current(self):
        import subprocess
        import tempfile

        ex = ROOT / "skills" / "frappe-better-ux" / "examples" / "acme-rent"
        self.assertTrue(ex.is_dir(), "examples/acme-rent is missing: run bash tests/make_example.sh")
        with tempfile.TemporaryDirectory() as d:
            r = subprocess.run(["bash", str(ROOT / "tests" / "make_example.sh"), d], capture_output=True, text=True, timeout=180)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            made = {p.relative_to(d).as_posix(): p.read_bytes() for p in Path(d).rglob("*") if p.is_file()}
            have = {p.relative_to(ex).as_posix(): p.read_bytes() for p in ex.rglob("*") if p.is_file()}
            self.assertEqual(sorted(made), sorted(have))
            for k in made:
                self.assertEqual(made[k], have[k], k)
