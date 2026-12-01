#!/usr/bin/env python3
"""First-pass screen map from discovery metadata: one CSV row per surface, no LLM.

Reads discovery.<ver>.json (from discover.py) and applies the rules R01-R14 (the table in
RULES below, also printed by --list-rules) plus extra rules X01-X10 for surface kinds the R-rules
do not cover. Every row records the `rule_id` that fired and a `confidence` (high|med|low).
The LLM later only refines rows below `high` and writes `purpose` and `why` (left empty here).

CSV columns (fixed order, the source of truth for render_map.py and coverage.py)
  id,category,also_used_in,name,kind,status,primary_user,frequency,where,purpose,why,
  rule_id,confidence,reachable_from_workspace,lane,notes

Also writes gaps.json next to the CSV (taxonomy gaps found by rules R12, R14 and checks).

Usage
  triage.py --resolved fbux.resolved.json [--version v16]    (reads <root>/discovery, writes <root>/map)
  triage.py --discovery discovery/discovery.v16.json --out map/screen_map.csv [--resolved R]
  triage.py --list-rules
Exit: 0 ok, 2 usage or unreadable input. Output is byte-identical for identical input.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from pathlib import Path

COLUMNS = ["id", "category", "also_used_in", "name", "kind", "status", "primary_user", "frequency", "where",
           "purpose", "why", "rule_id", "confidence", "reachable_from_workspace", "lane", "notes"]
CATEGORIES = ["onboarding", "day_to_day", "cycle_close", "insight", "configuration", "admin_tools"]
FREQUENCIES = ["once", "yearly", "on-event", "monthly/quarterly", "daily", "per-document", "never (automatic)"]

# Rules R01-R14 are the table of the categorisation rubric, kept here as data. X-rules extend it.
RULES = [
    {"id": "R01", "signal": "DocType issingle=1 owned by the app", "category": "configuration", "confidence": "high"},
    {"id": "R02", "signal": "non-single, non-submittable, few fields, name has Settings/Profile/Setup", "category": "onboarding", "confidence": "med"},
    {"id": "R03", "signal": "code list: few simple fields, autoname field:..., or name has Type/Category/Reason/Code", "category": "configuration", "confidence": "high"},
    {"id": "R04", "signal": "core master doctype (Item, Customer ...) that the app only adds custom fields to", "category": "onboarding", "confidence": "med"},
    {"id": "R05", "signal": "submittable doctype (or child of one), or core submittable with app custom fields", "category": "day_to_day", "confidence": "high"},
    {"id": "R06", "signal": "Script/Query report with a from/to/period/fiscal filter", "category": "cycle_close", "confidence": "med"},
    {"id": "R07", "signal": "report without period filter, or Report Builder report", "category": "insight", "confidence": "low"},
    {"id": "R08", "signal": "Number Card, Dashboard Chart, Dashboard", "category": "insight", "confidence": "high"},
    {"id": "R09", "signal": "whitelisted method, button, page, patch, install hook or CLI command named backfill/repair/fix/...", "category": "admin_tools", "confidence": "high"},
    {"id": "R10", "signal": "doctype only System Manager can use (admin_tools) or only read roles (configuration)", "category": "admin_tools", "confidence": "low"},
    {"id": "R11", "signal": "doc_events validate/before_submit/on_submit ... handlers", "category": "day_to_day", "confidence": "med"},
    {"id": "R12", "signal": "workspace order: first 3 shortcuts primary; Settings/Setup header group = configuration; not in any navigation = unreachable", "category": "modifier", "confidence": "med"},
    {"id": "R13", "signal": "Custom Fields grouped per target doctype (one row per dt)", "category": "per R04/R05", "confidence": "high"},
    {"id": "R14", "signal": "scheduler_events empty while a deadline-like field exists: emit a GAP", "category": "gap", "confidence": "n/a"},
    {"id": "X00", "signal": "fallback: app doctype no other rule matched", "category": "day_to_day", "confidence": "low"},
    {"id": "X01", "signal": "scheduler_events entry (background job)", "category": "admin_tools", "confidence": "low"},
    {"id": "X02", "signal": "workspace: insight blocks present -> insight, else day_to_day", "category": "insight|day_to_day", "confidence": "med|low"},
    {"id": "X03", "signal": "Custom HTML Block", "category": "insight", "confidence": "low"},
    {"id": "X05", "signal": "Module Onboarding, Form Tour", "category": "onboarding", "confidence": "high|med"},
    {"id": "X06", "signal": "Workflow", "category": "day_to_day", "confidence": "med"},
    {"id": "X07", "signal": "Notification", "category": "day_to_day", "confidence": "low"},
    {"id": "X08", "signal": "Print Format", "category": "day_to_day", "confidence": "med"},
    {"id": "X09", "signal": "Web Form", "category": "day_to_day", "confidence": "low"},
    {"id": "X10", "signal": "desk Page not matched by R09", "category": "day_to_day", "confidence": "low"},
]

ADMIN_RE = re.compile(r"(backfill|back_fill|repair|fix|migrat|import|validat|test|reset|rebuild|regenerat|cleanup|clean_up|purge|bulk|sync|recalc)", re.I)
SETTINGS_NAME_RE = re.compile(r"\b(settings?|profile|setup|configuration|preferences)\b", re.I)
CODELIST_NAME_RE = re.compile(r"\b(type|category|reason|code|class|mode|unit|rate|template|group)s?\b", re.I)
PERIOD_RE = re.compile(r"(from_date|to_date|start_date|end_date|period|fiscal|year|month|quarter|date_range|from_period|to_period)", re.I)
CONFIG_HEADER_RE = re.compile(r"\b(settings?|setup|configuration|config|masters?|code lists?|reference)\b", re.I)
DEADLINE_RE = re.compile(r"(due_date|deadline|expir|valid_(upto|till|to)|renew|end_date|filing|maturity)", re.I)
SIMPLE_TYPES = {"Data", "Link", "Select", "Check", "Small Text", "Int", "Float", "Percent", "Date", "Text", "Long Text",
                "Section Break", "Column Break", "Tab Break", "Currency", "Dynamic Link", "Read Only", "Code"}
LAYOUT = {"Section Break", "Column Break", "Tab Break", "HTML", "Heading", "Button", "Fold"}
ADMIN_ROLES = {"System Manager", "Administrator"}
R02_MAX_FIELDS = 25  # "few fields" threshold of rule R02
R03_MAX_FIELDS = 8   # code list size threshold of rule R03
MASTERS = {"Item", "Customer", "Supplier", "Address", "Contact", "Item Group", "Customer Group", "Supplier Group",
           "Item Tax Template", "Tax Category", "Company", "Employee", "Warehouse", "Account", "Cost Center",
           "Project", "Price List", "Brand", "UOM", "Territory", "Department", "Designation", "Bank Account"}
AUTO_EVENTS = {"validate", "before_validate", "before_save", "before_insert", "after_insert", "on_update",
               "before_submit", "on_submit", "before_cancel", "on_cancel", "on_update_after_submit"}
INSTALL_HOOKS = ("before_install", "after_install", "before_migrate", "after_migrate", "before_uninstall", "after_uninstall")
KIND_CODE = {"doctype": "DT", "child table": "CT", "report": "RP", "page": "PG", "workspace": "WS", "number card": "NC",
             "dashboard chart": "CH", "dashboard": "DB", "form section": "FS", "button": "BT", "whitelisted method": "WM",
             "install/migrate step": "IM", "CLI command": "CL", "background job": "BJ", "user flow": "UF",
             "print format": "PF", "web form": "WF", "custom block": "CB"}
FAMILY = {"doctype": "forms", "child table": "forms", "form section": "forms", "print format": "forms", "web form": "forms",
          "report": "reports", "dashboard": "insight", "dashboard chart": "insight", "number card": "insight",
          "custom block": "insight", "workspace": "workspace", "page": "pages"}


def scrub(name) -> str:
    return re.sub(r"[^a-z0-9]+", "-", str(name).lower()).strip("-")


def slug_route(name) -> str:
    return re.sub(r"\s+", "-", str(name).strip().lower())


class Ctx:
    """Everything the rules need, derived once from the discovery document."""

    def __init__(self, disc: dict, cfg: dict):
        self.d = disc
        cats = cfg.get("categories") or CATEGORIES
        self.categories = [c for c in CATEGORIES if c in cats] + [c for c in cats if c not in CATEGORIES]
        self.mapping = cfg.get("role_persona") or {}
        self.doctypes = {x["name"]: x for x in disc.get("doctypes", [])}
        self.touched = {x["name"]: x for x in disc.get("touched_doctypes", [])}
        self.parent_of = {}
        for dt in disc.get("doctypes", []):
            for f in dt.get("fields", []):
                if f.get("fieldtype") in ("Table", "Table MultiSelect") and f.get("options") in self.doctypes:
                    self.parent_of.setdefault(f["options"], dt["name"])
        self.reach = set()
        for t in disc.get("navigation_targets", []):
            self.reach.add((str(t["kind"]).lower(), t["name"]))
        self.config_targets, self.primary_targets = self._workspace_groups()

    def _workspace_groups(self):
        config, primary = set(), set()
        for w in self.d.get("workspaces", []):
            by_label = {s.get("label"): s for s in w.get("shortcuts", [])}
            in_cfg, order = False, []
            for b in w.get("content_blocks", []):
                if b["type"] == "header":
                    in_cfg = bool(CONFIG_HEADER_RE.search(b.get("ref", "")))
                elif b["type"] == "shortcut":
                    s = by_label.get(b.get("ref"))
                    if s:
                        key = (str(s.get("type", "")).lower(), s.get("link_to"))
                        (config if in_cfg else primary if len(order) < 3 else set()).add(key)
                        if not in_cfg:
                            order.append(key)
            in_cfg = False
            for x in w.get("links", []):
                if x.get("type") == "Card Break":
                    in_cfg = bool(CONFIG_HEADER_RE.search(x.get("label", "")))
                elif x.get("type") == "Link" and in_cfg:
                    config.add((str(x.get("link_type", "")).lower(), x.get("link_to")))
        return config, primary

    def cat(self, wanted: str) -> str:
        """Map a rule category onto the configured category set."""
        if wanted in self.categories:
            return wanted
        fallback = {"cycle_close": "insight", "onboarding": "configuration", "admin_tools": "configuration"}.get(wanted, "day_to_day")
        return fallback if fallback in self.categories else self.categories[0]

    def persona(self, perms) -> str:
        writers = [p["role"] for p in perms if p.get("write") or p.get("create") or p.get("submit")]
        ops = [r for r in writers if r not in ADMIN_ROLES]
        if ops:
            return self.mapping.get(ops[0], ops[0])
        if writers:
            return self.mapping.get("System Manager", "admin")
        if perms:
            return self.mapping.get(perms[0]["role"], perms[0]["role"])  # read-only role: the role is the persona
        return ""

    def reachable(self, kind: str, name: str) -> str:
        key = {"doctype": "doctype", "report": "report", "page": "page", "dashboard": "dashboard", "workspace": "workspace"}.get(kind)
        if kind == "child table":
            return "-"
        if key is None:
            return ""
        if key == "workspace":
            w = next((x for x in self.d.get("workspaces", []) if x["name"] == name), {})
            return "n" if w.get("is_hidden") else "y"
        return "y" if (key, name) in self.reach else "n"


class Rows:
    def __init__(self, ctx: Ctx):
        self.ctx, self.rows, self.seen = ctx, [], {}

    def add(self, *, kind, name, category, rule, conf, where, freq="", user="", also="", notes="", extra_note=""):
        ctx = self.ctx
        category = ctx.cat(category)
        also = ",".join(a for a in (ctx.cat(x) for x in also.split(",") if x) if a != category)
        base = "%s-%s" % (KIND_CODE.get(kind, "XX"), scrub(name))[:80]
        n = self.seen.get(base, 0) + 1
        self.seen[base] = n
        rid = base if n == 1 else "%s-%d" % (base, n)
        notes = "; ".join(x for x in (notes, extra_note) if x)
        self.rows.append({
            "id": rid, "category": category, "also_used_in": also, "name": name, "kind": kind, "status": "built",
            "primary_user": user, "frequency": freq, "where": where, "purpose": "", "why": "", "rule_id": rule,
            "confidence": conf, "reachable_from_workspace": ctx.reachable(kind, name),
            "lane": "%s-%s" % (category, FAMILY.get(kind, "tools")), "notes": notes})


def classify_doctype(ctx: Ctx, dt: dict):
    """Return (category, rule, confidence, frequency, also, notes) for one app-owned doctype."""
    name, nf = dt["name"], dt.get("field_count", 0)
    fields = [f for f in dt.get("fields", []) if f.get("fieldtype") not in LAYOUT]
    perms = dt.get("permissions", [])
    roles = {p["role"] for p in perms if p.get("role")}
    base = "%d fields" % nf
    if dt.get("istable"):
        parent = ctx.parent_of.get(name)
        if parent:
            c = classify_doctype(ctx, ctx.doctypes[parent])
            return c[0], c[1], c[2], c[3], c[4], "child of %s; %s" % (parent, c[5])
        return "day_to_day", "X00", "low", "per-document", "", "child table, parent not in app; " + base
    if dt.get("issingle"):
        return "configuration", "R01", "high", "yearly", "", "single doctype; " + base
    keyword = SETTINGS_NAME_RE.search(name) and not dt.get("is_submittable")
    if keyword and nf <= R02_MAX_FIELDS:
        company = any(f.get("fieldname") == "company" and f.get("unique") for f in fields) or "company" in str(dt.get("autoname", ""))
        return "onboarding", "R02", "med", "once", "configuration", "settings-like name, %s%s" % (base, ", one per company" if company else "")
    simple = all(f.get("fieldtype") in SIMPLE_TYPES for f in fields)
    if not dt.get("is_submittable") and nf <= R03_MAX_FIELDS and simple and (str(dt.get("autoname", "")).startswith("field:") or CODELIST_NAME_RE.search(name)):
        return "configuration", "R03", "high", "yearly", "", "code list, " + base
    if dt.get("is_submittable"):
        return "day_to_day", "R05", "high", "per-document", "", "submittable; " + base
    if roles and roles <= ADMIN_ROLES:
        return "admin_tools", "R10", "low", "on-event", "configuration", "only System Manager has permission; " + base
    if perms and not any(p.get("write") or p.get("create") for p in perms):
        return "configuration", "R10", "low", "yearly", "", "only read permissions; " + base
    return "day_to_day", "X00", "low", "per-document", "", "no rule matched, LLM decides; " + base


def build_rows(disc: dict, cfg: dict):
    ctx = Ctx(disc, cfg)
    R = Rows(ctx)
    for dt in disc.get("doctypes", []):
        cat, rule, conf, freq, also, note = classify_doctype(ctx, dt)
        child = bool(dt.get("istable"))
        key = ("doctype", dt["name"])
        extra = ""
        if key in ctx.config_targets and conf != "high":
            cat, rule, conf, extra = "configuration", "R12", "med", "listed under a Settings/Setup group of a workspace (was %s)" % cat
        elif key in ctx.config_targets:
            extra = "also listed under a Settings/Setup workspace group"
        elif key in ctx.primary_targets:
            freq = "daily" if freq in ("per-document", "") else freq
            extra = "one of the first 3 workspace shortcuts (R12)"
        R.add(kind="child table" if child else "doctype", name=dt["name"], category=cat, rule=rule, conf=conf,
              where="/app/%s; DocType %s" % (slug_route(dt["name"]), dt["name"]), freq=freq,
              user=ctx.persona(dt.get("permissions", [])), also=also, notes=note, extra_note=extra)
    # R13 + R04/R05: custom fields grouped per target doctype
    per_dt = {}
    for cf in disc.get("custom_fields", []):
        per_dt.setdefault(cf["dt"], []).append(cf["fieldname"])
    for t in disc.get("touched_doctypes", []):
        name = t["name"]
        fields = sorted(per_dt.get(name, []))
        via = ",".join(t.get("via", []))
        note = "%d custom field%s%s%s; via %s" % (len(fields), "" if len(fields) == 1 else "s", ": " if fields else "", ", ".join(fields[:12]) + (" ..." if len(fields) > 12 else ""), via)
        if t.get("issingle"):
            cat, rule, conf, freq, also = "configuration", "R01", "high", "yearly", ""
        elif t.get("is_submittable"):
            cat, rule, conf, freq, also = "day_to_day", "R05", "high", "per-document", ""
        elif name in MASTERS:
            cat, rule, conf, freq, also = "onboarding", "R04", "med", "on-event", "configuration"
        else:
            cat, rule, conf, freq, also = "day_to_day", "R13", "low", "per-document", ""
        R.add(kind="form section", name="%s form additions" % name, category=cat, rule=rule, conf=conf,
              where="/app/%s; core form %s" % (slug_route(name), name), freq=freq, also=also, notes=note)
    for rep in disc.get("reports", []):
        filters = rep.get("filters", [])
        period = [f for f in filters if PERIOD_RE.search(f)]
        scripted = rep.get("report_type") in ("Script Report", "Query Report")
        if scripted and period:
            cat, rule, conf, freq, note = "cycle_close", "R06", "med", "monthly/quarterly", "period filters: " + ",".join(period)
        else:
            cat, rule, conf, freq = "insight", "R07", "low", "daily"
            note = "no period filter" if scripted else "report type %s" % rep.get("report_type", "?")
        mapped = ctx.persona([{"role": r, "write": 0} for r in rep.get("roles", [])]) if rep.get("roles") else ""
        R.add(kind="report", name=rep["name"], category=cat, rule=rule, conf=conf,
              where="/app/query-report/%s; Report %s" % (rep["name"].replace(" ", "%20"), rep["name"]), freq=freq,
              user=mapped, notes="%s; %d filters; %s" % (rep.get("report_type", ""), len(filters), note))
    for nc in disc.get("number_cards", []):
        R.add(kind="number card", name=nc["name"], category="insight", rule="R08", conf="high", where="Number Card %s" % nc["name"],
              freq="daily", notes="type %s" % nc.get("type", ""))
    for ch in disc.get("dashboard_charts", []):
        R.add(kind="dashboard chart", name=ch["name"], category="insight", rule="R08", conf="high",
              where="Dashboard Chart %s" % ch["name"], freq="daily", notes="chart type %s" % ch.get("chart_type", ch.get("type", "")))
    for db in disc.get("dashboards", []):
        R.add(kind="dashboard", name=db["name"], category="insight", rule="R08", conf="high",
              where="/app/dashboard-view/%s; Dashboard %s" % (db["name"].replace(" ", "%20"), db["name"]), freq="daily",
              notes="%d charts, %d cards" % (len(db.get("charts", [])), len(db.get("cards", []))))
    for b in disc.get("custom_html_blocks", []):
        R.add(kind="custom block", name=b["name"], category="insight", rule="X03", conf="low", where="Custom HTML Block %s" % b["name"], freq="daily")
    for w in disc.get("workspaces", []):
        s = w["summary"]
        cat, conf = ("insight", "med") if s["has_insight"] else ("day_to_day", "low")
        R.add(kind="workspace", name=w["name"], category=cat, rule="X02", conf=conf, where="/app/%s; Workspace %s" % (slug_route(w["name"]), w["name"]),
              freq="daily", notes="%d shortcuts, %d links, %d cards, %d charts" % (s["shortcut_count"], s["link_count"], s["number_card_count"], s["chart_count"]))
    for p in disc.get("pages", []):
        if ADMIN_RE.search(p["name"]):
            R.add(kind="page", name=p["name"], category="admin_tools", rule="R09", conf="high", where="/app/%s; Page %s" % (p["name"], p["name"]), freq="on-event")
        else:
            R.add(kind="page", name=p["name"], category="day_to_day", rule="X10", conf="low", where="/app/%s; Page %s" % (p["name"], p["name"]))
    for w in disc.get("web_forms", []):
        R.add(kind="web form", name=w["name"], category="day_to_day", rule="X09", conf="low", where="/%s; Web Form %s" % (w.get("route", w["name"]), w["name"]))
    for pf in disc.get("print_formats", []):
        R.add(kind="print format", name=pf["name"], category="day_to_day", rule="X08", conf="med", where="Print Format %s" % pf["name"],
              freq="per-document", notes="for %s" % pf.get("doc_type", ""))
    for mo in disc.get("module_onboardings", []):
        R.add(kind="user flow", name="Onboarding: %s" % mo["name"], category="onboarding", rule="X05", conf="high",
              where="Module Onboarding %s" % mo["name"], freq="once", notes="%d steps" % len(mo.get("steps", [])))
    for ft in disc.get("form_tours", []):
        R.add(kind="user flow", name="Tour: %s" % ft["name"], category="onboarding", rule="X05", conf="med",
              where="Form Tour %s" % ft["name"], freq="once", notes="%d steps" % ft.get("step_count", 0))
    for wf in disc.get("workflows", []):
        R.add(kind="user flow", name="Workflow: %s" % wf["name"], category="day_to_day", rule="X06", conf="med",
              where="Workflow %s" % wf["name"], freq="per-document", notes="on %s; %d states" % (wf.get("document_type", ""), len(wf.get("states", []))))
    for n in disc.get("notifications", []):
        R.add(kind="user flow", name="Notification: %s" % n["name"], category="day_to_day", rule="X07", conf="low",
              where="Notification %s" % n["name"], freq="never (automatic)", notes="on %s" % n.get("document_type", ""))
    # buttons (form JS and client scripts)
    sub = {n for n, d in ctx.doctypes.items() if d.get("is_submittable")} | {n for n, t in ctx.touched.items() if t.get("is_submittable")}
    buttons = [(b["label"], b.get("doctype", ""), b["file"] + ":" + str(b["line"])) for b in disc.get("form_buttons", [])]
    for cs in disc.get("client_scripts", []):
        buttons += [(lbl, cs.get("dt", ""), "Client Script " + cs["name"]) for lbl in cs.get("buttons", [])]
    grouped: dict = {}
    for label, dt, src in sorted(set(buttons)):
        nm = "%s (on %s)" % (label, dt) if dt else label
        where = "%s; button in %s" % (("/app/" + slug_route(dt)) if dt else "form", src)
        if ADMIN_RE.search(label):
            R.add(kind="button", name=nm, category="admin_tools", rule="R09", conf="high", where=where, freq="on-event")
        else:
            grouped.setdefault(dt, []).append((label, src))
    # ordinary buttons belong to their form: one row per doctype instead of one row per button
    for dt, items in sorted(grouped.items()):
        labels = sorted({lbl for lbl, _ in items})
        nm = "Buttons on %s" % (dt or "forms")
        where = "%s; buttons in %s" % (("/app/" + slug_route(dt)) if dt else "form", ", ".join(sorted({src for _, src in items})[:3]))
        if dt in sub:
            R.add(kind="button", name=nm, category="day_to_day", rule="R05", conf="med", where=where, freq="per-document", notes="%d buttons: %s" % (len(labels), "; ".join(labels)))
        else:
            R.add(kind="button", name=nm, category="day_to_day", rule="X00", conf="low", where=where, freq="per-document", notes="%d buttons: %s" % (len(labels), "; ".join(labels)))
    for w in disc.get("whitelisted_methods", []):
        if ADMIN_RE.search(w["name"]):
            R.add(kind="whitelisted method", name=w["path"], category="admin_tools", rule="R09", conf="high",
                  where="%s:%d" % (w["file"], w["line"]), freq="on-event")
    if disc.get("patches"):
        R.add(kind="install/migrate step", name="Patches (%d)" % len(disc["patches"]), category="admin_tools", rule="R09", conf="high",
              where="patches.txt", freq="on-event")
    for app, hooks in sorted(disc.get("hooks", {}).items()):
        for key in INSTALL_HOOKS:
            if hooks.get(key):
                R.add(kind="install/migrate step", name="%s: %s" % (app, key), category="admin_tools", rule="R09", conf="high",
                      where="hooks.py %s" % key, freq="on-event")
        for dt, events in sorted((hooks.get("doc_events") or {}).items()) if isinstance(hooks.get("doc_events"), dict) else []:
            if dt == "*" or not isinstance(events, dict):
                continue
            for ev, handlers in sorted(events.items()):
                if ev in AUTO_EVENTS:
                    hs = [handlers] if isinstance(handlers, str) else handlers if isinstance(handlers, list) else []
                    R.add(kind="user flow", name="%s: %s checks" % (dt, ev), category="day_to_day", rule="R11", conf="med",
                          where="hooks.py doc_events %s.%s" % (dt, ev), freq="never (automatic)",
                          notes="%d handlers: %s" % (len(hs), ", ".join(str(h).split(".")[-1] for h in hs)))
        sched = hooks.get("scheduler_events")
        if isinstance(sched, dict):
            for key, jobs in sorted(sched.items()):
                R.add(kind="background job", name="%s scheduler: %s" % (app, key), category="admin_tools", rule="X01", conf="low",
                      where="hooks.py scheduler_events %s" % key, freq="never (automatic)", notes="%d jobs" % (len(jobs) if isinstance(jobs, (list, dict)) else 1))
    for c in disc.get("commands", []):
        R.add(kind="CLI command", name="bench %s" % c["name"], category="admin_tools", rule="R09", conf="high", where=c["file"], freq="on-event")
    order = {c: i for i, c in enumerate(ctx.categories)}
    R.rows.sort(key=lambda r: (order.get(r["category"], 99), r["lane"], r["name"].lower(), r["id"]))
    return R.rows, ctx


def build_gaps(disc: dict, rows: list, ctx: Ctx) -> list:
    gaps = []

    def gap(taxonomy, summary, evidence, rule="", scope=""):
        gaps.append({"taxonomy": taxonomy, "scope": scope, "summary": summary, "evidence": sorted(evidence), "rule_id": rule})

    ws = disc.get("workspaces", [])
    if not ws:
        gap("workspace-not-a-hub", "The app ships no workspace: users find screens only through module menus and search.", [], "X02", "app")
    flat = sorted(w["name"] for w in ws if not w["summary"]["has_insight"])
    if flat:
        gap("workspace-not-a-hub", "Workspaces hold shortcuts only, no number cards, charts or custom blocks (no counts, due dates or health).", flat, "X02", "workspace")
    sched = [h.get("scheduler_events") for h in disc.get("hooks", {}).values()]
    has_sched = any(isinstance(s, dict) and s for s in sched)
    deadline = sorted("%s.%s" % (d["name"], f["fieldname"]) for d in disc.get("doctypes", []) for f in d.get("fields", []) if DEADLINE_RE.search(f.get("fieldname", "")) and f.get("fieldtype") in ("Date", "Datetime"))
    if not has_sched and deadline:
        gap("no-reminders-or-jobs", "Deadline-like date fields exist but the app declares no scheduler_events: nothing reminds users.", deadline, "R14", "app")
    cats = {r["category"] for r in rows}
    if not disc.get("module_onboardings") and not disc.get("form_tours") and "onboarding" in cats:
        gap("onboarding-without-checklist", "Onboarding screens exist but no Module Onboarding or Form Tour guides the user through them.",
            [r["name"] for r in rows if r["category"] == "onboarding" and r["kind"] in ("doctype", "form section")], "X05", "app")
    insight = [r for r in rows if r["category"] == "insight" and r["kind"] in ("number card", "dashboard chart", "dashboard", "report")]
    if "insight" in ctx.categories and not [r for r in insight if r["kind"] != "report"]:
        gap("insight-empty", "No number card, chart or dashboard: nothing summarises the state of the data.", [], "R08", "app")
    unreachable = sorted(r["name"] for r in rows if r["reachable_from_workspace"] == "n" and r["kind"] in ("doctype", "report", "page", "dashboard"))
    if unreachable:
        gap("unreachable-surfaces", "These screens are not linked from any workspace, sidebar or dock.", unreachable, "R12", "surface")
    fv = str(disc.get("frappe_version") or "")
    if fv.startswith("16") and not (disc.get("sidebars") or disc.get("docks")):
        gap("navigation-scaffold-missing", "The app ships no Sidebar or Dock files for Frappe v16 (computed default sidebar only).", [], "X02", "app")
    gaps.sort(key=lambda g: (g["taxonomy"], g["scope"]))
    for i, g in enumerate(gaps, 1):
        g["id"] = "G-%02d" % i
    return gaps


def write_csv(path, rows):
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=COLUMNS, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0], formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__.split("\n\n", 1)[1])
    ap.add_argument("--discovery", help="discovery.<ver>.json from discover.py")
    ap.add_argument("--out", help="CSV to write, e.g. map/screen_map.csv")
    ap.add_argument("--gaps", help="gaps JSON to write (default: gaps.json next to --out)")
    ap.add_argument("--resolved", help="fbux.resolved.json: categories, role_persona; also gives the default --discovery and --out under its root")
    ap.add_argument("--version", default="v16", help="bench key used for the default --discovery name (default v16)")
    ap.add_argument("--list-rules", action="store_true", help="print the rule table as JSON and exit")
    ap.add_argument("--dry-run", action="store_true", help="compute and print the summary, write nothing")
    a = ap.parse_args(argv)
    if a.list_rules:
        sys.stdout.write(json.dumps(RULES, sort_keys=True, indent=1) + "\n")
        return 0
    try:
        cfg = json.loads(Path(a.resolved).read_text(encoding="utf-8")) if a.resolved else {}
        if cfg.get("root"):
            a.discovery = a.discovery or str(Path(cfg["root"]) / "discovery" / ("discovery.%s.json" % a.version))
            a.out = a.out or str(Path(cfg["root"]) / "map" / "screen_map.csv")
        if not a.discovery or not a.out:
            ap.error("--discovery and --out are required (or give --resolved, which supplies both under its root)")
        disc = json.loads(Path(a.discovery).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        sys.stderr.write("cannot read input: %s\n" % exc)
        return 2
    rows, ctx = build_rows(disc, cfg)
    gaps = build_gaps(disc, rows, ctx)
    if not a.dry_run:
        write_csv(a.out, rows)
        gp = Path(a.gaps) if a.gaps else Path(a.out).with_name("gaps.json")
        gp.write_text(json.dumps(gaps, sort_keys=True, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    by_cat, by_conf, by_lane = {}, {}, {}
    for r in rows:
        if r["confidence"] != "high":
            by_lane[r["lane"]] = by_lane.get(r["lane"], 0) + 1
        by_cat[r["category"]] = by_cat.get(r["category"], 0) + 1
        by_conf[r["confidence"]] = by_conf.get(r["confidence"], 0) + 1
    sys.stdout.write(json.dumps({"cmd": "triage", "ok": True, "rows": len(rows), "gaps": len(gaps), "by_category": dict(sorted(by_cat.items())),
                                 "by_confidence": dict(sorted(by_conf.items())), "needs_llm": sum(1 for r in rows if r["confidence"] != "high"),
                                 "needs_llm_by_lane": dict(sorted(by_lane.items())),
                                 "out": a.out}, sort_keys=True) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
