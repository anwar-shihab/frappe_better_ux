#!/usr/bin/env python3
"""Render SCREEN_MAP.md and GAPS.md from the screen map CSV. The CSV is the only source of truth.

Counts, tables and journeys are recomputed from the CSV on every run, never typed by hand, so the
Markdown cannot drift from the data (the original run drifted 96 vs 93 rows before this rule).

Usage
  render_map.py --csv map/screen_map.csv --out-dir map/ [--gaps map/gaps.json] [--app NAME]
                [--resolved R] [--template-dir DIR] [--strict]
Files written: <out-dir>/SCREEN_MAP.md and <out-dir>/GAPS.md.
SCREEN_MAP.md is filled into templates/docs/screen_map.md (placeholders {{app}} {{total_rows}}
{{category_count}} {{when_you_need}} {{category_sections}} {{counts_table}} {{review_notes}}).

Validation: every row needs the structural columns and a unique id (errors). Category, status,
frequency and confidence outside their enums are warnings; --strict turns them into errors and
also requires purpose, why, primary_user and frequency (use it after the LLM refinement step). Exit: 0 ok, 1 validation failed, 2 usage error.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

COLUMNS = ["id", "category", "also_used_in", "name", "kind", "status", "primary_user", "frequency", "where",
           "purpose", "why", "rule_id", "confidence", "reachable_from_workspace", "lane", "notes"]
CATEGORIES = ["onboarding", "day_to_day", "cycle_close", "insight", "configuration", "admin_tools"]
LABELS = {"onboarding": "Onboarding", "day_to_day": "Day-to-day", "cycle_close": "Cycle close", "insight": "Insight",
          "configuration": "Configuration", "admin_tools": "Admin tools"}
QUESTIONS = {
    "onboarding": "Done once per company or record to make the app usable, or master data set at creation.",
    "day_to_day": "Touched while creating or correcting a transaction, or clearing an exception queue.",
    "cycle_close": "Runs on an external calendar (month, quarter, year, regulator) with prepare, review and finish steps.",
    "insight": "Read-only, for a decision or a health check, not for doing a task.",
    "configuration": "Changes behaviour later and rarely (yearly, law or company change, something wrong).",
    "admin_tools": "Rare, risky, for few people (install, repair, validate, audit, develop).",
}
GAP_OWNER = {"workspace-not-a-hub": "insight", "no-reminders-or-jobs": "cycle_close", "onboarding-without-checklist": "onboarding",
             "insight-empty": "insight", "unreachable-surfaces": "day_to_day", "navigation-scaffold-missing": "day_to_day"}
STATUSES = ["built", "partly", "doc-only", "mock-only", "planned"]
FREQUENCIES = ["once", "yearly", "on-event", "monthly/quarterly", "daily", "per-document", "never (automatic)"]
FREQ_RANK = {"daily": 0, "per-document": 1, "monthly/quarterly": 2, "on-event": 3, "yearly": 4, "once": 5, "never (automatic)": 6, "": 7}
CONF_RANK = {"high": 0, "med": 1, "low": 2}
STRUCTURAL = ["id", "category", "name", "kind", "status", "where", "rule_id", "confidence", "lane"]
FINAL = ["purpose", "why", "primary_user", "frequency"]

FALLBACK_TEMPLATE = """# Screen map: {{app}}

Generated from `screen_map.csv` by `render_map.py`. Edit the CSV, not this file.

Rows: {{total_rows}}. Categories: {{category_count}}.

## When you need to, go to

{{when_you_need}}

## Categories

{{category_sections}}

## Counts

{{counts_table}}

## Review notes

