#!/usr/bin/env python3
"""Coverage gates: set differences between what exists, what is mapped and what is captured.

  coverage.py discover   everything in the app source tree (doctypes, reports, pages, workspaces,
                         number cards, charts, web forms, onboarding, tours, custom fields) must
                         appear in discovery.<ver>.json. Source tree = --repo, or
                         <bench>/apps/<app> taken from the resolved config.
  coverage.py map        every built surface of the discovery file must appear in screen_map.csv
                         (by name or by its `where` column; touched core doctypes by their
                         "<DocType> form additions" row).
  coverage.py inventory  every capturable row of screen_map.csv (doctype, report, page, workspace,
                         dashboard, form section, web form) must be covered by the capture plan
                         or the screenshot register (match on row id, name or /app/<slug> route).

Common options: --resolved fbux.resolved.json (gives root, apps, benches), --version v16, and
explicit --discovery / --csv / --plan / --register / --repo to override the default paths:
  <root>/discovery/discovery.<ver>.json   <root>/map/screen_map.csv
  <root>/inventory/plan.json              <root>/status/screenshots.jsonl

Prints one JSON summary line with the missing items. Exit: 0 no gap, 1 gap found, 2 usage or
unreadable input.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # needed under `python3 -I`

CAPTURABLE = {"doctype", "report", "page", "workspace", "dashboard", "form section", "web form"}
PLAN_KEYS = {"id", "surface", "surface_id", "name", "doctype", "report", "route", "title", "row_id", "target", "lane", "url"}


def load_json(path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def paths(a):
    cfg = load_json(a.resolved) if a.resolved else {}
    root = Path(cfg["root"]) if cfg.get("root") else None
    ver = a.version or "v16"

    def pick(explicit, rel):
        if explicit:
            return Path(explicit)
        return (root / rel) if root else None

    return cfg, {
        "discovery": pick(a.discovery, "discovery/discovery.%s.json" % ver),
        "csv": pick(a.csv, "map/screen_map.csv"),
        "plan": pick(a.plan, "inventory/plan.json"),
        "register": pick(a.register, "status/screenshots.jsonl"),
    }


def result(cmd, missing, checked, extra=None):
    total = sum(len(v) for v in missing.values())
    out = {"cmd": "coverage " + cmd, "ok": total == 0, "missing_total": total,
           "missing": {k: sorted(v) for k, v in sorted(missing.items()) if v}, "checked": dict(sorted(checked.items()))}
    out.update(extra or {})
    sys.stdout.write(json.dumps(out, sort_keys=True) + "\n")
    return 0 if total == 0 else 1


def names(doc, key, field="name"):
    return {r[field] for r in doc.get(key, []) if r.get(field)}


def cmd_discover(a, cfg, p):
    import discover
    if not p["discovery"] or not p["discovery"].is_file():
        sys.stderr.write("discovery file not found: %s\n" % p["discovery"])
        return 2
    disc = load_json(p["discovery"])
    apps = disc.get("apps") or cfg.get("apps") or ([cfg["app"]] if cfg.get("app") else [])
    if not apps:
        sys.stderr.write("no app known: give --resolved or use a discovery file with apps\n")
        return 2
    missing, checked, db_only, info = {}, {}, {}, set()
    for app in apps:
        repo = Path(a.repo) if a.repo else None
        if repo is None:
            bench = (cfg.get("benches") or {}).get(a.version or "v16", {}).get("path")
            repo = Path(bench) / "apps" / app if bench else None
        if repo is None or not repo.is_dir():
            sys.stderr.write("source tree not found for %s (use --repo)\n" % app)
            return 2
        try:
            c = discover.collect_offline(repo, app, disc.get("modules") or None)
        except FileNotFoundError as exc:
            sys.stderr.write(str(exc) + "\n")
            return 2
        exp = discover.assemble(c["raw"], apps=[app], scans=c["scans"], modules=c["modules"], mode="offline", frappe_version=None, touched_meta={})
        for key, field in (("doctypes", "name"), ("reports", "name"), ("pages", "name"), ("workspaces", "name"), ("number_cards", "name"),
                           ("dashboard_charts", "name"), ("web_forms", "name"), ("module_onboardings", "name"), ("form_tours", "name"),
                           ("dashboards", "name")):
            want, have = names(exp, key, field), names(disc, key, field)
            checked[key] = checked.get(key, 0) + len(want)
            missing.setdefault(key, set()).update(want - have)
            db_only[key] = db_only.get(key, 0) + len(have - want)
        want = {"%s.%s" % (r["dt"], r["fieldname"]) for r in exp["custom_fields"]}
        have = {"%s.%s" % (r["dt"], r["fieldname"]) for r in disc.get("custom_fields", [])}
        checked["custom_fields"] = checked.get("custom_fields", 0) + len(want)
        gap = want - have
        if disc.get("modules"):
            # live discovery keeps custom fields of the listed modules (or with the prefix) only;
            # the source tree also holds fields of other modules: those are info, not a gap
            prefix = (cfg.get("prefix") or "").lower()
            mods = {m.lower() for m in disc["modules"]}
            by_key = {"%s.%s" % (r["dt"], r["fieldname"]): r for r in exp["custom_fields"]}
            out_of_scope = {g for g in gap
                            if (by_key[g].get("module") or "").lower() not in mods
                            and not (prefix and by_key[g]["fieldname"].lower().startswith(prefix))}
            info.update(out_of_scope)
            gap -= out_of_scope
        missing.setdefault("custom_fields", set()).update(gap)
    extra = {"db_only_counts": dict(sorted(db_only.items()))}
    if info:
        extra["custom_fields_out_of_module_scope"] = len(info)
    return result("discover", missing, checked, extra)


def read_rows(path):
    with open(path, newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def cmd_map(a, cfg, p):
    for k in ("discovery", "csv"):
        if not p[k] or not p[k].is_file():
            sys.stderr.write("%s file not found: %s\n" % (k, p[k]))
            return 2
    disc, rows = load_json(p["discovery"]), read_rows(p["csv"])
    names_ = {r["name"] for r in rows}
    kind_re = re.compile(r"^(DocType|Report|Page|Workspace|Dashboard Chart|Dashboard|Number Card|Web Form|Print Format|Module Onboarding|Form Tour|Custom HTML Block|core form|Workflow|Notification)\s+")
    where_names = {kind_re.sub("", r["where"].rsplit("; ", 1)[-1]) for r in rows}
    touched = {t["name"] for t in disc.get("touched_doctypes", [])}
    surfaces = {
        "doctypes": names(disc, "doctypes"), "reports": names(disc, "reports"), "pages": names(disc, "pages"),
        "workspaces": names(disc, "workspaces"), "number_cards": names(disc, "number_cards"),
        "dashboard_charts": names(disc, "dashboard_charts"), "dashboards": names(disc, "dashboards"),
        "web_forms": names(disc, "web_forms"), "print_formats": names(disc, "print_formats"),
        "touched_doctypes": touched, "module_onboardings": names(disc, "module_onboardings"), "form_tours": names(disc, "form_tours"),
    }
    missing, checked = {}, {}
    for key, items in surfaces.items():
        checked[key] = len(items)
        miss = set()
        for n in items:
            if key == "touched_doctypes":
                ok = ("%s form additions" % n) in names_
            elif n in names_ or n in where_names:
                ok = True
            else:
                ok = any(n in r["name"] for r in rows if r["kind"] == "user flow")  # onboarding, tours, workflows
            if not ok:
                miss.add(n)
        missing[key] = miss
    return result("map", missing, checked, {"rows": len(rows)})


def strings(obj, under_key=False):
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield from strings(v, k in PLAN_KEYS)
    elif isinstance(obj, list):
        for v in obj:
            yield from strings(v, under_key)
    elif isinstance(obj, str) and under_key:
        yield obj


def cmd_inventory(a, cfg, p):
    if not p["csv"] or not p["csv"].is_file():
        sys.stderr.write("csv file not found: %s\n" % p["csv"])
        return 2
    corpus = set()
    sources = []
    if p["plan"] and p["plan"].is_file():
        corpus.update(s.lower() for s in strings(load_json(p["plan"])))
        sources.append("plan")
    if p["register"] and p["register"].is_file():
        for ln in p["register"].read_text(encoding="utf-8").splitlines():
            if ln.strip():
                try:
                    rec = json.loads(ln)
                except ValueError:
                    continue
                corpus.update(str(rec.get(k, "")).lower() for k in ("lane", "title", "path", "state"))
        sources.append("register")
    if not sources:
        sys.stderr.write("neither plan nor register found (%s, %s)\n" % (p["plan"], p["register"]))
        return 2
    blob = "\n".join(sorted(corpus))
    rows = [r for r in read_rows(p["csv"]) if r["kind"] in CAPTURABLE and r["status"] == "built"]
    miss = set()
    for r in rows:
        route = "/app/" + re.sub(r"\s+", "-", r["name"].strip().lower())
        slug = re.sub(r"[^a-z0-9]+", "_", r["name"].lower()).strip("_")
        if not (r["id"].lower() in corpus or r["name"].lower() in corpus or route in blob or slug in blob):
            miss.add("%s (%s)" % (r["id"], r["name"]))
    return result("inventory", {"rows_without_capture": miss}, {"capturable_rows": len(rows)}, {"sources": sources})


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0], formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__.split("\n\n", 1)[1])
    ap.add_argument("gate", choices=["discover", "map", "inventory"])
    ap.add_argument("--resolved")
    ap.add_argument("--version", help="bench key, default v16")
    ap.add_argument("--discovery")
    ap.add_argument("--csv")
    ap.add_argument("--plan")
    ap.add_argument("--register")
    ap.add_argument("--repo", help="app source tree (repository root or package folder) for the discover gate")
    a = ap.parse_args(argv)
    try:
        cfg, p = paths(a)
    except (OSError, ValueError) as exc:
        sys.stderr.write("cannot read config: %s\n" % exc)
        return 2
    try:
        return {"discover": cmd_discover, "map": cmd_map, "inventory": cmd_inventory}[a.gate](a, cfg, p)
    except (OSError, ValueError) as exc:
        sys.stderr.write("cannot read input: %s\n" % exc)
        return 2


if __name__ == "__main__":
    sys.exit(main())
