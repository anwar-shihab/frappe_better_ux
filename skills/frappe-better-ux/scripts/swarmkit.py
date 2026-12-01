#!/usr/bin/env python3
"""swarmkit.py - deterministic orchestration kit for marker-gated agent units.

Why: a workflow engine runs at most min(16, CPUs-2) agents at once and phases add barriers.
This kit instead writes ONE spec file per unit, each with a STEP 0 that waits for dependency
marker files and a FINISH that writes its own marker. Dependencies live in the file system,
not in the engine. Same plan in -> same bytes out (sorted, no timestamps in content files).

Commands (all print ONE JSON line on stdout; exit 0 ok, 1 gate failed, 2 usage/config error)
  init       create the run workspace (dirs, CONTEXT.md, fbux.resolved.json)
  plan       write a default units.yaml from the config (categories x roles DAG)
  validate   check the plan: ids, deps, cycles, outputs, lanes, placeholders, sizing hints
  gen        render specs/<id>.md for every unit (--pending: only units without a marker)
  launch     print the next bins of units to start as workflows (re-run after markers appear)
  pending    list units without a done marker (resume list)
  status     progress board from markers, status/*.json and status/screenshots.jsonl
  notice     prepend a dated NOTICE block to CONTEXT.md (the only broadcast channel)
  waves      merge build_tasks of all contracts into plans/BUILD_WAVES.json
  contracts  validate contracts/*.json (and the screenshot register) against JSON schemas

Run `swarmkit.py <command> --help` for flags. Python 3.10+, stdlib; PyYAML only for .yaml plans.
"""
import argparse
import datetime
import heapq
import json
import math
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)  # python3 -I does not add the script dir

import fbux_config  # noqa: E402

ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,63}$")
PLACEHOLDER_RE = re.compile(r"\{\{([A-Za-z_][A-Za-z0-9_]*)\}\}")
PLAN_KEYS = {"version", "name", "root", "wait_cap_min", "unit_minutes", "opus_effort", "concurrency", "vars", "units",
             "preamble", "models"}
UNIT_KEYS = {"id", "title", "kind", "role", "body", "vars", "deps", "outputs", "lane", "model"}
SUBDIRS = ["status/done", "specs", "notes", "contracts", "screens/real", "screens/proposed", "mocks", "plans",
           "inventory", "map", "docs", "reports"]
CONTEXT_BEGIN, CONTEXT_END = "<!-- fbux:notices:begin -->", "<!-- fbux:notices:end -->"


class Fail(Exception):
    """Usage/config problem: exit 2."""


# ----------------------------------------------------------------------------- small helpers
def dumps(obj):
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def emit(obj):
    print(dumps(obj))


def now_iso(override=None):
    if override:
        return override
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_iso(s):
    try:
        return datetime.datetime.strptime(s, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=datetime.timezone.utc)
    except (TypeError, ValueError):
        return None


def write_if_changed(path, text):
    """Write text (LF endings) only when different. Returns True when written."""
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    try:
        with open(path, encoding="utf-8", newline="") as fh:
            if fh.read() == text:
                return False
    except OSError:
        pass
    with open(path, "w", encoding="utf-8", newline="") as fh:
        fh.write(text)
    return True


def read_text(path):
    try:
        with open(path, encoding="utf-8") as fh:
            return fh.read()
    except OSError as exc:
        raise Fail("cannot read %s: %s" % (path, exc.strerror or exc)) from None


