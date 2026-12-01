#!/usr/bin/env python3
"""plan_states.py - turn discovery metadata into a deterministic capture plan.

Same input gives the same bytes. The plan lists, per lane, numbered steps; each step
is one screenshot with URL, actions, metadata hooks and variants. capture.js runs it.

Input  : --discovery discovery.<ver>.json   (doctypes, reports, workspaces, pages, web_forms)
         --map screen_map.csv               (optional; gives a category per surface)
         --resolved fbux.resolved.json | --config fbux.yaml   (optional; capture hints)
Output : --out inventory/plan.json          (add --after for the verify phase)

Minimum discovery shape (extra keys are ignored):
  {"doctypes": [{"name": "Lease", "issingle": 0, "istable": 0, "is_submittable": 0,
                 "route": "lease",                      # optional
                 "fields": [{"fieldname": "tenant", "fieldtype": "Link", "label": "Tenant",
                             "depends_on": "eval:doc.kind=='Fixed'", "collapsible": 0,
                             "options": "A\\nB", "in_standard_filter": 0}]}],
   "reports": [{"name": "Rent Roll", "report_type": "Script Report", "ref_doctype": "Lease",
                "filters": [{"fieldname": "company", "reqd": 1, "default": null}]}],
   "workspaces": [{"name": "Acme Rent"}], "pages": [{"name": "rent-setup"}],
   "web_forms": [{"route": "apply"}]}

Hints (config capture.hints, keyed by surface name), all optional:
  {"Lease": {"seed": "LEASE-0001", "fill": {"tenant": "T-1"}, "list_filters": {"status": "Active"},
             "skip": false, "themes": true},
   "Rent Roll": {"filters_ok": {"company": "Acme Co"}, "filters_bad": [{"from_date": "not-a-date"}]}}
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from pathlib import Path
from urllib.parse import quote

SCHEMA = "fbux.plan/1"
FAMILY = {"form": "forms", "single": "forms", "report": "reports", "workspace": "workspaces",
          "page": "pages", "web_form": "pages"}
KIND_ORDER = {"form": 0, "single": 0, "report": 1, "workspace": 2, "page": 3, "web_form": 3}
LAYOUT_FIELDS = {"Section Break", "Column Break", "Tab Break", "HTML", "Heading", "Button", "Fold"}
DEFAULTS = {"max_sections": 8, "max_depends": 6, "max_tabs": 8, "max_steps_per_lane": 40,
            "mobile_viewport": [390, 844], "route_prefix": "/app"}
SLUG_RE = re.compile(r"[^a-z0-9]+")
EQ_RE = re.compile(r"""doc\.(\w+)\s*={2,3}\s*(?:(['"])(.*?)\2|(-?\d+(?:\.\d+)?))""")
TRUTHY_RE = re.compile(r"^(?:eval:)?\s*doc\.(\w+)\s*$")


def slug(s, sep: str = "_") -> str:
    out = SLUG_RE.sub(sep, str(s).lower()).strip(sep)
    return out or "x"


def route_of(name: str) -> str:
    """Frappe desk route of a DocType or workspace: lower case, hyphens."""
    return slug(name, "-")


def q(s) -> str:
    return quote(str(s), safe="")


def qs(params: dict) -> str:
    return "&".join(f"{quote(str(k), safe='')}={quote(str(v), safe='')}" for k, v in sorted(params.items()))


def as_list(v):
    return v if isinstance(v, list) else []


def name_of(item):
    if isinstance(item, str):
        return item
    if isinstance(item, dict):
        return item.get("name") or item.get("route")
    return None


def step(surface, kind, state, title, url, **kw):
    s = {"surface": surface, "kind": kind, "state": state, "title": title, "url": url}
    s.update({k: v for k, v in kw.items() if v not in (None, [], {}, "")})
    return s


def form_steps(dt: dict, hints: dict, opt: dict) -> list:
    name = dt["name"]
    rp = opt["route_prefix"]
    route = dt.get("route") or route_of(name)
    fields = [f for f in as_list(dt.get("fields")) if isinstance(f, dict)]
    by_name = {f.get("fieldname"): f for f in fields}
    single = bool(dt.get("issingle"))
    base = f"{rp}/{route}" if single else f"{rp}/{route}/new"
    wait = ".form-layout"
    variants = bool(hints.get("themes", True))
    collect_full = [{"hook": "form_layout"}, {"hook": "form_fields", "fields": "all"}]
    out = []
    first_state = "single_default" if single else "new_empty"
    out.append(step(name, "form", first_state, f"{name}: {'open' if single else 'new, empty'}", base,
                    wait_for=wait, collect=collect_full,
                    themes=["dark"] if variants else None, dirs=["rtl"] if variants else None))
    tabs = [f for f in fields if f.get("fieldtype") == "Tab Break" and f.get("label")]
    for f in tabs[1:1 + opt["max_tabs"]]:
        out.append(step(name, "form", f"tab_{slug(f['label'])}", f"{name}: tab {f['label']}", base, wait_for=wait,
                        actions=[{"do": "activate_tab", "label": f["label"]}],
                        collect=[{"hook": "form_fields", "fields": "all"}]))
    secs = [f for f in fields if f.get("fieldtype") == "Section Break" and f.get("collapsible") and f.get("label")]
    for f in secs[:opt["max_sections"]]:
        out.append(step(name, "form", f"section_{slug(f['label'])}", f"{name}: section {f['label']} expanded", base,
                        wait_for=wait, actions=[{"do": "expand_section", "label": f["label"]}]))
    seen = set()
    n_dep = 0
    for f in fields:
        dep = f.get("depends_on")
        if not dep or n_dep >= opt["max_depends"]:
            continue
        m = EQ_RE.search(str(dep))
        src, val = None, None
        if m:
            src = m.group(1)
            if m.group(2):
                val = m.group(3)
            else:
                val = float(m.group(4)) if "." in m.group(4) else int(m.group(4))
        else:
            t = TRUTHY_RE.match(str(dep).strip())
            if t:
                src, val = t.group(1), 1
        tgt = f.get("fieldname")
        if not src or src not in by_name or not tgt or (tgt, src, str(val)) in seen:
            continue
        seen.add((tgt, src, str(val)))
        n_dep += 1
        out.append(step(name, "form", f"dep_{slug(tgt)}_when_{slug(src)}_{slug(val)}",
                        f"{name}: {tgt} shown when {src} = {val}", base, wait_for=wait,
                        actions=[{"do": "set_value", "fieldname": src, "value": val}, {"do": "reveal", "fieldname": tgt}],
                        collect=[{"hook": "form_fields", "fields": [tgt, src]}]))
    if not single:
        out.append(step(name, "form", "save_error_mandatory", f"{name}: save with mandatory fields empty", base,
                        wait_for=wait, actions=[{"do": "save", "settle_ms": 2500}]))
        fill = hints.get("fill")
        if isinstance(fill, dict) and fill:
            acts = [{"do": "set_value", "fieldname": k, "value": fill[k]} for k in sorted(fill)]
            out.append(step(name, "form", "filled_unsaved", f"{name}: filled, not saved", base, wait_for=wait,
                            actions=acts, collect=[{"hook": "form_fields", "fields": sorted(fill)}]))
    seed = hints.get("seed")
    if seed:
        out.append(step(name, "form", "existing_seed", f"{name}: existing record {seed}", f"{rp}/{route}/{q(seed)}",
                        wait_for=wait, collect=collect_full))
    if not single:
        out.extend(list_steps(dt, hints, opt, route))
    return out


def list_steps(dt: dict, hints: dict, opt: dict, route: str) -> list:
    name, rp = dt["name"], opt["route_prefix"]
    fields = [f for f in as_list(dt.get("fields")) if isinstance(f, dict)]
    wait = ".layout-main-section"
    out = [step(name, "list", "list_default", f"{name}: list", f"{rp}/{route}", wait_for=wait,
                collect=[{"hook": "list_columns"}], themes=["dark"] if hints.get("themes", True) else None)]
    flt = hints.get("list_filters")
    if not flt:
        for f in fields:
            if f.get("fieldtype") == "Select" and f.get("in_standard_filter") and f.get("options"):
                opts = [o for o in str(f["options"]).split("\n") if o.strip()]
                if opts:
                    flt = {f["fieldname"]: opts[0]}
                    break
    if flt:
        out.append(step(name, "list", "list_filtered", f"{name}: list filtered by {', '.join(sorted(flt))}",
                        f"{rp}/{route}?{qs(flt)}", wait_for=wait, collect=[{"hook": "list_columns"}]))
    out.append(step(name, "list", "list_report_view", f"{name}: report view", f"{rp}/{route}/view/report",
                    wait_for=wait, collect=[{"hook": "list_columns"}]))
    return out


def report_steps(rep: dict, hints: dict, opt: dict) -> list:
    name, rp = rep["name"], opt["route_prefix"]
    rtype = rep.get("report_type") or "Script Report"
    if rtype == "Report Builder" and rep.get("ref_doctype"):
        url = f"{rp}/{route_of(rep['ref_doctype'])}/view/report/{q(name)}"
    else:
        url = f"{rp}/query-report/{q(name)}"
    wait = ".layout-main-section"
    col = [{"hook": "report_info"}]
    variants = bool(hints.get("themes", True))
    out = [step(name, "report", "initial", f"{name}: initial", url, wait_for=wait, collect=col,
                themes=["dark"] if variants else None, dirs=["rtl"] if variants else None)]
    ok = hints.get("filters_ok")
    if isinstance(ok, dict) and ok:
        out.append(step(name, "report", "filters_set", f"{name}: filters set", url, wait_for=wait,
                        actions=[{"do": "set_filter", "fieldname": k, "value": ok[k]} for k in sorted(ok)], collect=col))
    reqd = [f for f in as_list(rep.get("filters")) if isinstance(f, dict) and f.get("reqd") and not f.get("default") and f.get("fieldname")]
    if reqd:
        fn = sorted(f["fieldname"] for f in reqd)[0]
        out.append(step(name, "report", f"missing_required_{slug(fn)}", f"{name}: required filter {fn} empty", url,
                        wait_for=wait, actions=[{"do": "set_filter", "fieldname": fn, "value": ""}], collect=col))
    for i, bad in enumerate(as_list(hints.get("filters_bad")), 1):
        if isinstance(bad, dict) and bad:
            out.append(step(name, "report", f"bad_filter_{i}_{slug('_'.join(sorted(bad)))}",
                            f"{name}: invalid filter {', '.join(sorted(bad))}", url, wait_for=wait,
                            actions=[{"do": "set_filter", "fieldname": k, "value": bad[k]} for k in sorted(bad)], collect=col))
    out.append(step(name, "report", "menu_open", f"{name}: menu open", url, wait_for=wait,
                    actions=[{"do": "click", "selector": ".menu-btn-group .btn, .menu-btn-group-label"}], collect=col))
    return out


def workspace_steps(ws: dict, hints: dict, opt: dict) -> list:
    name, rp = ws["name"], opt["route_prefix"]
    url = f"{rp}/{ws.get('route') or route_of(name)}"
    wait = ".layout-main-section"
    return [
        step(name, "workspace", "full_page", f"{name}: workspace", url, wait_for=wait,
             collect=[{"hook": "workspace_blocks"}], themes=["dark"], dirs=["rtl"]),
        step(name, "workspace", "full_page_long", f"{name}: workspace, whole page", url, wait_for=wait, full_page=True),
        step(name, "workspace", "mobile", f"{name}: workspace at phone width", url, wait_for=wait,
             viewport=opt["mobile_viewport"]),
    ]


def page_steps(pg: dict, kind: str, opt: dict) -> list:
    nm = name_of(pg) or "page"
    route = pg.get("route")
    if kind == "web_form":
        url = "/" + str(route or nm).lstrip("/")
    else:
        url = f"{opt['route_prefix']}/{route or nm}".replace("//", "/")
    return [step(nm, kind, "default", f"{nm}: {kind.replace('_', ' ')}", url, themes=["dark"] if kind == "page" else None)]


def load_json(path: str):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def load_cfg(resolved, config) -> dict:
    if resolved:
        return load_json(resolved)
    if config:
        try:
            import yaml  # type: ignore
        except ImportError:
            raise SystemExit("PyYAML is needed for --config; use --resolved JSON instead") from None
        return yaml.safe_load(Path(config).read_text(encoding="utf-8")) or {}
    return {}


def load_map(path) -> dict:
    """lower-case name -> category, from screen_map.csv (columns id,category,name,kind,where,...)."""
    out: dict = {}
    if not path:
        return out
    with open(path, newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            cat = (row.get("category") or "").strip()
            if not cat:
                continue
            for key in ("name", "where"):
                v = (row.get(key) or "").strip().lower()
                if v and v not in out:
                    out[v] = cat
    return out


def collect_surfaces(disc: dict, hints: dict, extra: list, opt: dict) -> list:
    surf = []
    for dt in as_list(disc.get("doctypes")):
        if not isinstance(dt, dict) or not dt.get("name") or dt.get("istable"):
            continue
        h = hints.get(dt["name"], {})
        if h.get("skip"):
            continue
        surf.append((dt["name"], "single" if dt.get("issingle") else "form", form_steps(dt, h, opt)))
    for rep in as_list(disc.get("reports")):
        if isinstance(rep, dict) and rep.get("name") and not hints.get(rep["name"], {}).get("skip"):
            surf.append((rep["name"], "report", report_steps(rep, hints.get(rep["name"], {}), opt)))
    for ws in as_list(disc.get("workspaces")):
        if isinstance(ws, dict) and ws.get("name") and not hints.get(ws["name"], {}).get("skip"):
            surf.append((ws["name"], "workspace", workspace_steps(ws, hints.get(ws["name"], {}), opt)))
    for pg in as_list(disc.get("pages")):
        n = name_of(pg)
        if n and not hints.get(n, {}).get("skip"):
            surf.append((n, "page", page_steps(pg if isinstance(pg, dict) else {"name": pg}, "page", opt)))
    for wf in as_list(disc.get("web_forms")):
        n = name_of(wf)
        if n:
            surf.append((n, "web_form", page_steps(wf if isinstance(wf, dict) else {"route": wf}, "web_form", opt)))
    for ex in extra or []:
        if isinstance(ex, dict) and ex.get("route"):
            n = ex.get("id") or ex["route"]
            kind = ex.get("kind", "page")
            url = ex["route"] if ex["route"].startswith("/") else "/" + ex["route"]
            surf.append((n, kind if kind in KIND_ORDER else "page", [step(n, kind, "default", f"{n}: {kind}", url)]))
    surf.sort(key=lambda t: (KIND_ORDER.get(t[1], 9), t[0].lower(), t[0]))
    return [{"name": n, "kind": k, "steps": s} for n, k, s in surf]


def build_plan(disc: dict, cfg: dict, cat_map: dict, *, after: bool = False, changed=None, max_steps=None) -> dict:
    cap = cfg.get("capture") or {}
    opt = dict(DEFAULTS)
    opt["route_prefix"] = cap.get("route_prefix", DEFAULTS["route_prefix"])
    opt["mobile_viewport"] = cap.get("mobile_viewport", DEFAULTS["mobile_viewport"])
    for k in ("max_sections", "max_depends", "max_tabs"):
        if k in cap:
            opt[k] = int(cap[k])
    hints = cap.get("hints") or {}
    limit = int(max_steps or cap.get("max_steps_per_lane") or DEFAULTS["max_steps_per_lane"])
    surfaces = collect_surfaces(disc, hints, cfg.get("surfaces_extra") or [], opt)
    if changed is not None:
        surfaces = [s for s in surfaces if s["name"].lower() in changed]
    lanes: dict = {}
    for s in surfaces:
        cat = cat_map.get(s["name"].lower(), "all" if not cat_map else "uncategorised")
        family = FAMILY.get(s["kind"], "pages")
        lane_key = f"{slug(cat)}_{family}"
        lanes.setdefault(lane_key, {"category": cat, "family": family, "steps": []})["steps"].extend(s["steps"])
    out_lanes = []
    for key in sorted(lanes):
        steps = lanes[key]["steps"]
        chunks = [steps[i:i + limit] for i in range(0, len(steps), limit)] or [[]]
        for ci, chunk in enumerate(chunks, 1):
            lid = key if ci == 1 else f"{key}_{ci}"
            numbered = []
            for n, st in enumerate(chunk, 1):
                st = dict(st)
                st["n"] = n
                st["id"] = f"{slug(st['surface'])}.{st['state']}"
                numbered.append(st)
            out_lanes.append({"id": lid, "category": lanes[key]["category"], "family": lanes[key]["family"], "steps": numbered})
    total = sum(len(ln["steps"]) for ln in out_lanes)
    apps = cfg.get("apps") or ([cfg["app"]] if cfg.get("app") else [])
    return {"schema": SCHEMA, "phase": "after" if after else "before", "app": apps[0] if apps else disc.get("app"),
            "stats": {"lanes": len(out_lanes), "steps": total, "surfaces": len(surfaces)}, "lanes": out_lanes}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Build a deterministic capture plan from discovery metadata.",
                                 formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__)
    ap.add_argument("--discovery", help="discovery.<ver>.json (default <root>/discovery/discovery.<version>.json with --resolved)")
    ap.add_argument("--version", default="v16", help="bench key for the default --discovery name (default v16)")
    ap.add_argument("--map", help="screen_map.csv (category per surface)")
    ap.add_argument("--resolved", help="fbux.resolved.json")
    ap.add_argument("--config", help="fbux.yaml (needs PyYAML)")
    ap.add_argument("--out", help="plan file to write (default <root>/inventory/plan.json with --resolved)")
    ap.add_argument("--after", action="store_true", help="plan for the verify phase (screens/after)")
    ap.add_argument("--changed", help="file with one surface name per line; plan only these (use with --after)")
    ap.add_argument("--max-steps", type=int, help="steps per lane before a lane is split (default 40)")
    ap.add_argument("--dry-run", action="store_true", help="print the summary, write nothing")
    a = ap.parse_args(argv)
    try:
        cfg = load_cfg(a.resolved, a.config)
        if cfg.get("root"):
            a.discovery = a.discovery or str(Path(cfg["root"]) / "discovery" / ("discovery.%s.json" % a.version))
            a.out = a.out or str(Path(cfg["root"]) / "inventory" / "plan.json")
            a.map = a.map or (str(Path(cfg["root"]) / "map" / "screen_map.csv") if (Path(cfg["root"]) / "map" / "screen_map.csv").is_file() else None)
        if not a.discovery or not a.out:
            raise ValueError("--discovery and --out are required (or give --resolved)")
        disc = load_json(a.discovery)
        cat_map = load_map(a.map)
        changed = None
        if a.changed:
            changed = {ln.strip().lower() for ln in Path(a.changed).read_text(encoding="utf-8").splitlines()
                       if ln.strip() and not ln.startswith("#")}
    except (OSError, ValueError, SystemExit) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    plan = build_plan(disc, cfg, cat_map, after=a.after, changed=changed, max_steps=a.max_steps)
    text = json.dumps(plan, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
    if not a.dry_run:
        p = Path(a.out)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
    print(json.dumps({"out": a.out, "dry_run": a.dry_run, **plan["stats"]}, sort_keys=True))
    return 0 if plan["stats"]["steps"] else 1


if __name__ == "__main__":
    sys.exit(main())