{{review_notes}}
"""


def esc(text) -> str:
    return str(text or "").replace("|", "\\|").replace("\n", " ")


def table(header, rows) -> str:
    out = ["| " + " | ".join(header) + " |", "|" + "|".join("---" for _ in header) + "|"]
    out += ["| " + " | ".join(esc(c) for c in r) + " |" for r in rows]
    return "\n".join(out)


def read_csv(path):
    with open(path, newline="", encoding="utf-8") as fh:
        rd = csv.DictReader(fh)
        missing = [c for c in COLUMNS if c not in (rd.fieldnames or [])]
        return list(rd), missing


def validate(rows, categories, strict):
    """Return (errors, warnings). Enum mismatches are warnings unless strict; structure is always an error."""
    errors, warnings = [], []
    ids = set()
    for i, r in enumerate(rows, 2):
        where = "line %d (%s)" % (i, r.get("id", "?"))
        for c in STRUCTURAL + (FINAL if strict else []):
            if not (r.get(c) or "").strip():
                errors.append("%s: empty %s" % (where, c))
        if r.get("id") in ids:
            errors.append("%s: duplicate id" % where)
        ids.add(r.get("id"))
        if r.get("category") and r["category"] not in categories:
            (errors if strict else warnings).append("%s: category %r not in %s" % (where, r["category"], categories))
        if r.get("status") and r["status"] not in STATUSES:
            (errors if strict else warnings).append("%s: status %r not in %s" % (where, r["status"], STATUSES))
        if r.get("frequency") and r["frequency"] not in FREQUENCIES:
            (errors if strict else warnings).append("%s: frequency %r not in %s" % (where, r["frequency"], FREQUENCIES))
        if r.get("confidence") and r["confidence"] not in CONF_RANK:
            (errors if strict else warnings).append("%s: confidence %r not in high|med|low" % (where, r["confidence"]))
        for a in filter(None, (r.get("also_used_in") or "").split(",")):
            if a not in categories:
                (errors if strict else warnings).append("%s: also_used_in %r not a category" % (where, a))
    return errors, warnings


def sort_key(r, order):
    return (order.get(r["category"], 99), r["lane"], r["name"].lower(), r["id"])


def when_you_need(rows, labels, order):
    picked = []
    per_cat = {}
    for r in sorted(rows, key=lambda r: (CONF_RANK.get(r["confidence"], 3), FREQ_RANK.get(r["frequency"], 7), r["name"].lower(), r["id"])):
        if r["status"] != "built" or r["kind"] in ("child table", "install/migrate step", "background job"):
            continue
        per_cat.setdefault(r["category"], []).append(r)
    for rnd in range(2):
        for c in sorted(per_cat, key=lambda c: order.get(c, 99)):
            if rnd < len(per_cat[c]) and len(picked) < 10:
                picked.append(per_cat[c][rnd])
    data = [[(r["purpose"] or "Work with %s" % r["name"]), "%s (%s)" % (r["name"], r["id"]), labels.get(r["category"], r["category"]), r["where"]] for r in picked]
    return table(["When you need to", "Go to", "Category", "Where"], data) if data else "(no built rows)"


def category_sections(rows, cats, labels):
    parts = []
    for c in cats:
        rs = [r for r in rows if r["category"] == c]
        parts.append("### %s (%d)\n\n%s\n" % (labels.get(c, c), len(rs), QUESTIONS.get(c, "Custom category: see the config question.")))
        if rs:
            parts.append(table(["Id", "Name", "Kind", "Status", "Who", "How often", "Where", "Purpose", "Also in"],
                               [[r["id"], r["name"], r["kind"], r["status"], r["primary_user"], r["frequency"], r["where"], r["purpose"], r["also_used_in"]] for r in rs]) + "\n")
        else:
            parts.append("No rows. An empty category is a finding, not a gap to fill with invented screens.\n")
    return "\n".join(parts)


def counts_table(rows, cats, labels):
    statuses = [s for s in STATUSES if any(r["status"] == s for r in rows)] or ["built"]
    data = []
    for c in cats:
        rs = [r for r in rows if r["category"] == c]
        data.append([labels.get(c, c)] + [sum(1 for r in rs if r["status"] == s) for s in statuses] + [len(rs)])
    data.append(["Total"] + [sum(1 for r in rows if r["status"] == s) for s in statuses] + [len(rows)])
    out = [table(["Category"] + statuses + ["Total"], data)]
    kinds = sorted({r["kind"] for r in rows})
    out.append(table(["Kind", "Rows"], [[k, sum(1 for r in rows if r["kind"] == k)] for k in kinds]))
    out.append(table(["Confidence", "Rows", "Meaning"], [
        ["high", sum(1 for r in rows if r["confidence"] == "high"), "rule is decisive"],
        ["med", sum(1 for r in rows if r["confidence"] == "med"), "LLM confirms"],
        ["low", sum(1 for r in rows if r["confidence"] == "low"), "LLM decides"]]))
    return "\n\n".join(out)


def gaps_doc(app, rows, gaps, cats, labels, order):
    out = ["# Gaps: %s" % app, "",
           "Ranked by risk first, then by cost to fix. Code wins when a document disagrees with it. Risk and cost are left for the reviewer.", "",
           "## Ranked gaps", ""]
    data = []
    for i, g in enumerate(gaps, 1):
        ev = g.get("evidence", [])
        shown = ", ".join(ev[:6]) + (" (+%d more)" % (len(ev) - 6) if len(ev) > 6 else "")
        owner = GAP_OWNER.get(g["taxonomy"], "")
        data.append([i, "%s: %s" % (g["taxonomy"], g["summary"]), shown or "-", "", "", labels.get(owner, owner)])
    out.append(table(["Rank", "Gap (taxonomy name)", "Evidence", "Risk", "Cost", "Suggested category owner"], data) if data else "No gaps found by the rules.")
    two = sorted(r["name"] for r in rows if r["also_used_in"])
    unreach = sorted(r["name"] for r in rows if r["reachable_from_workspace"] in ("n", "no"))
    low = sorted(r["id"] for r in rows if r["confidence"] == "low")
    out += ["", "## Other gaps and surprises", "",
            "- Surfaces not reachable from any workspace, sidebar or dock: %s" % (", ".join(unreach) or "none"),
            "- Rows that fit two categories: %s" % (", ".join(two) or "none"),
            "- Rows where the rule was unsure (confidence low): %d" % len(low), "",
            "## Journeys per persona", "",
            "Top 5 screens in order. Built path first; unbuilt steps go under \"Coming\".", ""]
    personas = sorted({r["primary_user"] for r in rows if r["primary_user"]})
    for p in personas:
        mine = sorted((r for r in rows if r["primary_user"] == p and r["kind"] not in ("install/migrate step", "background job")),
                      key=lambda r: (FREQ_RANK.get(r["frequency"], 7), order.get(r["category"], 99), r["name"].lower(), r["id"]))[:5]
        built = [r for r in mine if r["status"] == "built"]
        coming = [r for r in mine if r["status"] != "built"]
        out += ["### %s" % p, "", table(["Step", "Screen id", "Name", "Status"], [[i, r["id"], r["name"], r["status"]] for i, r in enumerate(built, 1)]), ""]
        out += ["Coming:", ""] + (["- %s (%s)" % (r["name"], r["status"]) for r in coming] or ["- none"]) + [""]
    if not personas:
        out += ["No persona found: fill `primary_user` in the CSV.", ""]
    out += ["## Review notes", "", "None yet.", ""]
    return "\n".join(out)


def fill(template: str, values: dict) -> str:
    for k, v in values.items():
        template = template.replace("{{%s}}" % k, str(v))
    return template


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0], formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__.split("\n\n", 1)[1])
    ap.add_argument("--csv", help="screen_map.csv (default <root>/map/screen_map.csv with --resolved)")
    ap.add_argument("--out-dir", help="folder for the rendered Markdown (default <root>/map with --resolved)")
    ap.add_argument("--gaps", help="gaps.json from triage.py (default: gaps.json next to the CSV, if present)")
    ap.add_argument("--app", help="app name for headings (default: first app of --resolved or the CSV folder name)")
    ap.add_argument("--resolved", help="fbux.resolved.json: categories, cycle_label, app")
    ap.add_argument("--template-dir", default=str(Path(__file__).resolve().parent.parent / "templates" / "docs"))
    ap.add_argument("--strict", action="store_true", help="also require purpose, why, primary_user, frequency")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)
    try:
        cfg = json.loads(Path(a.resolved).read_text(encoding="utf-8")) if a.resolved else {}
        if cfg.get("root"):
            a.csv = a.csv or str(Path(cfg["root"]) / "map" / "screen_map.csv")
            a.out_dir = a.out_dir or str(Path(cfg["root"]) / "map")
        if not a.csv or not a.out_dir:
            ap.error("--csv and --out-dir are required (or give --resolved)")
        rows, missing = read_csv(a.csv)
        gp = Path(a.gaps) if a.gaps else Path(a.csv).with_name("gaps.json")
        gaps = json.loads(gp.read_text(encoding="utf-8")) if gp.is_file() else []
    except (OSError, ValueError) as exc:
        sys.stderr.write("cannot read input: %s\n" % exc)
        return 2
    if missing:
        sys.stderr.write("CSV is missing columns: %s\n" % ", ".join(missing))
        return 1
    cats = [c for c in (cfg.get("categories") or CATEGORIES)]
    for c in CATEGORIES:  # a category used by a row but not configured is still rendered
        if c not in cats and any(r["category"] == c for r in rows):
            cats.append(c)
    for r in rows:
        if r["category"] not in cats:
            cats.append(r["category"])
    labels = dict(LABELS)
    if cfg.get("cycle_label"):
        labels["cycle_close"] = cfg["cycle_label"]
    errors, warnings = validate(rows, set(cats), a.strict)
    if warnings:
        sys.stderr.write("warning: %d enum mismatches (first: %s)\n" % (len(warnings), warnings[0]))
    if errors:
        sys.stderr.write("\n".join(errors[:50]) + ("\n... %d more\n" % (len(errors) - 50) if len(errors) > 50 else "\n"))
        sys.stdout.write(json.dumps({"cmd": "render_map", "ok": False, "errors": len(errors)}, sort_keys=True) + "\n")
        return 1
    order = {c: i for i, c in enumerate(cats)}
    rows.sort(key=lambda r: sort_key(r, order))
    app = a.app or cfg.get("app") or ((cfg.get("apps") or [""])[0]) or Path(a.csv).resolve().parent.parent.name
    tpl_path = Path(a.template_dir) / "screen_map.md"
    tpl = tpl_path.read_text(encoding="utf-8") if tpl_path.is_file() else FALLBACK_TEMPLATE
    smap = fill(tpl, {"app": app, "total_rows": len(rows), "category_count": len({r["category"] for r in rows}),
                      "when_you_need": when_you_need(rows, labels, order), "category_sections": category_sections(rows, cats, labels).rstrip("\n"),
                      "counts_table": counts_table(rows, cats, labels), "review_notes": "None yet."})
    gdoc = gaps_doc(app, rows, gaps, cats, labels, order)
    if not a.dry_run:
        out = Path(a.out_dir)
        out.mkdir(parents=True, exist_ok=True)
        (out / "SCREEN_MAP.md").write_text(smap.rstrip("\n") + "\n", encoding="utf-8")
        (out / "GAPS.md").write_text(gdoc.rstrip("\n") + "\n", encoding="utf-8")
    sys.stdout.write(json.dumps({"cmd": "render_map", "ok": True, "rows": len(rows), "gaps": len(gaps), "out_dir": a.out_dir,
                                 "unfilled_placeholders": smap.count("{{"), "warnings": len(warnings)}, sort_keys=True) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