def slug(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def fill(text, variables):
    """Replace {{key}} per known key (no Jinja). Returns (text, sorted unresolved names)."""
    for key in sorted(variables, key=len, reverse=True):
        text = text.replace("{{%s}}" % key, str(variables[key]))
    return text, sorted(set(PLACEHOLDER_RE.findall(text)))


def stringify(v):
    if isinstance(v, list):
        return ", ".join(stringify(x) for x in v)
    if v is None:
        return "none"
    return str(v)


# ----------------------------------------------------------------------------- context
class Ctx:
    """Paths and variables shared by the commands."""

    def __init__(self, args):
        self.cfg = None
        cfg_path = getattr(args, "resolved", None) or getattr(args, "config", None)
        if not cfg_path and not getattr(args, "root", None) and not getattr(args, "units", None):
            # run from the project folder: pick up the files `fbux_config.py check --write` and the quick start create
            for name, attr in (("fbux.resolved.json", "resolved"), ("fbux.yaml", "config")):
                if os.path.isfile(name) and hasattr(args, attr):
                    setattr(args, attr, name)
                    cfg_path = name
                    break
        if cfg_path:
            try:
                if getattr(args, "resolved", None):
                    self.cfg = fbux_config.read_data(cfg_path)
                else:
                    self.cfg = fbux_config.load(cfg_path, getattr(args, "cpus", None), getattr(args, "ram_gb", None))
            except fbux_config.ConfigError as exc:
                raise Fail("config: " + "; ".join(exc.errors)) from None
        self.args = args
        root = getattr(args, "root", None) or (self.cfg or {}).get("root")
        self.units_path = getattr(args, "units", None)
        self.plan = None
        if self.units_path is None and root:
            for name in ("units.yaml", "units.yml", "units.json"):
                if os.path.exists(os.path.join(root, name)):
                    self.units_path = os.path.join(root, name)
                    break
        self.root_arg = root
        self.templates = getattr(args, "templates", None) or os.path.join(HERE, "..", "templates")
        self.templates = os.path.normpath(self.templates)

    # root is known after the plan was read (plan.root may supply it)
    @property
    def root(self):
        r = self.root_arg
        if not r and (self.plan or {}).get("root"):
            r = os.path.join(os.path.dirname(os.path.abspath(self.units_path)), self.plan["root"])
        if not r:
            raise Fail("no run root: pass --root DIR, --config/--resolved, or set root in the plan")
        return os.path.abspath(r)

    def marker(self, uid):
        return os.path.join(self.root, "status", "done", uid + ".done")

    def spec_path(self, uid):
        return os.path.join(self.root, "specs", uid + ".md")

    def load_plan(self):
        if not self.units_path:
            raise Fail("no plan found: pass --units FILE (create one with `swarmkit.py plan`)")
        self.plan, errs = load_plan(self.units_path)
        if errs:
            raise PlanErrors(errs)
        return self.plan

    def settings(self):
        """Concurrency numbers: CLI flags > plan > config > machine defaults."""
        conc = dict((self.cfg or {}).get("concurrency", {}))
        conc.update((self.plan or {}).get("concurrency", {}))
        machine = (self.cfg or {}).get("machine") or fbux_config.machine_info(
            getattr(self.args, "cpus", None), getattr(self.args, "ram_gb", None))
        per = conc.get("per_workflow", "auto")
        per = fbux_config.auto_per_workflow(machine["cpus"]) if per == "auto" else int(per)
        mx = conc.get("max_workflows", "auto")
        mx = fbux_config.auto_max_workflows(machine["ram_gb"], per) if mx == "auto" else int(mx)
        if getattr(self.args, "max_workflows", None):
            mx = self.args.max_workflows
        return {
            "machine": machine,
            "per_workflow": per,
            "max_workflows": mx,
            "max_waiters_ratio": float(conc.get("max_waiters_ratio", 0.33)),
            "wait_cap_min": int((self.plan or {}).get("wait_cap_min") or conc.get("wait_cap_min", 150)),
            "unit_minutes": int((self.plan or {}).get("unit_minutes", 20)),
            "opus_effort": (self.plan or {}).get("opus_effort") or ((self.plan or {}).get("models") or {}).get("opus_effort")
            or (self.cfg or {}).get("models", {}).get("opus_effort", "medium"),
        }

    def base_vars(self):
        v = {}
        cfg = self.cfg
        if cfg:
            v.update({
                "app": cfg["app"], "apps": cfg["apps"], "product": cfg["product"], "prefix": cfg["prefix"],
                "target": cfg["target"]["version"], "fallback": cfg["target"]["fallback"],
                "reference_app": cfg.get("reference_app"), "project_rules": cfg.get("project_rules") or "none",
                "modules": cfg.get("modules") or "all",
                "personas": ", ".join("%s (%s)" % (p["label"], p["id"]) for p in cfg["personas"]),
            })
        v.update((self.plan or {}).get("vars", {}))
        v["root"] = self.root
        return {k: stringify(x) for k, x in v.items()}


class PlanErrors(Exception):
    def __init__(self, errors):
        super().__init__("; ".join(errors))
        self.errors = errors


# ----------------------------------------------------------------------------- plan model
def normalize_unit(u, index):
    errs = []
    tag = "units[%d]" % index
    if not isinstance(u, dict):
        return None, ["%s: must be a mapping" % tag]
    uid = u.get("id")
    if isinstance(uid, str):
        tag = "unit %s" % uid
    for k in sorted(u):
        if k not in UNIT_KEYS:
            errs.append("%s: unknown key %r" % (tag, k))
    if not (isinstance(uid, str) and ID_RE.match(uid)):
        errs.append("%s: id must match %s" % (tag, ID_RE.pattern))
    out = {
        "id": uid, "title": u.get("title", ""), "kind": u.get("kind", ""), "role": u.get("role"),
        "body": u.get("body"), "vars": u.get("vars", {}), "deps": u.get("deps", []),
        "outputs": u.get("outputs", []), "lane": u.get("lane", []), "model": u.get("model", "default"),
    }
    for k in ("deps", "outputs", "lane"):
        if not (isinstance(out[k], list) and all(isinstance(x, str) and x for x in out[k])):
            errs.append("%s: %s must be a list of strings" % (tag, k))
            out[k] = []
    if not isinstance(out["vars"], dict):
        errs.append("%s: vars must be a mapping" % tag)
        out["vars"] = {}
    if out["role"] is not None and out["body"] is not None:
        errs.append("%s: give role (template path) or body (inline text), not both" % tag)
    if out["model"] not in ("default", "opus"):
        errs.append("%s: model must be default or opus" % tag)
    if len(set(out["deps"])) != len(out["deps"]):
        errs.append("%s: duplicate deps" % tag)
    return out, errs


def load_plan(path):
    """Read and normalise a plan. Returns (plan, errors)."""
    try:
        raw = fbux_config.read_data(path)
    except fbux_config.ConfigError as exc:
        return None, exc.errors
    errs = []
    if not isinstance(raw, dict):
        return None, ["plan: top level must be a mapping with a 'units' list"]
    for k in sorted(raw):
        if k not in PLAN_KEYS:
            errs.append("plan: unknown key %r" % k)
    if not isinstance(raw.get("units"), list) or not raw["units"]:
        errs.append("plan: 'units' must be a non-empty list")
        return None, errs
    units = []
    for i, u in enumerate(raw["units"]):
        nu, e = normalize_unit(u, i)
        errs += e
        if nu:
            units.append(nu)
    plan = dict(raw)
    plan["units"] = units
    plan.setdefault("vars", {})
    plan.setdefault("name", "fbux")
    return plan, errs


# ----------------------------------------------------------------------------- graph
def find_cycle(deps, nodes):
    """Return one cycle [a, b, ..., a] among nodes (dict id -> dep ids), or []."""
    state = {}
    stack = []

    def visit(n):
        state[n] = 1
        stack.append(n)
        for d in sorted(deps.get(n, [])):
            if d not in nodes:
                continue
            if state.get(d) == 1:
                return stack[stack.index(d):] + [d]
            if d not in state:
                found = visit(d)
                if found:
                    return found
        stack.pop()
        state[n] = 2
        return []

    for n in sorted(nodes):
        if n not in state:
            found = visit(n)
            if found:
                return found
    return []


def topo(deps):
    """Kahn with a sorted queue. Returns (order, levels, cycle). deps: id -> list of ids (all exist)."""
    indeg = {n: len([d for d in ds if d in deps]) for n, ds in deps.items()}
    users = {n: [] for n in deps}
    for n, ds in deps.items():
        for d in ds:
            if d in users:
                users[d].append(n)
    heap = [n for n in sorted(deps) if indeg[n] == 0]
    heapq.heapify(heap)
    order, level = [], {}
    while heap:
        n = heapq.heappop(heap)
        order.append(n)
        level[n] = 1 + max([level[d] for d in deps[n] if d in level], default=-1)
        for m in sorted(users[n]):
            indeg[m] -= 1
            if indeg[m] == 0:
                heapq.heappush(heap, m)
    cycle = []
    if len(order) != len(deps):
        rest = {n: deps[n] for n in deps if n not in level}
        cycle = find_cycle(rest, rest)
    return order, level, cycle


def critical_path(order, deps, weight=None):
    """Longest weighted chain (ties: smallest id). Returns (path, total)."""
    weight = weight or {}
    best, prev = {}, {}
    for n in order:
        cands = [d for d in deps[n] if d in best]
        p = min(cands, key=lambda d: (-best[d], d)) if cands else None
        best[n] = (best[p] if p else 0) + weight.get(n, 1)
        prev[n] = p
    if not best:
        return [], 0
    end = min(best, key=lambda n: (-best[n], n))
    total = best[end]
    path = []
    while end:
        path.append(end)
        end = prev[end]
    return path[::-1], total


# ----------------------------------------------------------------------------- spec rendering
def read_template(ctx, rel):
    """Find a template by path. A bare role name (`builder`) means roles/builder.md; a leading `templates/` is ignored."""
    names = [rel]
    if rel.startswith("templates/"):
        names.append(rel[len("templates/"):])
    if "/" not in rel and not rel.endswith(".md"):
        names.append("roles/%s.md" % rel)
    for base in (os.path.dirname(os.path.abspath(ctx.units_path)) if ctx.units_path else None, ctx.templates):
        for name in names:
            if base and os.path.isfile(os.path.join(base, name)):
                return read_text(os.path.join(base, name)).strip("\n")
    if os.path.isfile(rel):
        return read_text(rel).strip("\n")
    raise Fail("template not found: %s (looked in the plan folder and %s)" % (rel, ctx.templates))


def unit_vars(ctx, unit, settings):
    v = ctx.base_vars()
    uv = {k: stringify(x) for k, x in unit["vars"].items()}
    v.update(uv)
    cfg = ctx.cfg or {}
    cap = cfg.get("capture", {})
    v.setdefault("skill_dir", os.path.normpath(os.path.join(HERE, "..")))
    v.setdefault("version", "v%s" % cfg.get("target", {}).get("version", 16))
    v.setdefault("rtl_language", cap.get("rtl_lang") or "none")
    v.setdefault("max_lanes_per_bench", cap.get("max_lanes_per_bench", 3))
    cat = unit["vars"].get("category")
    if cat and "category_label" not in uv:
        labels = cfg.get("category_labels", {})
        v["category_label"] = labels.get(cat, str(cat).replace("_", " ").capitalize())
    if cat and "category_question" not in uv:
        v["category_question"] = category_question(ctx, cat)
    swarm = unit["vars"].get("swarm") or (slug(str(cat)) if cat else unit["id"])
    v.update({
        "id": unit["id"], "title": unit["title"] or unit["id"], "swarm": swarm,
        "marker": ctx.marker(unit["id"]),
        "status_file": os.path.join(ctx.root, "status", "%s.json" % swarm),
        "outputs": ", ".join(os.path.join(ctx.root, o) for o in unit["outputs"]) or "the files named in your task",
        "wait_cap_min": settings["wait_cap_min"],
        "files": " ".join(ctx.marker(d) for d in sorted(unit["deps"])),
    })
    return v


def category_question(ctx, cat):
    """The rubric question of a category: custom entry in the config, else templates/config/categories.yaml."""
    for c in (ctx.cfg or {}).get("custom_categories", []):
        if c["id"] == cat:
            return c["question"]
    try:
        data = fbux_config.read_data(os.path.join(ctx.templates, "config", "categories.yaml"))
        for c in data.get("categories", []):
            if c.get("id") == cat:
                return str(c.get("question", ""))
    except (fbux_config.ConfigError, AttributeError):
        pass
    return "(no question defined for category %s)" % cat


def render_spec(ctx, unit, settings):
    """Return (text, unresolved placeholder names). Layout: STEP 0 (if deps) + preamble + role + FINISH."""
    v = unit_vars(ctx, unit, settings)
    parts = []
    if unit["deps"]:
        parts.append(read_template(ctx, "orchestration/step0.md"))
    parts.append(read_template(ctx, ctx.plan.get("preamble") or "orchestration/preamble.md"))
    parts.append(unit["body"].strip("\n") if unit["body"] is not None else read_template(ctx, unit["role"]))
    parts.append(read_template(ctx, "orchestration/finish.md"))
    text, unresolved = fill("\n\n".join(parts), v)
    return text + "\n", unresolved


# ----------------------------------------------------------------------------- validate
def paths_conflict(a, b):
    a, b = a.rstrip("/") + ("/" if a.endswith("/") else ""), b.rstrip("/") + ("/" if b.endswith("/") else "")
    if a == b:
        return True
    return (a.endswith("/") and b.startswith(a)) or (b.endswith("/") and a.startswith(b))


def check_plan(ctx, plan, settings, render=True):
    """Return (errors, warnings, info). Pure except template reads."""
    errs, warns = [], []
    units = plan["units"]
    ids = [u["id"] for u in units]
    dup = sorted({i for i in ids if ids.count(i) > 1})
    for d in dup:
        errs.append("duplicate unit id %r" % d)
    byid = {u["id"]: u for u in units}
    deps = {}
    for u in units:
        for d in u["deps"]:
            if d == u["id"]:
                errs.append("unit %s: depends on itself" % u["id"])
            elif d not in byid:
                errs.append("unit %s: dependency %r is not a unit (typo, or its marker would never appear)" % (u["id"], d))
        deps[u["id"]] = [d for d in u["deps"] if d in byid and d != u["id"]]
        if len(u["deps"]) > 12:
            warns.append("unit %s waits on %d dependencies (more than 12): consider an intermediate unit" % (u["id"], len(u["deps"])))
    order, level, cycle = topo(deps)
    if cycle:
        errs.append("dependency cycle: " + " -> ".join(cycle))
    seen = []
    for u in units:
        for o in u["outputs"]:
            if o.startswith("/") or ".." in o.split("/") or "\\" in o:
                errs.append("unit %s: output %r must be a relative path under the run root without .." % (u["id"], o))
            for (other, oo) in seen:
                if other != u["id"] and paths_conflict(o, oo):
                    errs.append("outputs overlap: %s (%s) and %s (%s)" % (u["id"], o, other, oo))
        for o in u["outputs"]:
            if u["lane"] and not any(o.startswith(p) for p in u["lane"]):
                errs.append("unit %s: output %r is outside its lane %s" % (u["id"], o, u["lane"]))
        seen += [(u["id"], o) for o in u["outputs"]]
    if render and not dup:
        for u in units:
            if u["role"] is None and u["body"] is None:
                warns.append("unit %s has no role or body: `gen` cannot write its spec" % u["id"])
                continue
            try:
                text, unresolved = render_spec(ctx, u, settings)
            except Fail as exc:
                errs.append("unit %s: %s" % (u["id"], exc))
                continue
            if unresolved:
                errs.append("unit %s: unresolved placeholders %s" % (u["id"], ", ".join("{{%s}}" % x for x in unresolved)))
            last = text.rstrip().splitlines()[-1]
            if not (last.startswith("FINISH:") and ctx.marker(u["id"]) in last):
                errs.append("unit %s: spec must end with a FINISH line naming %s" % (u["id"], ctx.marker(u["id"])))
    path, total = ([], 0)
    if not cycle:
        path, total = critical_path(order, deps)
    minutes = total * settings["unit_minutes"]
    if minutes > settings["wait_cap_min"]:
        warns.append("critical path %d units x %d min = %d min exceeds the wait cap %d min: launch deep units late "
                     "(`launch` does this) instead of all at once" % (total, settings["unit_minutes"], minutes, settings["wait_cap_min"]))
    waiters = len([u for u in units if u["deps"]])
    slots = settings["per_workflow"] * settings["max_workflows"]
    info = {
        "units": len(units), "levels": (max(level.values()) + 1) if level else 0,
        "critical_path": path, "critical_minutes": minutes,
        "sizing": {
            "cpus": settings["machine"]["cpus"], "ram_gb": settings["machine"]["ram_gb"],
            "per_workflow": settings["per_workflow"], "max_workflows": settings["max_workflows"],
            "agents_at_once": slots, "waiter_slots": int(math.floor(slots * settings["max_waiters_ratio"])),
            "units_with_deps": waiters,
        },
    }
    if settings["per_workflow"] == 1:
        warns.append("per_workflow is 1 (fewer than 3 CPUs): no workflow can pair a waiting unit with a ready one")
    return errs, warns, info


# ----------------------------------------------------------------------------- state from markers
def done_set(ctx):
    d = os.path.join(ctx.root, "status", "done")
    try:
        return {f[:-5] for f in os.listdir(d) if f.endswith(".done")}
    except OSError:
        return set()


def load_launched(ctx):
    p = os.path.join(ctx.root, "status", "launched.json")
    try:
        with open(p, encoding="utf-8") as fh:
            data = json.load(fh)
        return data if isinstance(data, dict) else {"units": {}, "bins": 0}
    except (OSError, ValueError):
        return {"units": {}, "bins": 0}


def effective_levels(deps, done):
    """Level counted over pending units only: 0 = all deps done, 1 = all deps done or level 0, ..."""
    lvl = {}
    pending = [n for n in deps if n not in done]
    changed = True
    while changed:
        changed = False
        for n in sorted(pending):
            if n in lvl:
                continue
            ds = [d for d in deps[n] if d not in done]
            if all(d in lvl for d in ds):
                lvl[n] = 1 + max([lvl[d] for d in ds], default=-1)
                changed = True
    return lvl


# ----------------------------------------------------------------------------- commands
def prep(args, need_plan=True):
    ctx = Ctx(args)
    if need_plan:
        ctx.load_plan()
    elif ctx.units_path:
        ctx.plan, _ = load_plan(ctx.units_path)
    return ctx


def cmd_init(args):
    ctx = Ctx(args)
    root = ctx.root
    for d in SUBDIRS:
        os.makedirs(os.path.join(root, d), exist_ok=True)
    wrote = []
    if ctx.cfg and not getattr(args, "resolved", None):
        res = os.path.join(root, "fbux.resolved.json")
        if write_if_changed(res, fbux_config.dumps(ctx.cfg, pretty=True) + "\n"):
            wrote.append("fbux.resolved.json")
    reg = os.path.join(root, "status", "screenshots.jsonl")
    if not os.path.exists(reg):
        open(reg, "w").close()
        wrote.append("status/screenshots.jsonl")
    ctxfile = os.path.join(root, "CONTEXT.md")
    if not os.path.exists(ctxfile) or args.force:
        v = ctx.base_vars()
        benches = (ctx.cfg or {}).get("benches", {})
        v["bench_table"] = "\n".join(
            "| %s | %s | %s | <%s> | %s | %s |" % (k, b["path"], b["site"], b["url"], b.get("user", "frappe"), b.get("node", "node"))
            for k, b in sorted(benches.items())) or "| (none configured) | | | | | |"
        for k in ("app", "product", "prefix", "target", "fallback", "reference_app", "project_rules", "personas"):
            v.setdefault(k, "(set in fbux.yaml)")
        text, unresolved = None, True
        tpl = os.path.join(ctx.templates, "docs", "context.md")
        if os.path.isfile(tpl):
            text, unresolved = fill(read_text(tpl), v)
        if unresolved:
            text, _ = fill(CONTEXT_TEMPLATE, v)
        write_if_changed(ctxfile, text)
        wrote.append("CONTEXT.md")
    emit({"ok": True, "command": "init", "root": root, "wrote": sorted(wrote)})
    return 0


CONTEXT_TEMPLATE = """# CONTEXT: {{product}}

<!-- fbux:notices:begin -->
<!-- fbux:notices:end -->

Shared index. Every unit reads this file first. A NOTICE above overrides older instructions.

## Product
- Frappe app `{{app}}`, CSS/JS prefix `{{prefix}}`, target Frappe v{{target}}, fallback {{fallback}}.
- Personas: {{personas}}. Reference app: {{reference_app}}. Project rules (they win): {{project_rules}}.

## Paths (all under `{{root}}`)
| Path | Holds |
|---|---|
| `fbux.resolved.json` | the resolved config |
| `units.yaml`, `specs/<id>.md` | the plan and one spec per unit |
| `status/done/<id>.done` | marker per finished unit (one line: ISO time + ok) |
| `status/<swarm>.json`, `status/screenshots.jsonl` | per swarm state, screenshot register |
| `inventory/`, `map/`, `screens/real/`, `screens/proposed/` | captured facts, screen map, real and proposed shots |
| `notes/<swarm>/`, `mocks/`, `plans/`, `contracts/`, `docs/`, `reports/` | unit notes, mock-ups, plans, contracts, documents, reports |

## Conventions
- Write only your own outputs. Never commit. Fictional data only.
- Marker file last. Re-running a unit reuses existing outputs and fills gaps only.
"""


CAP_FIX_BODY = """# Role: Capture fixer

Close every finding of `{{root}}/notes/capture/review.md`.

## Do

1. For each finding, fix the cause (re-run `node {{skill_dir}}/scripts/capture.js --resolved {{root}}/fbux.resolved.json --plan {{root}}/inventory/plan.json --version <ver> --lane <lane> --only <n>`) or reject it with a reason.
2. Re-run `node {{skill_dir}}/scripts/verify_pages.js --resolved {{root}}/fbux.resolved.json --plan {{root}}/inventory/plan.json` until it exits 0 or the remaining errors are explained.
3. Fix register lines in `{{root}}/status/screenshots.jsonl` by appending corrected lines; never delete lines.

## Output

- `{{root}}/notes/capture/fix.md` with one table: finding, action (fixed, rejected, deferred), reason, files touched.
- Word cap: 600 words plus the table. Be concrete: name every screen and state."""


def cmd_plan(args):
    ctx = Ctx(args)
    cfg = ctx.cfg
    if not cfg:
        raise Fail("plan needs --config fbux.yaml (or --resolved)")
    skip = {s for s in (args.skip or "").split(",") if s}
    bad = skip - {"capture", "triage", "reviews", "benchmark"}
    if bad:
        raise Fail("--skip accepts capture, triage, reviews, benchmark (got %s)" % ", ".join(sorted(bad)))
    cats = cfg["categories"]
    opus_kinds = set(cfg["models"]["opus_units"])

    def model(kind):
        return "opus" if kind in opus_kinds else "default"

    units = []

    def add(uid, role, kind, deps, outputs, lane=None, vars_=None, title=""):
        units.append({"id": uid, "title": title, "kind": kind, "role": role, "vars": vars_ or {},
                      "deps": sorted(deps), "outputs": outputs, "lane": lane or [], "model": model(kind)})

    # lanes: from the screen map, --lanes, or one per category
    lanes = []
    if args.map:
        import csv
        with open(args.map, encoding="utf-8", newline="") as fh:
            rd = csv.DictReader(fh)
            if "lane" not in (rd.fieldnames or []):
                raise Fail("%s has no 'lane' column" % args.map)
            lanes = sorted({slug(r["lane"]) for r in rd if r.get("lane", "").strip()})
    elif args.lanes:
        lanes = sorted({slug(x) for x in args.lanes.split(",") if x.strip()})
    else:
        lanes = sorted({slug(c) for c in cats})
    if not lanes:
        raise Fail("no capture lanes found")

    gate = []  # what foundation waits for
    if "capture" not in skip:
        per_bench = cfg["capture"]["max_lanes_per_bench"]
        versions = ["v%d" % cfg["target"]["version"]]
        if cfg["target"]["fallback"] and ("v%d" % cfg["target"]["fallback"]) in cfg["benches"]:
            versions.append("v%d" % cfg["target"]["fallback"])
        cap_ids = []
        for ver in versions:
            suffix = "" if ver == versions[0] else "-" + ver
            for i, lane in enumerate(lanes):
                # lanes beyond max_lanes_per_bench wait for an earlier lane on the same bench (chaining)
                chain = ["cap-%s%s" % (lanes[i - per_bench], suffix)] if i >= per_bench else []
                uid = "cap-%s%s" % (lane, suffix)
                add(uid, "roles/capture_lane.md", "capture", chain,
                    ["notes/capture/%s.%s.md" % (lane, ver), "screens/real/%s/%s/" % (lane, ver)],
                    ["notes/capture/%s." % lane, "screens/real/%s/" % lane, "inventory/"],
                    {"lane": lane, "version": ver, "swarm": "capture"}, "Capture lane %s on %s" % (lane, ver))
                cap_ids.append(uid)
        add("cap-review", "roles/capture_review.md", "review", cap_ids,
            ["notes/capture/review.md"], ["notes/capture/"], {"swarm": "capture"}, "Review the captured screens")
        units.append({"id": "cap-fix", "title": "Fix capture gaps", "kind": "capture", "role": None, "body": CAP_FIX_BODY,
                      "vars": {"swarm": "capture"}, "deps": ["cap-review"], "outputs": ["notes/capture/fix.md"],
                      "lane": ["notes/capture/"], "model": "default"})
        gate = ["cap-fix"]
    if "triage" not in skip:
        add("triage-refine", "roles/triage_refine.md", "triage", gate, ["map/screen_map.csv"], ["map/", "notes/triage/"],
            {"swarm": "triage"}, "Refine the screen map rows")
        add("triage-review", "roles/triage_review.md", "review", ["triage-refine"], ["notes/triage/review.md"],
            ["notes/triage/"], {"swarm": "triage"}, "Review the screen map")
        add("triage-fix", "roles/triage_fix.md", "triage", ["triage-review"],
            ["map/SCREEN_MAP.md", "map/GAPS.md", "notes/triage/fix.md"], ["map/", "notes/triage/"],
            {"swarm": "triage"}, "Apply review fixes to the map")
        gate = ["triage-fix"]

    fnd = [("capabilities", "fnd_capabilities"), ("benchmark", "fnd_benchmark"), ("navigation", "fnd_navigation"),
           ("design-system", "fnd_design_system"), ("health", "fnd_health"), ("metrics", "fnd_metrics")]
    if not cfg.get("reference_app") or "benchmark" in skip:
        fnd = [f for f in fnd if f[0] != "benchmark"]
    for name, role in fnd:
        add("fnd-" + name, "roles/%s.md" % role, "foundation", gate, ["notes/foundation/%s.md" % name.replace("-", "_")],
            ["notes/foundation/"], {"swarm": "foundation"}, "Foundation: " + name)
    add("fnd-synthesis", "roles/fnd_synthesis.md", "synthesis", ["fnd-" + n for n, _ in fnd],
        ["docs/00_FOUNDATION.md", "contracts/foundation.json"], ["docs/", "contracts/"], {"swarm": "foundation"},
        "Foundation synthesis")

    leads = []

    def category_chain(cid, extra_first):
        s = slug(cid)
        cv = {"category": cid, "swarm": s}
        for c in cfg["custom_categories"]:
            if c["id"] == cid:
                cv.update({"category_question": c["question"], "category_frequency": c["frequency"]})
        first_deps = ["fnd-synthesis"]
        add(s + "-journeys", "roles/journeys.md", "journeys", first_deps, ["notes/%s/journeys.md" % s],
            ["notes/%s/" % s], cv, "%s: journeys" % cid)
        for name, role in extra_first:
            add("%s-%s" % (s, name), "roles/%s.md" % role, name, first_deps, ["notes/%s/%s.md" % (s, name)],
                ["notes/%s/" % s], cv, "%s: %s" % (cid, name))
        add(s + "-layout", "roles/layout.md", "layout", first_deps, ["notes/%s/layout.md" % s],
            ["notes/%s/" % s], cv, "%s: layout" % cid)
        firsts = [s + "-journeys", s + "-layout"] + ["%s-%s" % (s, n) for n, _ in extra_first]
        add(s + "-interaction", "roles/interaction.md", "interaction", firsts, ["notes/%s/interaction.md" % s],
            ["notes/%s/" % s], cv, "%s: interaction" % cid)
        add(s + "-feasibility", "roles/feasibility.md", "feasibility", firsts, ["notes/%s/feasibility.md" % s],
            ["notes/%s/" % s], cv, "%s: feasibility" % cid)
        add(s + "-mockups", "roles/mockups.md", "mockups", [s + "-interaction", s + "-feasibility"],
            ["mocks/%s/" % s, "screens/proposed/%s/" % s], ["mocks/%s/" % s, "screens/proposed/%s/" % s], cv,
            "%s: mock-ups" % cid)
        add(s + "-lead", "roles/lead.md", "lead", [s + "-mockups"],
            ["plans/%s/PLAN.md" % s, "contracts/%s.json" % s], ["plans/%s/" % s, "contracts/"], cv, "%s: lead" % cid)
        return s + "-lead"

    for cid in cats:
        if cid != "insight":
            leads.append(category_chain(cid, []))
    if "insight" in cats:
        s = "insight"
        cv = {"category": "insight", "swarm": s}
        gates = leads or ["fnd-synthesis"]
        for name, role in (("journeys", "journeys"), ("layout", "layout"), ("analytics", "insight_analytics")):
            add("%s-%s" % (s, name), "roles/%s.md" % role, name, gates, ["notes/insight/%s.md" % name],
                ["notes/insight/"], cv, "insight: " + name)
        firsts = ["insight-journeys", "insight-layout", "insight-analytics"]
        add("insight-interaction", "roles/interaction.md", "interaction", firsts, ["notes/insight/interaction.md"],
            ["notes/insight/"], cv, "insight: interaction")
        add("insight-feasibility", "roles/feasibility.md", "feasibility", firsts, ["notes/insight/feasibility.md"],
            ["notes/insight/"], cv, "insight: feasibility")
        add("insight-mockups", "roles/mockups.md", "mockups", ["insight-interaction", "insight-feasibility"],
            ["mocks/insight/", "screens/proposed/insight/"], ["mocks/insight/", "screens/proposed/insight/"], cv,
            "insight: mock-ups")
        add("insight-lead", "roles/lead.md", "lead", ["insight-mockups"],
            ["plans/insight/PLAN.md", "contracts/insight.json"], ["plans/insight/", "contracts/"], cv, "insight: lead")
        leads.append("insight-lead")
    add("depmap", "roles/depmap.md", "depmap", leads or ["fnd-synthesis"],
        ["plans/BUILD_WAVES.json", "plans/MASTER_PLAN.md"], ["plans/"], {"swarm": "plans"}, "Dependency map and build waves")
    tail = ["depmap"]
    if "reviews" not in skip:
        revs = []
        for name in ("product", "frappe", "a11y"):
            add("review-" + name, "roles/review_%s.md" % name, "review", ["depmap"],
                ["notes/review_%s.md" % name], ["notes/"], {"swarm": "review"}, "Review lens: " + name)
            revs.append("review-" + name)
        tail = revs
    add("replan", "roles/replan.md", "replan", tail, ["plans/FIRST_RELEASE_SLICE.md"], ["plans/"],
        {"swarm": "plans"}, "Re-plan the first release slice")

    plan = {"version": 1, "name": args.name or slug(cfg["app"]), "wait_cap_min": cfg["concurrency"]["wait_cap_min"],
            "unit_minutes": 20, "units": units}
    out = args.out or os.path.join(cfg["root"], "units.yaml")
    if os.path.exists(out) and not args.force:
        raise Fail("%s exists; pass --force to overwrite (it may hold your edits)" % out)
    if args.dry_run:
        emit({"ok": True, "command": "plan", "dry_run": True, "units": len(units), "out": out})
        return 0
    if out.endswith(".json"):
        text = json.dumps(plan, indent=2, sort_keys=False) + "\n"
    else:
        try:
            import yaml
        except ImportError:
            raise Fail("PyYAML missing: pass --out units.json or pip install pyyaml") from None
        text = ("# Generated by swarmkit.py plan. Edit freely, then run: swarmkit.py validate\n"
                + yaml.safe_dump(plan, sort_keys=False, width=110, allow_unicode=True))
    write_if_changed(out, text)
    emit({"ok": True, "command": "plan", "units": len(units), "out": out, "lanes": lanes})
    return 0


def cmd_validate(args):
    ctx = Ctx(args)
    try:
        ctx.load_plan()
    except PlanErrors as exc:
        emit({"ok": False, "command": "validate", "errors": sorted(exc.errors), "warnings": []})
        return 1
    settings = ctx.settings()
    has_root = bool(ctx.root_arg or ctx.plan.get("root"))
    errs, warns, info = check_plan(ctx, ctx.plan, settings, render=has_root)
    if not has_root:
        warns.append("no run root (--root, --config or root in the plan): specs were not rendered or checked")
    ok = not errs and not (args.strict and warns)
    emit({"ok": ok, "command": "validate", "errors": errs, "warnings": warns, **info})
    for e in errs:
        print("error: " + e, file=sys.stderr)
    for w in warns:
        print("warning: " + w, file=sys.stderr)
    return 0 if ok else 1


def cmd_gen(args):
    ctx = prep(args)
    settings = ctx.settings()
    errs, warns, _ = check_plan(ctx, ctx.plan, settings)
    errs += ["unit %s: has no role or body" % u["id"] for u in ctx.plan["units"] if u["role"] is None and u["body"] is None]
    if errs:
        emit({"ok": False, "command": "gen", "errors": errs})
        for e in errs:
            print("error: " + e, file=sys.stderr)
        return 1
    only = set(args.only.split(",")) if args.only else None
    done = done_set(ctx) if args.pending else set()
    written, unchanged, skipped = [], [], []
    for u in ctx.plan["units"]:
        if only is not None and u["id"] not in only:
            continue
        if u["id"] in done:
            skipped.append(u["id"])
            continue
        text, _ = render_spec(ctx, u, settings)
        if args.dry_run:
            written.append(u["id"])
        elif write_if_changed(ctx.spec_path(u["id"]), text):
            written.append(u["id"])
        else:
            unchanged.append(u["id"])
    emit({"ok": True, "command": "gen", "dry_run": bool(args.dry_run), "written": sorted(written),
          "unchanged": sorted(unchanged), "skipped_done": sorted(skipped), "specs_dir": os.path.join(ctx.root, "specs")})
    return 0


def cmd_pending(args):
    ctx = prep(args)
    done = done_set(ctx)
    deps = {u["id"]: [d for d in u["deps"] if d in {x["id"] for x in ctx.plan["units"]}] for u in ctx.plan["units"]}
    order, _, cycle = topo(deps)
    order = order if not cycle else [u["id"] for u in ctx.plan["units"]]
    pend = [i for i in order if i not in done]
    if args.plain:
        print("\n".join(pend))
    else:
        emit({"ok": True, "command": "pending", "pending": pend, "done": sorted(i for i in order if i in done)})
    return 0


def cmd_launch(args):
    ctx = prep(args)
    settings = ctx.settings()
    errs, _, _ = check_plan(ctx, ctx.plan, settings, render=False)
    if errs:
        emit({"ok": False, "command": "launch", "errors": errs})
        return 1
    units = {u["id"]: u for u in ctx.plan["units"]}
    deps = {i: u["deps"] for i, u in units.items()}
    done = done_set(ctx)
    launched = load_launched(ctx)
    already = set(launched["units"]) if not args.relaunch else set()
    eff = effective_levels(deps, done)
    ready = sorted(i for i in eff if eff[i] == 0 and i not in already)
    near = sorted(i for i in eff if eff[i] == 1 and i not in already)
    per, mx = settings["per_workflow"], settings["max_workflows"]
    # Waiters hold a slot while they poll. Cap them at max_waiters_ratio of all slots (counting the
    # ones launched earlier that still wait), but allow one per workflow so a waiter can be paired.
    w_per_bin = 0 if per < 2 else min(per - 1, max(1, int(math.floor(per * settings["max_waiters_ratio"]))))
    budget_total = 0 if per < 2 else max(1, int(math.floor(per * mx * settings["max_waiters_ratio"])))
    still_waiting = len([i for i in launched.get("units", {}) if i in units and i not in done
                         and any(d not in done for d in deps[i])])
    budget = max(0, budget_total - still_waiting)
    bins, deferred = [], []
    r_i = w_i = 0
    index0 = launched.get("bins", 0)
    while len(bins) < mx and r_i < len(ready):
        take_w = min(w_per_bin, budget, len(near) - w_i)
        take_r = min(per - take_w, len(ready) - r_i)
        members = ready[r_i:r_i + take_r] + near[w_i:w_i + take_w]
        r_i += take_r
        w_i += take_w
        budget -= take_w
        name = "%s-%02d" % (ctx.plan["name"], index0 + len(bins) + 1)
        opus = sorted(m for m in members if units[m]["model"] == "opus")
        bins.append({"name": name, "units": members, "opus": opus, "ready": members[:take_r], "waiting": members[take_r:],
                     "workflow": {"script": "run_units.js", "args": {
                         "name": name, "units": members, "opus": opus, "root": ctx.root,
                         "effort": settings["opus_effort"], "per_workflow": per}}})
    for i in ready[r_i:]:
        deferred.append({"id": i, "reason": "capacity: max_workflows %d reached; re-run launch when a workflow ends" % mx})
    for i in near[w_i:]:
        deferred.append({"id": i, "reason": "waiter limit: at most %d waiting unit(s) in total (%.0f%% of slots)"
                                 % (budget_total, settings["max_waiters_ratio"] * 100)})
    for i in sorted(i for i in eff if eff[i] >= 2 and i not in already):
        deferred.append({"id": i, "reason": "not yet within one level of ready"})
    if args.record and bins:
        stamp = now_iso(args.now)
        for b in bins:
            for m in b["units"]:
                launched["units"][m] = stamp
        launched["bins"] = index0 + len(bins)
        write_if_changed(os.path.join(ctx.root, "status", "launched.json"), json.dumps(launched, sort_keys=True, indent=1) + "\n")
    emit({"ok": True, "command": "launch", "bins": bins, "deferred": deferred, "per_workflow": per,
          "max_workflows": mx, "waiters_per_workflow": w_per_bin, "waiter_budget": budget_total, "recorded": bool(args.record and bins),
          "remaining": len([i for i in units if i not in done])})
    return 0


def cmd_status(args):
    ctx = prep(args, need_plan=False)
    done = done_set(ctx)
    launched = load_launched(ctx)
    lu = launched.get("units", {})
    now = parse_iso(now_iso(args.now))
    rows, counts = [], {}
    plan_ids = set()
    if ctx.plan:
        units = ctx.plan["units"]
        plan_ids = {u["id"] for u in units}
        deps = {u["id"]: u["deps"] for u in units}
        for u in units:
            i = u["id"]
            missing = sorted(d for d in u["deps"] if d not in done)
            if i in done:
                st = "done"
            elif not missing:
                st = "running" if i in lu else "ready"
            elif i in lu:
                st = "waiting"
                for d in missing:
                    producer_missing = d not in deps or (d not in lu and not [x for x in deps[d] if x not in done])
                    if lu and producer_missing:
                        st = "stuck"
            else:
                st = "blocked"
            age = None
            if st in ("running", "waiting", "stuck") and parse_iso(lu.get(i)):
                age = int((now - parse_iso(lu[i])).total_seconds() // 60)
            rows.append({"id": i, "state": st, "blocked_by": missing if st != "done" else [], "age_min": age,
                         "model": u["model"]})
            counts[st] = counts.get(st, 0) + 1
    unknown = sorted(d for d in done if plan_ids and d not in plan_ids)
    swarms = []
    sd = os.path.join(ctx.root, "status")
    for f in sorted(os.listdir(sd)) if os.path.isdir(sd) else []:
        if f.endswith(".json") and f != "launched.json":
            try:
                with open(os.path.join(sd, f), encoding="utf-8") as fh:
                    d = json.load(fh)
                swarms.append({"swarm": d.get("swarm", f[:-5]), "state": d.get("state", "?"), "updated": d.get("updated", "")})
            except (OSError, ValueError):
                swarms.append({"swarm": f[:-5], "state": "unreadable", "updated": ""})
    shots = {"total": 0, "bad_lines": 0, "by_swarm": {}, "by_state": {}}
    reg = os.path.join(sd, "screenshots.jsonl")
    if os.path.exists(reg):
        with open(reg, encoding="utf-8") as fh:
            for line in fh:
                if not line.strip():
                    continue
                try:
                    d = json.loads(line)
                except ValueError:
                    shots["bad_lines"] += 1
                    continue
                shots["total"] += 1
                for key, src in (("by_swarm", d.get("swarm", "?")), ("by_state", d.get("state", "?"))):
                    shots[key][src] = shots[key].get(src, 0) + 1
    oldest = max([r["age_min"] for r in rows if r["state"] in ("waiting", "stuck") and r["age_min"] is not None], default=None)
    result = {"ok": True, "command": "status", "counts": counts, "done_markers": len(done), "units": rows,
              "unknown_markers": unknown, "swarms": swarms, "screenshots": shots, "oldest_waiter_min": oldest}
    if args.json or not rows:
        emit(result)
    else:
        w = max(len(r["id"]) for r in rows)
        print("%-*s  %-8s  %s" % (w, "UNIT", "STATE", "WAITING FOR"))
        for r in rows:
            print("%-*s  %-8s  %s" % (w, r["id"], r["state"], " ".join(r["blocked_by"])))
        print("\n" + dumps({k: result[k] for k in ("counts", "screenshots", "oldest_waiter_min", "unknown_markers")}))
    return 1 if counts.get("stuck") else 0


def cmd_notice(args):
    ctx = prep(args, need_plan=False)
    path = args.context or os.path.join(ctx.root, "CONTEXT.md")
    stamp = now_iso(args.now)
    text, unresolved = fill(read_template(ctx, "orchestration/notice.md"), {"date": stamp[:10], "text": args.text.strip()})
    line = text
    body = read_text(path) if os.path.exists(path) else ""
    if line in body:
        emit({"ok": True, "command": "notice", "added": False, "context": path})
        return 0
    if CONTEXT_BEGIN in body:
        body = body.replace(CONTEXT_BEGIN, CONTEXT_BEGIN + "\n" + line, 1)
    else:
        body = "%s\n%s\n%s\n\n%s" % (CONTEXT_BEGIN, line, CONTEXT_END, body)
    write_if_changed(path, body)
    emit({"ok": True, "command": "notice", "added": True, "context": path})
    return 0


# ----------------------------------------------------------------------------- waves
CATALOGUES = {"metrics_catalogue.json", "health_catalogue.json", "build_waves.json"}


def collect_tasks(contract_dir):
    errs, tasks = [], {}
    if not os.path.isdir(contract_dir):
        raise Fail("contracts folder not found: %s" % contract_dir)
    for f in sorted(os.listdir(contract_dir)):
        if not f.endswith(".json") or f in CATALOGUES:
            continue
        try:
            with open(os.path.join(contract_dir, f), encoding="utf-8") as fh:
                data = json.load(fh)
        except (OSError, ValueError) as exc:
            errs.append("%s: unreadable (%s)" % (f, exc))
            continue
        for t in (data.get("build_tasks") or []) if isinstance(data, dict) else []:
            tid = t.get("id") if isinstance(t, dict) else None
            if not isinstance(tid, str) or not tid:
                errs.append("%s: a build task has no id" % f)
                continue
            if tid in tasks:
                errs.append("duplicate task id %s (in %s and %s)" % (tid, tasks[tid]["_src"], f))
                continue
            tasks[tid] = {"id": tid, "files": sorted(set(t.get("files") or [])), "depends_on": sorted(set(t.get("depends_on") or [])),
                          "effort_days": t.get("effort_days", 1) if isinstance(t.get("effort_days", 1), (int, float)) else 1,
                          "_src": f}
    return tasks, errs


def build_waves(tasks):
    """Return (waves, critical_path, errors)."""
    errs = []
    for t in tasks.values():
        for d in t["depends_on"]:
            if d not in tasks:
                errs.append("task %s: depends_on %s is not a task" % (t["id"], d))
    if errs:
        return [], [], errs
    deps = {i: t["depends_on"] for i, t in tasks.items()}
    order, level, cycle = topo(deps)
    if cycle:
        return [], [], ["task dependency cycle: " + " -> ".join(cycle)]
    by_level = {}
    for i in order:
        by_level.setdefault(level[i], []).append(i)
    waves = []
    for lv in sorted(by_level):
        subs = []  # each: {"tasks": [], "files": set()}
        for tid in sorted(by_level[lv]):
            files = set(tasks[tid]["files"])
            for s in subs:
                if not (s["files"] & files):
                    s["tasks"].append(tid)
                    s["files"] |= files
                    break
            else:
                subs.append({"tasks": [tid], "files": set(files)})
        for s in subs:
            waves.append({"id": "W%02d" % (len(waves) + 1), "tasks": sorted(s["tasks"]),
                          "files_owned_by_task": {t: tasks[t]["files"] for t in sorted(s["tasks"])}})
    weight = {i: tasks[i]["effort_days"] for i in tasks}
    path, _ = critical_path(order, deps, weight)
    return waves, path, []


def cmd_waves(args):
    ctx = prep(args, need_plan=False)
    cdir = args.contracts or os.path.join(ctx.root, "contracts")
    tasks, errs = collect_tasks(cdir)
    waves, path, e2 = build_waves(tasks) if not errs else ([], [], [])
    errs += e2
    if errs:
        emit({"ok": False, "command": "waves", "errors": errs})
        for e in errs:
            print("error: " + e, file=sys.stderr)
        return 1
    out = args.out or os.path.join(ctx.root, "plans", "BUILD_WAVES.json")
    doc = {"waves": waves, "critical_path": path}
    if not args.dry_run:
        write_if_changed(out, json.dumps(doc, sort_keys=True, indent=2) + "\n")
    res = {"ok": True, "command": "waves", "tasks": len(tasks), "waves": len(waves), "critical_path": path,
           "out": out, "dry_run": bool(args.dry_run)}
    if not tasks:
        res["warning"] = "no build_tasks found in %s: write the category contracts first" % cdir
        print("warning: " + res["warning"], file=sys.stderr)
    emit(res)
    return 0


# ----------------------------------------------------------------------------- JSON schema subset
def _type_ok(v, t):
    return {"object": isinstance(v, dict), "array": isinstance(v, list), "string": isinstance(v, str),
            "boolean": isinstance(v, bool), "null": v is None,
            "integer": isinstance(v, int) and not isinstance(v, bool),
            "number": isinstance(v, (int, float)) and not isinstance(v, bool)}.get(t, False)


def schema_errors(inst, schema, root=None, path="$"):
    """Validate inst against the JSON-schema subset used by templates/contracts. Returns a list of messages."""
    root = root if root is not None else schema
    errs = []
    if not isinstance(schema, dict):
        return errs
    if "$ref" in schema:
        node = root
        for part in schema["$ref"].lstrip("#/").split("/"):
            node = node.get(part, {}) if part else node
        return schema_errors(inst, node, root, path)
    if "type" in schema:
        types = schema["type"] if isinstance(schema["type"], list) else [schema["type"]]
        if not any(_type_ok(inst, t) for t in types):
            return ["%s: expected %s" % (path, "/".join(types))]
    if "const" in schema and inst != schema["const"]:
        errs.append("%s: must equal %r" % (path, schema["const"]))
    if "enum" in schema and inst not in schema["enum"]:
        errs.append("%s: %r not in %s" % (path, inst, schema["enum"]))
    if isinstance(inst, str):
        if "minLength" in schema and len(inst) < schema["minLength"]:
            errs.append("%s: shorter than %d" % (path, schema["minLength"]))
        if "maxLength" in schema and len(inst) > schema["maxLength"]:
            errs.append("%s: longer than %d" % (path, schema["maxLength"]))
        if "pattern" in schema and not re.search(schema["pattern"], inst):
            errs.append("%s: does not match %s" % (path, schema["pattern"]))
    if isinstance(inst, (int, float)) and not isinstance(inst, bool):
        if "minimum" in schema and inst < schema["minimum"]:
            errs.append("%s: below %s" % (path, schema["minimum"]))
        if "maximum" in schema and inst > schema["maximum"]:
            errs.append("%s: above %s" % (path, schema["maximum"]))
    if isinstance(inst, list):
        if "minItems" in schema and len(inst) < schema["minItems"]:
            errs.append("%s: fewer than %d items" % (path, schema["minItems"]))
        if "maxItems" in schema and len(inst) > schema["maxItems"]:
            errs.append("%s: more than %d items" % (path, schema["maxItems"]))
        if schema.get("uniqueItems") and len({json.dumps(x, sort_keys=True) for x in inst}) != len(inst):
            errs.append("%s: items must be unique" % path)
        if "items" in schema:
            for i, x in enumerate(inst):
                errs += schema_errors(x, schema["items"], root, "%s[%d]" % (path, i))
    if isinstance(inst, dict):
        props = schema.get("properties", {})
        for r in schema.get("required", []):
            if r not in inst:
                errs.append("%s: missing required %r" % (path, r))
        for k in sorted(inst):
            if k in props:
                errs += schema_errors(inst[k], props[k], root, "%s.%s" % (path, k))
            elif schema.get("additionalProperties") is False:
                errs.append("%s: unexpected key %r" % (path, k))
            elif isinstance(schema.get("additionalProperties"), dict):
                errs += schema_errors(inst[k], schema["additionalProperties"], root, "%s.%s" % (path, k))
    for key in ("allOf",):
        for sub in schema.get(key, []):
            errs += schema_errors(inst, sub, root, path)
    if "anyOf" in schema and not any(not schema_errors(inst, s, root, path) for s in schema["anyOf"]):
        errs.append("%s: matches none of anyOf" % path)
    if "oneOf" in schema and sum(1 for s in schema["oneOf"] if not schema_errors(inst, s, root, path)) != 1:
        errs.append("%s: must match exactly one of oneOf" % path)
    return errs


def schema_for(name):
    stem = name[:-5] if name.endswith(".json") else name
    return {"foundation": "foundation.schema.json", "metrics_catalogue": "metrics_catalogue.schema.json",
            "health_catalogue": "health_catalogue.schema.json",
            "build_waves": "build_waves.schema.json"}.get(stem, "category.schema.json")


def cmd_contracts(args):
    ctx = prep(args, need_plan=False)
    sdir = args.schemas or os.path.join(ctx.templates, "contracts")
    if not os.path.isdir(sdir):
        raise Fail("schemas folder not found: %s" % sdir)
    results, problems = [], []

    def check(file, schema_file):
        sp = os.path.join(sdir, schema_file)
        if not os.path.isfile(sp):
            raise Fail("schema not found: %s" % sp)
        with open(sp, encoding="utf-8") as fh:
            schema = json.load(fh)
        try:
            with open(file, encoding="utf-8") as fh:
                inst = json.load(fh)
        except (OSError, ValueError) as exc:
            errs = ["unreadable: %s" % exc]
        else:
            errs = schema_errors(inst, schema)
        results.append({"file": file, "schema": schema_file, "errors": errs})
        problems.extend("%s: %s" % (os.path.basename(file), e) for e in errs)

    if args.file:
        check(args.file, args.schema or schema_for(os.path.basename(args.file)))
    else:
        cdir = args.dir or os.path.join(ctx.root, "contracts")
        if not os.path.isdir(cdir):
            raise Fail("contracts folder not found: %s" % cdir)
        for f in sorted(os.listdir(cdir)):
            if f.endswith(".json"):
                check(os.path.join(cdir, f), schema_for(f))
        bw = os.path.join(ctx.root, "plans", "BUILD_WAVES.json")
        if os.path.isfile(bw):
            check(bw, "build_waves.schema.json")
        reg = args.register or os.path.join(ctx.root, "status", "screenshots.jsonl")
        if os.path.isfile(reg):
            with open(sdir and os.path.join(sdir, "register_line.schema.json"), encoding="utf-8") as fh:
                rs = json.load(fh)
            with open(reg, encoding="utf-8") as fh:
                for n, line in enumerate(fh, 1):
                    if not line.strip():
                        continue
                    try:
                        errs = schema_errors(json.loads(line), rs)
                    except ValueError:
                        errs = ["not JSON"]
                    problems.extend("screenshots.jsonl line %d: %s" % (n, e) for e in errs)
    emit({"ok": not problems, "command": "contracts", "checked": len(results), "errors": problems})
    for p in problems:
        print("error: " + p, file=sys.stderr)
    return 0 if not problems else 1


# ----------------------------------------------------------------------------- CLI
def build_parser():
    ap = argparse.ArgumentParser(prog="swarmkit.py", description=__doc__.split("\n\n")[0] + " Run a command with --help.",
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    def common(p, plan=True):
        p.add_argument("--config", help="fbux.yaml (validated and resolved on the fly)")
        p.add_argument("--resolved", help="fbux.resolved.json (from fbux_config.py check --write)")
        p.add_argument("--root", help="run workspace folder (default: root from config or plan)")
        p.add_argument("--units", help="plan file (default: <root>/units.yaml)")
        p.add_argument("--templates", help="templates folder (default: ../templates next to this script)")
        p.add_argument("--now", help="override the clock, ISO like 2026-01-31T09:00:00Z (tests, replays)")
        p.add_argument("--cpus", type=int, help="override CPU count for 'auto' sizing")
        p.add_argument("--ram-gb", type=float, help="override RAM in GB for 'auto' sizing")

    p = sub.add_parser("init", help="create the run workspace")
    common(p)
    p.add_argument("--force", action="store_true", help="rewrite CONTEXT.md")
    p.set_defaults(fn=cmd_init)

    p = sub.add_parser("plan", help="write a default units.yaml from the config")
    common(p)
    p.add_argument("--out", help="plan file to write (default <root>/units.yaml; .json allowed)")
    p.add_argument("--name", help="workflow name prefix (default: app name)")
    p.add_argument("--lanes", help="capture lanes, comma separated (default: one per category)")
    p.add_argument("--map", help="screen_map.csv: lanes are the distinct values of its 'lane' column")
    p.add_argument("--skip", help="comma list of capture,triage,reviews,benchmark to leave out")
    p.add_argument("--force", action="store_true", help="overwrite an existing plan")
    p.add_argument("--dry-run", action="store_true")
    p.set_defaults(fn=cmd_plan)

    p = sub.add_parser("validate", help="check the plan (exit 1 on errors)")
    common(p)
    p.add_argument("--strict", action="store_true", help="treat warnings as errors")
    p.set_defaults(fn=cmd_validate)

    p = sub.add_parser("gen", help="write specs/<id>.md for every unit")
    common(p)
    p.add_argument("--pending", action="store_true", help="skip units that already have a done marker")
    p.add_argument("--only", help="comma list of unit ids")
    p.add_argument("--dry-run", action="store_true")
    p.set_defaults(fn=cmd_gen)

    p = sub.add_parser("launch", help="print the next workflow bins (ready units first, few waiters)")
    common(p)
    p.add_argument("--max-workflows", type=int, help="override the workflow limit")
    p.add_argument("--record", action="store_true", help="remember launched units in status/launched.json")
    p.add_argument("--relaunch", action="store_true", help="include units recorded as launched (after a crash)")
    p.set_defaults(fn=cmd_launch)

    p = sub.add_parser("pending", help="units without a done marker")
    common(p)
    p.add_argument("--plain", action="store_true", help="one id per line")
    p.set_defaults(fn=cmd_pending)

    p = sub.add_parser("status", help="progress board")
    common(p)
    p.add_argument("--json", action="store_true", help="JSON only (default: table plus summary line)")
    p.set_defaults(fn=cmd_status)

    p = sub.add_parser("notice", help="prepend a dated NOTICE to CONTEXT.md")
    common(p)
    p.add_argument("text", help="notice text (one paragraph)")
    p.add_argument("--context", help="CONTEXT.md path (default <root>/CONTEXT.md)")
    p.set_defaults(fn=cmd_notice)

    p = sub.add_parser("waves", help="merge build_tasks of all contracts into BUILD_WAVES.json")
    common(p)
    p.add_argument("--contracts", help="contracts folder (default <root>/contracts)")
    p.add_argument("--out", help="output file (default <root>/plans/BUILD_WAVES.json)")
    p.add_argument("--dry-run", action="store_true")
    p.set_defaults(fn=cmd_waves)

    p = sub.add_parser("contracts", help="validate contracts against JSON schemas")
    common(p)
    p.add_argument("--dir", help="contracts folder (default <root>/contracts)")
    p.add_argument("--schemas", help="schemas folder (default <templates>/contracts)")
    p.add_argument("--file", help="validate one file instead of the folder")
    p.add_argument("--schema", help="schema file name for --file")
    p.add_argument("--register", help="screenshots.jsonl to check line by line")
    p.set_defaults(fn=cmd_contracts)
    return ap


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        return args.fn(args)
    except Fail as exc:
        emit({"ok": False, "command": args.cmd, "error": str(exc)})
        print("error: %s" % exc, file=sys.stderr)
        return 2
    except PlanErrors as exc:
        emit({"ok": False, "command": args.cmd, "errors": sorted(exc.errors)})
        for e in sorted(exc.errors):
            print("error: " + e, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
