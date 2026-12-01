#!/usr/bin/env python3
"""Discover what a Frappe app contains and write it as one deterministic JSON file.

Sub-commands
  live     Run inside a bench (read-only, nothing is installed into the bench). The script
           pipes a generated payload to `bench --site SITE console` and reads the JSON back.
           Result: doctypes with fields and permissions, custom fields, property setters,
           reports, workspaces (with parsed content blocks), sidebars, docks, desktop icons,
           number cards, charts, dashboards, custom HTML blocks, onboarding, form tours,
           client scripts, workflows, roles, pages, web forms, hooks, patches, whitelisted
           methods, form buttons, CLI commands.
  offline  Parse the app source tree (JSON, hooks.py, patches.txt, fixtures) without a bench.
           Same output shape as `live`, with less data (no DB-only customisations).
  fields   Turn a discovery file into fields.csv: one row per field of every app doctype plus
           every custom field (the field inventory the capture step checks against).
  probe    Grep a bench's Frappe source (no database) and write capabilities.json: which
           v16 mechanisms exist (Sidebar, Dock, Custom HTML Block, Stepper, Lucide sprite,
           tokens ...), each with a file:line as evidence.

Conventions
  * Output is deterministic: sorted keys, sorted lists, no timestamps, falsy values omitted
    (an absent key means 0, empty or false).
  * One JSON summary line on stdout. Exit 0 ok, 1 runtime failure (bench error, gate), 2 usage.
  * Personal data is dropped: the hooks keys app_email, app_publisher, app_description,
    app_logo_url, app_license are never written.

Examples
  discover.py live --resolved fbux.resolved.json --version v16
  discover.py live --bench /srv/bench16 --site a16.localhost --user frappe --apps acme_rent \\
      --out discovery/discovery.v16.json
  discover.py offline --repo ~/src/acme_rent --app acme_rent --out discovery.offline.json
  discover.py fields --discovery discovery/discovery.v16.json --out discovery/fields.v16.csv
  discover.py probe --bench /srv/bench16 --out discovery/capabilities.json
"""
from __future__ import annotations

import argparse
import ast
import base64
import json
import os
import re
import shlex
import subprocess
import sys
import zlib
from pathlib import Path

SCHEMA = "fbux.discovery/1"
CAPS_SCHEMA = "fbux.capabilities/1"
BEGIN, END, ERR = "FBUX_JSON_BEGIN", "FBUX_JSON_END", "FBUX_ERROR"

# Hooks keys that carry personal or marketing data: never written.
HOOK_DROP = {"app_email", "app_publisher", "app_description", "app_logo_url", "app_license"}
SKIP_DIRS = {"node_modules", "__pycache__", "dist", ".git", "tests", "test", "locale", "patches"}

# --------------------------------------------------------------------------- field lists
FIELD_KEYS = (
    "fieldname", "label", "fieldtype", "options", "reqd", "read_only", "hidden", "depends_on",
    "mandatory_depends_on", "read_only_depends_on", "default", "in_list_view", "in_standard_filter",
    "in_global_search", "permlevel", "is_custom_field", "insert_after", "fetch_from", "unique",
    "search_index", "allow_on_submit", "collapsible", "set_only_once", "no_copy", "description",
    "fetch_if_empty", "length", "precision", "non_negative", "translatable", "module",
)
PERM_KEYS = ("role", "permlevel", "read", "write", "create", "delete", "submit", "cancel", "amend",
             "report", "export", "import", "share", "print", "email", "select", "if_owner")
DOCTYPE_KEYS = (
    "module", "custom", "issingle", "istable", "is_submittable", "is_tree", "is_virtual",
    "editable_grid", "autoname", "naming_rule", "title_field", "image_field", "sort_field",
    "sort_order", "search_fields", "track_changes", "track_seen", "track_views", "allow_import",
    "allow_rename", "allow_copy", "quick_entry", "has_web_view", "is_published_field", "description",
    "document_type", "default_view", "show_preview_popup", "queue_in_background",
)
LAYOUT_TYPES = {"Section Break", "Column Break", "Tab Break", "HTML", "Heading", "Button", "Fold"}


def pick(d, keys, always=()):
    """Copy only truthy values of `keys` (plus `always` keys even when empty)."""
    out = {}
    for k in keys:
        v = d.get(k)
        if k in always or v not in (None, "", 0, False, [], {}):
            out[k] = v if v is not None else ""
    return out


def scrub(name: str) -> str:
    return re.sub(r"[\s\-]+", "_", str(name).strip().lower())


def strip_html(text) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", str(text or ""))).strip()


def jsonable(obj):
    """Convert frappe _dict, datetime, Decimal, set ... to plain JSON types."""
    if isinstance(obj, dict):
        return {str(k): jsonable(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple, set)):
        return [jsonable(v) for v in obj]
    if obj is None or isinstance(obj, (bool, int, float, str)):
        return obj
    return str(obj)


# --------------------------------------------------------------------------- python literals
def lit(node):
    """Best-effort literal evaluation: `_("x")` -> "x", anything dynamic -> "<expr: source>"."""
    if isinstance(node, ast.Constant):
        return node.value
    if isinstance(node, ast.Dict):
        out = {}
        for k, v in zip(node.keys, node.values, strict=True):
            key = lit(k) if k is not None else "**"
            out[key if isinstance(key, (str, int, float, bool)) or key is None else str(key)] = lit(v)
        return out
    if isinstance(node, (ast.List, ast.Tuple, ast.Set)):
        return [lit(e) for e in node.elts]
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub) and isinstance(node.operand, ast.Constant):
        return -node.operand.value
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in ("_", "__") and node.args:
        return lit(node.args[0])
    try:
        return "<expr: %s>" % ast.unparse(node)
    except Exception:  # pragma: no cover - ast.unparse is total on valid trees
        return "<expr>"


def parse_hooks(path: Path) -> dict:
    """Module-level assignments of hooks.py as JSON-safe data (no import, no execution)."""
    try:
        tree = ast.parse(path.read_text(encoding="utf-8"))
    except (OSError, SyntaxError, UnicodeDecodeError):
        return {}
    hooks = {}
    for node in tree.body:
        if isinstance(node, ast.Assign):
            targets = [t.id for t in node.targets if isinstance(t, ast.Name)]
            for t in targets:
                if t not in HOOK_DROP and not t.startswith("_"):
                    hooks[t] = lit(node.value)
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name) and node.value is not None:
            if node.target.id not in HOOK_DROP and not node.target.id.startswith("_"):
                hooks[node.target.id] = lit(node.value)
    return hooks


def code_custom_fields(pkg: Path) -> list:
    """Custom fields declared as dict literals in python files, e.g. create_custom_fields({...})."""
    found = []
    for path in iter_files(pkg, ".py"):
        try:
            tree = ast.parse(path.read_text(encoding="utf-8"))
        except (OSError, SyntaxError, UnicodeDecodeError):
            continue
        rel = path.relative_to(pkg).as_posix()
        for node in ast.walk(tree):
            if not isinstance(node, ast.Dict):
                continue
            for k, v in zip(node.keys, node.values, strict=True):
                if k is None or not isinstance(v, (ast.List, ast.Tuple)):
                    continue
                items = [e for e in v.elts if isinstance(e, ast.Dict)]
                if not items or len(items) != len(v.elts):
                    continue
                dts = lit(k)
                dts = [dts] if isinstance(dts, str) else [d for d in dts if isinstance(d, str)] if isinstance(dts, list) else []
                for dt in dts:
                    if dt.startswith("<expr") or not dt[:1].isupper():
                        continue  # DocType names start with a capital; `fields`, `properties` are plain dict keys
                    for item in items:
                        d = lit(item)
                        if isinstance(d, dict) and isinstance(d.get("fieldname"), str):
                            row = pick(d, FIELD_KEYS, always=("fieldname", "fieldtype"))
                            row.update({"dt": dt, "source": "code:" + rel})
                            found.append(row)
    return found


# --------------------------------------------------------------------------- source scan
def iter_files(root: Path, suffix: str):
    """Sorted file walk skipping vendored and generated folders."""
    if not root.is_dir():
        return
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS and not d.startswith("."))
        for fn in sorted(filenames):
            if fn.endswith(suffix) and not fn.endswith(".min.js"):
                yield Path(dirpath) / fn


def _decorator_name(dec) -> str:
    target = dec.func if isinstance(dec, ast.Call) else dec
    if isinstance(target, ast.Attribute):
        return target.attr
    if isinstance(target, ast.Name):
        return target.id
    return ""


def scan_whitelisted(pkg: Path, app: str) -> list:
    out = []
    for path in iter_files(pkg, ".py"):
        try:
            tree = ast.parse(path.read_text(encoding="utf-8"))
        except (OSError, SyntaxError, UnicodeDecodeError):
            continue
        rel = path.relative_to(pkg)
        dotted = ".".join([app] + list(rel.with_suffix("").parts))
        if dotted.endswith(".__init__"):
            dotted = dotted[: -len(".__init__")]
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                for dec in node.decorator_list:
                    if _decorator_name(dec) == "whitelist":
                        row = {"name": node.name, "path": dotted + "." + node.name, "file": rel.as_posix(), "line": node.lineno}
                        if isinstance(dec, ast.Call):
                            for kw in dec.keywords:
                                if kw.arg == "allow_guest" and isinstance(kw.value, ast.Constant) and kw.value.value:
                                    row["allow_guest"] = 1
                        out.append(row)
                        break
    return sorted(out, key=lambda r: (r["path"], r["line"]))


BUTTON_RE = re.compile(r"""add_custom_button\(\s*(?:__\(\s*)?(["'`])(.+?)\1""")
FORM_ON_RE = re.compile(r"""frappe\.ui\.form\.on\(\s*(["'`])(.+?)\1""")
INTRO_RE = re.compile(r"""\b(set_intro|dashboard\.add_comment|frappe\.ui\.alert)\b""")
FILTER_RE = re.compile(r"""fieldname\s*:\s*(["'])([A-Za-z0-9_]+)\1""")


def scan_js(pkg: Path) -> dict:
    buttons, forms, banners = [], [], []
    for path in iter_files(pkg, ".js"):
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        rel = path.relative_to(pkg).as_posix()
        for m in BUTTON_RE.finditer(text):
            buttons.append({"label": m.group(2), "file": rel, "line": text.count("\n", 0, m.start()) + 1})
        for m in FORM_ON_RE.finditer(text):
            forms.append({"doctype": m.group(2), "file": rel, "line": text.count("\n", 0, m.start()) + 1})
        for m in INTRO_RE.finditer(text):
            banners.append({"api": m.group(1), "file": rel, "line": text.count("\n", 0, m.start()) + 1})
    key = lambda r: (r["file"], r["line"])  # noqa: E731
    return {"buttons": sorted(buttons, key=key), "form_scripts": sorted(forms, key=key), "banners": sorted(banners, key=key)}


def scan_commands(pkg: Path) -> list:
    out = []
    for path in iter_files(pkg / "commands", ".py"):
        text = path.read_text(encoding="utf-8", errors="replace")
        for m in re.finditer(r"@click\.command\(([^)]*)\)\s*(?:@[^\n]+\n\s*)*def\s+(\w+)", text):
            named = re.search(r"""["']([\w\-]+)["']""", m.group(1))
            out.append({"name": named.group(1) if named else m.group(2).replace("_", "-"),
                        "file": path.relative_to(pkg).as_posix()})
    return sorted(out, key=lambda r: (r["name"], r["file"]))


def read_lines(path: Path) -> list:
    try:
        return [ln.strip() for ln in path.read_text(encoding="utf-8").splitlines()]
    except (OSError, UnicodeDecodeError):
        return []


def scan_patches(pkg: Path) -> list:
    out, section = [], ""
    for ln in read_lines(pkg / "patches.txt"):
        if not ln or ln.startswith("#"):
            continue
        if ln.startswith("["):
            section = ln.strip("[]")
        else:
            out.append({"section": section, "patch": ln.split("#")[0].strip()})
    return out


def report_filters(pkg: Path, module: str, report: str) -> list:
    path = pkg / scrub(module) / "report" / scrub(report) / (scrub(report) + ".js")
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return []
    block = text
    m = re.search(r"filters\s*:\s*\[", text)
    if m:
        block = text[m.start():]
    seen = []
    for f in FILTER_RE.finditer(block):
        if f.group(2) not in seen:
            seen.append(f.group(2))
    return seen


def resolve_pkg(repo: Path, app: str) -> Path:
    for cand in (repo / app, repo):
        if (cand / "hooks.py").is_file():
            return cand
    raise FileNotFoundError("hooks.py not found under %s or %s/%s" % (repo, repo, app))


def scan_app_dir(pkg: Path, app: str) -> dict:
    js = scan_js(pkg)
    www = sorted(p.relative_to(pkg).as_posix() for p in (pkg / "www").rglob("*") if p.is_file()) if (pkg / "www").is_dir() else []
    return {
        "hooks": parse_hooks(pkg / "hooks.py"),
        "modules": [m for m in read_lines(pkg / "modules.txt") if m],
        "patches": scan_patches(pkg),
        "whitelisted": scan_whitelisted(pkg, app),
        "js": js,
        "www": www,
        "commands": scan_commands(pkg),
    }


# --------------------------------------------------------------------------- normalisers
def parse_content(content) -> list:
    if isinstance(content, str):
        try:
            blocks = json.loads(content) if content.strip() else []
        except ValueError:
            return [{"type": "invalid_json"}]
    else:
        blocks = content or []
    names = {"shortcut": "shortcut_name", "number_card": "number_card_name", "chart": "chart_name",
             "card": "card_name", "custom_block": "custom_block_name", "quick_list": "quick_list_name",
             "onboarding": "onboarding_name"}
    out = []
    for b in blocks:
        if not isinstance(b, dict):
            continue
        data = b.get("data") or {}
        t = b.get("type", "")
        entry = {"type": t}
        if t in ("header", "paragraph"):
            ref = strip_html(data.get("text"))
        else:
            ref = data.get(names.get(t, ""), "") if t in names else ""
        if ref:
            entry["ref"] = ref
        if data.get("col"):
            entry["col"] = data["col"]
        out.append(entry)
    return out


def norm_doctype(d: dict, app: str) -> dict:
    out = {"name": d["name"], "app": app}
    out.update(pick(d, DOCTYPE_KEYS))
    fields = [pick(f, FIELD_KEYS, always=("fieldname", "fieldtype")) for f in d.get("fields") or []]
    out["fields"] = fields
    out["field_count"] = sum(1 for f in fields if f.get("fieldtype") not in LAYOUT_TYPES)
    out["permissions"] = [pick(p, PERM_KEYS, always=("role",)) for p in d.get("permissions") or []]
    links = [pick(x, ("link_doctype", "link_fieldname", "group", "parent_doctype", "table_fieldname", "is_child_table"))
             for x in d.get("links") or []]
    if links:
        out["connections"] = links
    actions = [pick(x, ("label", "action_type", "action", "group", "hidden")) for x in d.get("actions") or []]
    if actions:
        out["actions"] = actions
    return out


def norm_workspace(d: dict, app: str) -> dict:
    out = {"name": d["name"], "app": app}
    out.update(pick(d, ("title", "label", "module", "public", "is_hidden", "parent_page", "icon", "for_user",
                        "sequence_id", "type", "link_type", "link_to", "external_link", "standard",
                        "indicator_color", "module_onboarding", "hide_custom")))
    out["roles"] = sorted(r.get("role") for r in d.get("roles") or [] if r.get("role"))
    blocks = parse_content(d.get("content"))
    out["content_blocks"] = blocks
    out["shortcuts"] = [pick(s, ("label", "type", "link_to", "doc_view", "color", "format", "stats_filter", "icon", "kanban_board"))
                        for s in d.get("shortcuts") or []]
    out["links"] = [pick(x, ("type", "label", "link_type", "link_to", "onboard", "only_for", "hidden", "is_query_report", "dependencies"))
                    for x in d.get("links") or []]
    out["number_cards"] = [pick(x, ("label", "number_card_name")) for x in d.get("number_cards") or []]
    out["charts"] = [pick(x, ("label", "chart_name")) for x in d.get("charts") or []]
    out["quick_lists"] = [pick(x, ("label", "document_type", "quick_list_filter")) for x in d.get("quick_lists") or []]
    out["custom_blocks"] = [pick(x, ("label", "custom_block_name")) for x in d.get("custom_blocks") or []]
    types = {}
    for b in blocks:
        types[b["type"]] = types.get(b["type"], 0) + 1
    out["summary"] = {
        "block_types": dict(sorted(types.items())),
        "shortcut_count": len(out["shortcuts"]),
        "link_count": sum(1 for x in out["links"] if x.get("type") == "Link"),
        "card_break_count": sum(1 for x in out["links"] if x.get("type") == "Card Break"),
        "number_card_count": len(out["number_cards"]),
        "chart_count": len(out["charts"]),
        "custom_block_count": len(out["custom_blocks"]),
        "has_insight": bool(out["number_cards"] or out["charts"] or out["custom_blocks"]),
    }
    return out


ITEM_KEYS = ("type", "label", "link_type", "link_to", "route", "url", "icon", "indent", "child", "collapsible",
             "keep_closed", "hidden", "filters", "route_options", "navigate_to_tab", "open_in_new_tab",
             "is_default_module", "show_arrow")


def norm_sidebar(d: dict, app: str) -> dict:
    out = {"name": d["name"]}
    out.update(pick(d, ("title", "module", "app", "header_icon", "standard", "for_user")))
    out.setdefault("app", app)
    out["items"] = [pick(i, ITEM_KEYS) for i in d.get("items") or []]
    return out


def norm_dock(d: dict) -> dict:
    out = {"name": d["name"]}
    out.update(pick(d, ("app", "user", "standard", "mount_on")))
    out["items"] = [pick(i, ("link_type", "link_to", "url", "icon", "title", "hidden")) for i in d.get("items") or []]
    return out


def norm_generic(d: dict, keys: tuple, extra=None) -> dict:
    out = {"name": d["name"]}
    out.update(pick(d, keys))
    if extra:
        out.update(extra)
    return out


def sorted_by(rows: list, *keys) -> list:
    return sorted(rows, key=lambda r: tuple(str(r.get(k, "")) for k in keys))


def _button_script_labels(script: str) -> list:
    return sorted({m.group(2) for m in BUTTON_RE.finditer(script or "")})


# --------------------------------------------------------------------------- assemble
KIND_KEYS = {
    "Report": ("ref_doctype", "report_type", "module", "is_standard", "disabled", "add_total_row", "prepared_report", "letter_head"),
    "Page": ("title", "module", "standard", "icon", "system_page"),
    "Number Card": ("label", "type", "document_type", "function", "aggregate_function_based_on", "report_name",
                    "report_function", "method", "is_standard", "is_public", "module", "filters_json",
                    "dynamic_filters_json", "show_percentage_stats", "stats_time_interval", "parent_document_type"),
    "Dashboard Chart": ("chart_name", "chart_type", "type", "source", "document_type", "based_on", "value_based_on",
                        "report_name", "timeseries", "timespan", "time_interval", "group_by_based_on", "is_standard",
                        "is_public", "module", "filters_json", "use_report_chart"),
    "Dashboard": ("module", "is_standard", "dashboard_name"),
    "Web Form": ("title", "doc_type", "module", "route", "published", "login_required", "is_standard", "allow_edit",
                 "allow_multiple", "show_list", "apply_document_permissions"),
    "Module Onboarding": ("title", "module", "is_complete"),
    "Form Tour": ("title", "reference_doctype", "module", "is_standard", "ui_tour", "page_route", "workspace_name",
                  "report_name", "list_name", "view_name", "dashboard_name", "page_name", "new_document_form"),
    "Print Format": ("doc_type", "module", "standard", "print_format_type", "disabled", "custom_format", "default_print_language"),
    "Notification": ("document_type", "event", "channel", "enabled", "module", "subject", "condition"),
    "Server Script": ("script_type", "reference_doctype", "doctype_event", "event_frequency", "api_method", "disabled", "module"),
    "Property Setter": ("doc_type", "field_name", "property", "value", "property_type", "module", "doctype_or_field"),
    "Workflow": ("document_type", "is_active", "workflow_state_field", "override_status"),
    "Role": ("desk_access", "disabled", "is_custom", "home_page", "restrict_to_domain"),
    "Desktop Icon": ("label", "app", "link_type", "link_to", "link", "parent_icon", "icon", "icon_type", "hidden", "sidebar", "standard", "bg_color"),
}


def assemble(raw: dict, *, apps: list, scans: dict, modules: list, mode: str, frappe_version, touched_meta: dict) -> dict:
    """Turn raw per-DocType row lists into the final discovery document.

    raw: {"DocType": [dict...], "Report": [...], ...} (child tables inside each dict)
    scans: {app: scan_app_dir(...)}
    """
    app_of_module = {}
    for app in apps:
        for m in scans.get(app, {}).get("modules", []):
            app_of_module.setdefault(m, app)
    default_app = apps[0] if apps else ""

    def app_for(d):
        return d.get("app") or app_of_module.get(d.get("module", ""), default_app)

    doctypes = sorted((norm_doctype(d, app_for(d)) for d in raw.get("DocType", [])), key=lambda r: r["name"])
    dt_names = {d["name"] for d in doctypes}
    dt_by_scrub = {scrub(n): n for n in dt_names}

    reports = []
    for d in raw.get("Report", []):
        row = norm_generic(d, KIND_KEYS["Report"], {"app": app_for(d)})
        row["roles"] = sorted(r.get("role") for r in d.get("roles") or [] if r.get("role"))
        pkg = scans.get(row["app"], {}).get("_pkg")
        row["filters"] = report_filters(Path(pkg), d.get("module", ""), d["name"]) if pkg else d.get("_filters", [])
        reports.append(row)

    pages = []
    for d in raw.get("Page", []):
        row = norm_generic(d, KIND_KEYS["Page"], {"app": app_for(d)})
        row["roles"] = sorted(r.get("role") for r in d.get("roles") or [] if r.get("role"))
        pages.append(row)

    workspaces = sorted((norm_workspace(d, app_for(d)) for d in raw.get("Workspace", [])), key=lambda r: r["name"])
    sidebars = sorted((norm_sidebar(d, app_for(d)) for d in raw.get("Sidebar", [])), key=lambda r: r["name"])
    ws_sidebars = sorted((norm_sidebar(d, app_for(d)) for d in raw.get("Workspace Sidebar", [])), key=lambda r: r["name"])
    docks = sorted((norm_dock(d) for d in raw.get("Dock", [])), key=lambda r: r["name"])
    icons = [norm_generic(d, KIND_KEYS["Desktop Icon"]) for d in raw.get("Desktop Icon", [])]

    cards = [norm_generic(d, KIND_KEYS["Number Card"], {"app": app_for(d)}) for d in raw.get("Number Card", [])]
    charts = [norm_generic(d, KIND_KEYS["Dashboard Chart"], {"app": app_for(d)}) for d in raw.get("Dashboard Chart", [])]
    dashboards = []
    for d in raw.get("Dashboard", []):
        row = norm_generic(d, KIND_KEYS["Dashboard"], {"app": app_for(d)})
        row["charts"] = sorted(c.get("chart") for c in d.get("charts") or [] if c.get("chart"))
        row["cards"] = sorted(c.get("card") for c in d.get("cards") or [] if c.get("card"))
        dashboards.append(row)
    blocks = []
    for d in raw.get("Custom HTML Block", []):
        row = norm_generic(d, ("private",))
        row["roles"] = sorted(r.get("role") for r in d.get("roles") or [] if r.get("role"))
        row.update({"html_bytes": len(d.get("html") or ""), "script_bytes": len(d.get("script") or ""),
                    "style_bytes": len(d.get("style") or "")})
        blocks.append(row)
    onboarding = []
    for d in raw.get("Module Onboarding", []):
        row = norm_generic(d, KIND_KEYS["Module Onboarding"], {"app": app_for(d)})
        row["steps"] = [pick(s, ("step", "title", "action", "reference_document", "path", "is_mandatory", "is_skipped"))
                        for s in d.get("steps") or []]
        onboarding.append(row)
    tours = []
    for d in raw.get("Form Tour", []):
        row = norm_generic(d, KIND_KEYS["Form Tour"], {"app": app_for(d)})
        row["step_count"] = len(d.get("steps") or [])
        row["step_titles"] = [s.get("title", "") for s in d.get("steps") or []]
        tours.append(row)
    web_forms = [norm_generic(d, KIND_KEYS["Web Form"], {"app": app_for(d)}) for d in raw.get("Web Form", [])]
    print_formats = [norm_generic(d, KIND_KEYS["Print Format"], {"app": app_for(d)}) for d in raw.get("Print Format", [])]
    notifications = [norm_generic(d, KIND_KEYS["Notification"], {"app": app_for(d)}) for d in raw.get("Notification", [])]
    server_scripts = [norm_generic(d, KIND_KEYS["Server Script"]) for d in raw.get("Server Script", [])]
    client_scripts = []
    for d in raw.get("Client Script", []):
        row = norm_generic(d, ("dt", "view", "module", "enabled"))
        row["script_bytes"] = len(d.get("script") or "")
        row["buttons"] = _button_script_labels(d.get("script"))
        client_scripts.append(row)
    workflows = []
    for d in raw.get("Workflow", []):
        row = norm_generic(d, KIND_KEYS["Workflow"])
        row["states"] = sorted(s.get("state") for s in d.get("states") or [] if s.get("state"))
        row["transitions"] = [pick(t, ("state", "action", "next_state", "allowed")) for t in d.get("transitions") or []]
        workflows.append(row)
    property_setters = [norm_generic(d, KIND_KEYS["Property Setter"]) for d in raw.get("Property Setter", [])]

    custom_fields = []
    for d in raw.get("Custom Field", []):
        row = pick(d, FIELD_KEYS, always=("fieldname", "fieldtype"))
        row["dt"] = d.get("dt", "")
        row["source"] = d.get("source", "db" if mode == "live" else "fixture")
        custom_fields.append(row)
    seen = {(r["dt"], r["fieldname"]) for r in custom_fields}
    for d in raw.get("_code_custom_fields", []):
        if (d["dt"], d["fieldname"]) not in seen:
            custom_fields.append(d)
    custom_fields = sorted(custom_fields, key=lambda r: (r["dt"], r["fieldname"]))

    # roles
    role_rows = {}
    for r in raw.get("Role", []):
        role_rows[r["name"]] = norm_generic(r, KIND_KEYS["Role"])
    used = set()
    for dt in doctypes:
        used.update(p["role"] for p in dt["permissions"] if p.get("role"))
    for coll in (workspaces, reports, pages, blocks):
        for row in coll:
            used.update(row.get("roles", []))
    roles = [role_rows.get(n, {"name": n}) for n in sorted(used | set(role_rows))]

    # hooks and source scans per app
    hooks, patches, whitelisted, buttons, form_scripts, banners, www, commands = {}, [], [], [], [], [], [], []
    for app in apps:
        s = scans.get(app, {})
        hooks[app] = s.get("hooks", {})
        patches += [dict(p, app=app) for p in s.get("patches", [])]
        whitelisted += [dict(w, app=app) for w in s.get("whitelisted", [])]
        js = s.get("js", {})
        buttons += [dict(b, app=app) for b in js.get("buttons", [])]
        form_scripts += [dict(b, app=app) for b in js.get("form_scripts", [])]
        banners += [dict(b, app=app) for b in js.get("banners", [])]
        www += [{"file": f, "app": app} for f in s.get("www", [])]
        commands += [dict(c, app=app) for c in s.get("commands", [])]

    # resolve the doctype of each JS button from the folder (doctype/<scrub>/<scrub>.js) or doctype_js hook
    hook_js = {}
    for app in apps:
        for dt, paths in (hooks[app].get("doctype_js") or {}).items() if isinstance(hooks[app].get("doctype_js"), dict) else []:
            for p in [paths] if isinstance(paths, str) else paths if isinstance(paths, list) else []:
                hook_js[str(p)] = dt
    for b in buttons:
        m = re.search(r"/doctype/([^/]+)/[^/]+\.js$", "/" + b["file"])
        dt = dt_by_scrub.get(m.group(1)) if m else None
        if not dt:
            for hp, hdt in hook_js.items():
                if hp.endswith(b["file"]) or b["file"].endswith(hp.lstrip("/")):
                    dt = hdt
        if dt:
            b["doctype"] = dt

    # touched (not owned) doctypes
    touched = {}

    def touch(dt, via):
        if dt and dt not in dt_names:
            touched.setdefault(dt, set()).add(via)

    for r in custom_fields:
        touch(r["dt"], "custom_field")
    for r in property_setters:
        touch(r.get("doc_type"), "property_setter")
    for r in client_scripts:
        touch(r.get("dt"), "client_script")
    for app in apps:
        for key in ("doctype_js", "doctype_list_js", "doctype_tree_js", "doctype_calendar_js", "doc_events", "override_doctype_class",
                    "override_doctype_dashboards", "permission_query_conditions", "has_permission"):
            val = hooks[app].get(key)
            if isinstance(val, dict):
                for dt in val:
                    if dt != "*":
                        touch(dt, "hook:" + key)
    touched_rows = []
    for dt in sorted(touched):
        row = {"name": dt, "via": sorted(touched[dt]),
               "custom_field_count": sum(1 for r in custom_fields if r["dt"] == dt)}
        row.update(pick(touched_meta.get(dt, {}), ("issingle", "istable", "is_submittable", "module", "custom")))
        touched_rows.append(row)

    # navigation targets (what a user can click to reach a surface)
    targets = set()

    def add_target(kind, name, src):
        if kind and name:
            targets.add((str(kind), str(name), src))

    for w in workspaces:
        for s in w["shortcuts"]:
            add_target(s.get("type"), s.get("link_to"), "workspace:" + w["name"])
        for x in w["links"]:
            if x.get("type") == "Link":
                add_target(x.get("link_type"), x.get("link_to"), "workspace:" + w["name"])
    for coll, tag in ((sidebars, "sidebar"), (ws_sidebars, "workspace_sidebar")):
        for sb in coll:
            for i in sb["items"]:
                add_target(i.get("link_type"), i.get("link_to"), "%s:%s" % (tag, sb["name"]))
    for dk in docks:
        for i in dk["items"]:
            add_target(i.get("link_type"), i.get("link_to"), "dock:" + dk["name"])
    for ic in icons:
        add_target(ic.get("link_type"), ic.get("link_to") or ic.get("link"), "desktop_icon:" + ic["name"])
    nav = [{"kind": k, "name": n, "from": s} for k, n, s in sorted(targets)]

    out = {
        "schema": SCHEMA,
        "mode": mode,
        "frappe_version": frappe_version,
        "apps": sorted(apps),
        "modules": sorted(modules),
        "doctypes": doctypes,
        "touched_doctypes": touched_rows,
        "custom_fields": custom_fields,
        "property_setters": sorted_by(property_setters, "doc_type", "field_name", "property"),
        "client_scripts": sorted_by(client_scripts, "name"),
        "server_scripts": sorted_by(server_scripts, "name"),
        "reports": sorted_by(reports, "name"),
        "pages": sorted_by(pages, "name"),
        "web_forms": sorted_by(web_forms, "name"),
        "www": sorted_by(www, "file"),
        "workspaces": workspaces,
        "sidebars": sidebars,
        "workspace_sidebars": ws_sidebars,
        "docks": docks,
        "desktop_icons": sorted_by(icons, "name"),
        "navigation_targets": nav,
        "number_cards": sorted_by(cards, "name"),
        "dashboard_charts": sorted_by(charts, "name"),
        "dashboards": sorted_by(dashboards, "name"),
        "custom_html_blocks": sorted_by(blocks, "name"),
        "module_onboardings": sorted_by(onboarding, "name"),
        "form_tours": sorted_by(tours, "name"),
        "print_formats": sorted_by(print_formats, "name"),
        "notifications": sorted_by(notifications, "name"),
        "workflows": sorted_by(workflows, "name"),
        "roles": roles,
        "hooks": {a: dict(sorted(h.items())) for a, h in sorted(hooks.items())},
        "patches": patches,
        "whitelisted_methods": sorted(whitelisted, key=lambda r: (r["app"], r["path"])),
        "form_buttons": sorted(buttons, key=lambda r: (r["app"], r["file"], r["line"])),
        "form_scripts": sorted(form_scripts, key=lambda r: (r["app"], r["file"], r["line"])),
        "banner_calls": sorted(banners, key=lambda r: (r["app"], r["file"], r["line"])),
        "commands": sorted(commands, key=lambda r: (r["app"], r["name"])),
    }
    out["workspace_count"] = len(workspaces)
    out["counts"] = {k: len(v) for k, v in sorted(out.items()) if isinstance(v, list)}
    return jsonable(out)


# --------------------------------------------------------------------------- live collector
def _fetch(frappe, dt, apps, modules, prefix=None, extra_or=None):
    """Names of `dt` rows that belong to the apps (module, app or name-prefix match). Read-only."""
    if not frappe.db.exists("DocType", dt):
        return []
    meta = frappe.get_meta(dt)
    or_filters = list(extra_or or [])
    if meta.has_field("module") and modules:
        or_filters.append(["module", "in", modules])
    if meta.has_field("app") and apps:
        or_filters.append(["app", "in", apps])
    if prefix:
        or_filters.append(["name", "like", prefix + "%"])
    if not or_filters:
        return []
    return frappe.get_all(dt, or_filters=or_filters, pluck="name", order_by="name asc")


def collect_live(frappe, apps, modules_filter=None, prefix=None) -> dict:
    """Collect raw rows from a running site. Runs inside `bench console`; never writes."""
    scans, modules = {}, []
    for app in apps:
        pkg = Path(frappe.get_app_path(app))
        s = scan_app_dir(pkg, app)
        s["_pkg"] = str(pkg)
        try:
            mods = list(frappe.get_module_list(app))
        except Exception:
            mods = s["modules"]
        s["modules"] = mods
        scans[app] = s
        modules += [m for m in mods if not modules_filter or m in modules_filter]
    modules = sorted(set(modules))
    raw = {}

    def docs(dt, names):
        out = []
        for n in names:
            try:
                out.append(frappe.get_doc(dt, n).as_dict())
            except Exception as exc:  # unreadable row: record it, keep going
                out.append({"name": n, "_error": str(exc)})
        return out

    for dt in ("DocType", "Report", "Page", "Workspace", "Number Card", "Dashboard Chart", "Dashboard", "Web Form",
               "Module Onboarding", "Form Tour", "Print Format", "Notification", "Server Script", "Client Script",
               "Property Setter", "Sidebar", "Workspace Sidebar", "Dock", "Desktop Icon"):
        raw[dt] = docs(dt, _fetch(frappe, dt, apps, modules))
    raw["Custom Field"] = frappe.get_all(
        "Custom Field", or_filters=[["module", "in", modules]] + ([["fieldname", "like", prefix + "%"]] if prefix else []),
        fields=["*"], order_by="dt asc, fieldname asc") if modules else []
    if prefix:
        raw["Custom HTML Block"] = docs("Custom HTML Block", _fetch(frappe, "Custom HTML Block", [], [], prefix=prefix))
    else:
        raw["Custom HTML Block"] = docs("Custom HTML Block", frappe.get_all("Custom HTML Block", pluck="name", order_by="name asc")) \
            if frappe.db.exists("DocType", "Custom HTML Block") else []
    own = [d["name"] for d in raw["DocType"]]
    raw["Workflow"] = docs("Workflow", frappe.get_all("Workflow", filters={"document_type": ["in", own]}, pluck="name", order_by="name asc")) if own else []
    # onboarding steps: resolve the Onboarding Step rows referenced by Module Onboarding
    for mo in raw["Module Onboarding"]:
        for s in mo.get("steps") or []:
            if s.get("step") and frappe.db.exists("Onboarding Step", s["step"]):
                meta = frappe.get_meta("Onboarding Step")  # field set differs between versions
                cols = [f for f in ("title", "action", "reference_document", "path", "is_mandatory", "is_skipped") if meta.has_field(f)]
                s.update(frappe.db.get_value("Onboarding Step", s["step"], cols, as_dict=True) or {} if cols else {})
    # Role rows referenced by any permission
    roles = set()
    for d in raw["DocType"]:
        roles.update(p.get("role") for p in d.get("permissions") or [] if p.get("role"))
    raw["Role"] = docs("Role", sorted(r for r in roles if frappe.db.exists("Role", r)))
    # touched doctype flags
    touched_meta = {}
    names = {r.get("dt") for r in raw["Custom Field"]} | {r.get("doc_type") for r in raw["Property Setter"]}
    for app in apps:
        for key in ("doctype_js", "doc_events", "doctype_list_js"):
            v = scans[app]["hooks"].get(key)
            if isinstance(v, dict):
                names.update(v)
    for n in sorted(x for x in names if x and x != "*"):
        row = frappe.db.get_value("DocType", n, ["issingle", "istable", "is_submittable", "module", "custom"], as_dict=True)
        if row:
            touched_meta[n] = dict(row)
    return {"raw": raw, "scans": scans, "modules": modules, "touched_meta": touched_meta}


def live_main(frappe, apps, modules_filter, prefix):
    """Entry point executed inside bench console. Prints one marked JSON line."""
    import traceback
    try:
        c = collect_live(frappe, apps, modules_filter or None, prefix or None)
        doc = assemble(c["raw"], apps=apps, scans={a: dict(s) for a, s in c["scans"].items()}, modules=c["modules"],
                       mode="live", frappe_version=getattr(frappe, "__version__", None), touched_meta=c["touched_meta"])
        sys.stdout.write("\n%s%s%s\n" % (BEGIN, json.dumps(doc, sort_keys=True), END))
    except Exception:
        sys.stdout.write("\n%s %s\n" % (ERR, json.dumps(traceback.format_exc())))
    sys.stdout.flush()


# --------------------------------------------------------------------------- offline collector
FOLDER_DOCTYPE = {
    "doctype": "DocType", "report": "Report", "page": "Page", "workspace": "Workspace", "number_card": "Number Card",
    "dashboard_chart": "Dashboard Chart", "dashboard": "Dashboard", "web_form": "Web Form",
    "module_onboarding": "Module Onboarding", "onboarding_step": "Onboarding Step", "form_tour": "Form Tour",
    "print_format": "Print Format", "notification": "Notification", "sidebar": "Sidebar",
    "workspace_sidebar": "Workspace Sidebar", "desktop_icon": "Desktop Icon", "dock": "Dock",
    "custom_html_block": "Custom HTML Block", "workflow": "Workflow", "server_script": "Server Script",
}
KNOWN_KINDS = set(FOLDER_DOCTYPE.values())
FIXTURE_KINDS = {"Custom Field", "Property Setter", "Client Script", "Server Script", "Role", "Workflow", "Number Card",
                 "Dashboard Chart", "Custom HTML Block", "Workspace", "Report", "Print Format", "Notification",
                 "Desktop Icon", "Sidebar", "Dock", "Page", "Dashboard"}


def _load_json(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, UnicodeDecodeError):
        return None


def collect_offline(repo: Path, app: str, modules_filter=None, also_scan=()) -> dict:
    pkg = resolve_pkg(repo, app)
    s = scan_app_dir(pkg, app)
    s["_pkg"] = str(pkg)
    modules = [m for m in s["modules"] if not modules_filter or m in modules_filter]
    raw = {}
    wanted = {scrub(m) for m in modules}

    def add(dt, doc, module_hint=None):
        if not isinstance(doc, dict):
            return
        if "name" not in doc:
            doc = dict(doc, name=doc.get("label") or doc.get("title") or doc.get("report_name") or doc.get("chart_name") or doc.get("app") or "")
        if module_hint and not doc.get("module"):
            doc = dict(doc, module=module_hint)
        raw.setdefault(dt, []).append(doc)

    for json_path in sorted(pkg.rglob("*.json")):
        rel = json_path.relative_to(pkg).parts
        if any(p in SKIP_DIRS and p != "patches" for p in rel) or "node_modules" in rel:
            continue
        if len(rel) < 3 or json_path.parent.name != json_path.stem:
            continue
        module_dir = rel[0] if len(rel) >= 4 else ""
        if module_dir and wanted and module_dir not in wanted and module_dir != app:
            continue
        doc = _load_json(json_path)
        if not isinstance(doc, dict) or doc.get("doctype") not in KNOWN_KINDS:
            continue  # the "doctype" key of the JSON decides the kind, not the folder name
        hint = next((m for m in modules if scrub(m) == module_dir), None)
        add(doc["doctype"], doc, hint)
    for d in sorted((pkg / "dock").glob("*.json")) if (pkg / "dock").is_dir() else []:
        add("Dock", _load_json(d))
    for fx in sorted((pkg / "fixtures").glob("*.json")) if (pkg / "fixtures").is_dir() else []:
        rows = _load_json(fx)
        for row in rows if isinstance(rows, list) else []:
            dt = row.get("doctype") if isinstance(row, dict) else None
            if dt in FIXTURE_KINDS:
                add(dt, row)
    raw["_code_custom_fields"] = code_custom_fields(pkg)
    touched_meta = {}
    for extra in also_scan:
        for jp in Path(extra).rglob("doctype/*/*.json"):
            if jp.parent.name != jp.stem:
                continue
            d = _load_json(jp)
            if isinstance(d, dict) and d.get("doctype") == "DocType" and d.get("name") not in touched_meta:
                touched_meta[d["name"]] = {k: d.get(k) for k in ("issingle", "istable", "is_submittable", "module", "custom")}
    return {"raw": raw, "scans": {app: s}, "modules": modules, "touched_meta": touched_meta}


# --------------------------------------------------------------------------- probe
def _grep_first(path: Path, pattern: str):
    rx = re.compile(pattern)
    try:
        for i, ln in enumerate(path.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            if rx.search(ln):
                return i
    except OSError:
        pass
    return None


def _grep_tree(root: Path, pattern: str, suffixes=(".scss", ".css", ".js", ".py", ".vue", ".ts")):
    rx = re.compile(pattern)
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in ("node_modules", "dist", "__pycache__", ".git"))
        for fn in sorted(filenames):
            if fn.endswith(suffixes):
                p = Path(dirpath) / fn
                try:
                    for i, ln in enumerate(p.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
                        if rx.search(ln):
                            return p, i
                except OSError:
                    continue
    return None, None


def probe(bench: Path) -> dict:
    fr = bench / "apps" / "frappe" / "frappe" if (bench / "apps" / "frappe").is_dir() else bench
    if not (fr / "__init__.py").is_file():
        raise FileNotFoundError("no frappe package under %s" % bench)
    base = fr.parent

    def ev(path, line=None):
        rel = Path(path).relative_to(base).as_posix()
        return "%s:%d" % (rel, line) if line else rel

    mech = {}

    def put(key, present, evidence=None, note=""):
        row = {"present": bool(present), "evidence": evidence}
        if note:
            row["note"] = note
        mech[key] = row

    ver_line = _grep_first(fr / "__init__.py", r"^__version__\s*=")
    version = None
    if ver_line:
        m = re.search(r"""__version__\s*=\s*["']([^"']+)""", (fr / "__init__.py").read_text().splitlines()[ver_line - 1])
        version = m.group(1) if m else None
    for slug_, label in (("sidebar", "Sidebar"), ("dock", "Dock"), ("workspace_sidebar", "Workspace Sidebar"),
                         ("desktop_icon", "Desktop Icon"), ("desktop_layout", "Desktop Layout"),
                         ("custom_html_block", "Custom HTML Block"), ("module_onboarding", "Module Onboarding"),
                         ("form_tour", "Form Tour"), ("workspace", "Workspace"), ("number_card", "Number Card"),
                         ("dashboard_chart", "Dashboard Chart"), ("workspace_quick_list", "Workspace Quick List"),
                         ("onboarding_step", "Onboarding Step")):
        p = fr / "desk" / "doctype" / slug_ / (slug_ + ".json")
        put("doctype:" + label, p.is_file(), ev(p) if p.is_file() else None)
    wsp = fr / "desk" / "doctype" / "workspace_sidebar" / "workspace_sidebar.py"
    line = _grep_first(wsp, r"(?i)inert|nothing reads") if wsp.is_file() else None
    put("workspace_sidebar_inert", bool(line), ev(wsp, line) if line else None,
        "True means the doctype exists but nothing reads it at runtime; use Sidebar plus Dock instead")
    ws_json = fr / "desk" / "doctype" / "workspace" / "workspace.json"
    line = _grep_first(ws_json, r'"fieldname":\s*"parent_page"') if ws_json.is_file() else None
    put("workspace_parent_page", bool(line), ev(ws_json, line) if line else None, "legacy tree used as the v15 fallback")
    boot = fr / "boot.py"
    line = _grep_first(boot, r"module_sidebars") if boot.is_file() else None
    put("boot_module_sidebars", bool(line), ev(boot, line) if line else None)
    ui = fr / "public" / "js" / "frappe" / "ui"
    comp = ui / "components"
    comps = sorted(p.stem for p in comp.glob("*.js")) if comp.is_dir() else []
    put("js_ui_components", bool(comps), ev(comp) if comps else None, ",".join(comps))
    st = comp / "stepper.js"
    put("js_stepper", st.is_file(), ev(st, _grep_first(st, r"Stepper")) if st.is_file() else None)
    al = comp / "alert.js"
    line = _grep_first(al, r"primary_action") if al.is_file() else None
    put("js_alert_primary_action", bool(line), ev(al, line) if line else None)
    for key, fname, pat in (("form_set_intro", "form.js", r"\bset_intro\b"), ("form_dashboard_add_section", "dashboard.js", r"add_section")):
        for p in sorted(ui.parent.rglob(fname)) if ui.parent.is_dir() else []:
            line = _grep_first(p, pat)
            if line:
                put(key, True, ev(p, line))
                break
        else:
            put(key, False)
    blocks_dir = fr / "public" / "js" / "frappe" / "views" / "workspace" / "blocks"
    bl = sorted(p.stem for p in blocks_dir.glob("*.js")) if blocks_dir.is_dir() else []
    put("workspace_block_types", bool(bl), ev(blocks_dir) if bl else None, ",".join(bl))
    sprite = fr / "public" / "icons" / "lucide" / "icons.svg"
    if sprite.is_file():
        n = len(re.findall(r"<symbol\b", sprite.read_text(encoding="utf-8", errors="replace")))
        put("icons_lucide_sprite", True, ev(sprite), "%d symbols" % n)
    else:
        put("icons_lucide_sprite", False)
    for tok in ("--surface-base", "--ink-gray-9", "--outline-gray-1", "--radius-lg", "--shadow-xs",
                "--focus-outline-default", "--text-color", "--card-bg", "--border-color", "--subtle-fg"):
        p, line = _grep_tree(fr / "public", re.escape(tok) + r"\s*:", (".scss", ".css"))
        put("token:" + tok, p is not None, ev(p, line) if p else None)
    for key, pat in (("hook:app_include_icons", r"app_include_icons"), ("hook:add_to_apps_screen", r"add_to_apps_screen"),
                     ("hook:extend_bootinfo", r"extend_bootinfo")):
        p, line = _grep_tree(fr, pat, (".py", ".md"))
        put(key, p is not None, ev(p, line) if p else None)
    retire = fr / "desk" / "RETIRING.md"
    put("retiring_notice", retire.is_file(), ev(retire) if retire.is_file() else None, "read it: some doctypes are being retired")
    return {"schema": CAPS_SCHEMA, "frappe_version": version, "mechanisms": dict(sorted(mech.items()))}


# --------------------------------------------------------------------------- CLI
def dump(obj) -> str:
    return json.dumps(obj, sort_keys=True, indent=1, ensure_ascii=False) + "\n"


def write_out(path, obj, dry):
    if dry or not path:
        return
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(dump(obj), encoding="utf-8")


def summary(**kw):
    sys.stdout.write(json.dumps(kw, sort_keys=True) + "\n")


def build_payload(apps, modules, prefix) -> str:
    src = Path(__file__).read_text(encoding="utf-8")
    blob = base64.b64encode(zlib.compress(src.encode("utf-8"), 9)).decode("ascii")
    call = "live_main(frappe, %r, %r, %r)" % (list(apps), list(modules), prefix or "")
    return ("g = {'__name__': 'fbux_payload', 'frappe': frappe}; "
            "exec(__import__('zlib').decompress(__import__('base64').b64decode('%s')).decode(), g); "
            "exec(%r, g)\nexit()\n") % (blob, call)


def bench_command(bench: str, site: str, user: str, node_dir: str, bench_bin: str = "") -> str:
    node_dir = os.pathsep.join(d for d in (node_dir, bench_bin) if d)
    inner = "cd %s && bench --site %s console" % (shlex.quote(bench), shlex.quote(site))
    extra = [d for d in (node_dir or "").split(os.pathsep) if d]
    # bench is usually installed with `pip install --user`, so its folder is not on a clean PATH
    pre = ":".join(shlex.quote(d) for d in extra) + (":" if extra else "") + "$HOME/.local/bin"
    inner = "export PATH=%s:$PATH; %s" % (pre, inner)
    if user and user != os.environ.get("USER", "") and (hasattr(os, "geteuid") and os.geteuid() == 0):
        return "su %s -c %s" % (shlex.quote(user), shlex.quote("export HOME=$(getent passwd %s | cut -d: -f6); %s" % (shlex.quote(user), inner)))
    return "bash -c %s" % shlex.quote(inner)


def load_resolved(path: str) -> dict:
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def cmd_live(a) -> int:
    cfg = load_resolved(a.resolved) if a.resolved else {}
    ver = a.version or "v16"
    bench = (cfg.get("benches") or {}).get(ver, {})
    path = a.bench or bench.get("path")
    site = a.site or bench.get("site")
    user = a.user if a.user is not None else bench.get("user", "")
    node = a.node_dir or (os.path.dirname(bench["node"]) if bench.get("node") else "")
    bench_bin = a.bench_bin or bench.get("bench_bin", "")
    apps = a.apps or cfg.get("apps") or ([cfg["app"]] if cfg.get("app") else [])
    modules = a.modules or cfg.get("modules") or []
    prefix = a.prefix if a.prefix is not None else (cfg.get("prefix") or "")
    if not (path and site and apps):
        sys.stderr.write("need --bench, --site and --apps (or --resolved with benches.%s, apps)\n" % ver)
        return 2
    out = a.out or (os.path.join(cfg["root"], "discovery", "discovery.%s.json" % ver) if cfg.get("root") else None)
    cmd = a.bench_cmd or bench_command(path, site, user, node, bench_bin)
    payload = build_payload(apps, modules, prefix)
    if a.dry_run:
        summary(cmd="live", dry_run=True, command=cmd, payload_bytes=len(payload), out=out)
        return 0
    proc = subprocess.run(cmd, shell=True, input=payload, capture_output=True, text=True, timeout=a.timeout)
    text = proc.stdout
    if ERR in text:
        sys.stderr.write(text[text.index(ERR):][:4000] + "\n")
        summary(cmd="live", ok=False, error="payload raised")
        return 1
    m = re.search(re.escape(BEGIN) + r"(.*?)" + re.escape(END), text, re.S)
    if not m:
        sys.stderr.write((proc.stderr or text)[-3000:] + "\n")
        summary(cmd="live", ok=False, error="no JSON in console output", returncode=proc.returncode)
        return 1
    doc = json.loads(m.group(1))
    write_out(out, doc, False)
    summary(cmd="live", ok=True, out=out, version=ver, frappe_version=doc.get("frappe_version"), counts=doc["counts"])
    return 0


def cmd_offline(a) -> int:
    try:
        c = collect_offline(Path(a.repo), a.app, a.modules or None, a.also_scan or ())
    except FileNotFoundError as exc:
        sys.stderr.write(str(exc) + "\n")
        return 2
    doc = assemble(c["raw"], apps=[a.app], scans=c["scans"], modules=c["modules"], mode="offline",
                   frappe_version=None, touched_meta=c["touched_meta"])
    write_out(a.out, doc, a.dry_run)
    summary(cmd="offline", ok=True, out=a.out, counts=doc["counts"])
    return 0


def cmd_probe(a) -> int:
    cfg = load_resolved(a.resolved) if a.resolved else {}
    bench = a.bench or (cfg.get("benches") or {}).get(a.version or "v16", {}).get("path")
    if not bench:
        sys.stderr.write("need --bench, or --resolved with benches.<version>.path\n")
        return 2
    if not a.out and cfg.get("root"):
        a.out = os.path.join(cfg["root"], "capabilities.json")
    try:
        caps = probe(Path(bench))
    except FileNotFoundError as exc:
        sys.stderr.write(str(exc) + "\n")
        return 2
    write_out(a.out, caps, a.dry_run)
    yes = sum(1 for v in caps["mechanisms"].values() if v["present"])
    summary(cmd="probe", ok=True, out=a.out, frappe_version=caps["frappe_version"], present=yes, absent=len(caps["mechanisms"]) - yes)
    return 0


FIELD_CSV = ["doctype", "origin", "idx", "fieldname", "label", "fieldtype", "options", "reqd", "read_only", "hidden",
             "depends_on", "mandatory_depends_on", "read_only_depends_on", "default", "in_list_view",
             "in_standard_filter", "permlevel", "insert_after"]


def field_rows(doc: dict) -> list:
    """One row per doctype field (origin `doctype`) and per custom field (origin `custom_field:<source>`)."""
    rows = []
    for dt in doc.get("doctypes", []):
        for i, f in enumerate(dt.get("fields", []), 1):
            rows.append(dict({k: f.get(k, "") for k in FIELD_CSV}, doctype=dt["name"], origin="doctype", idx=i))
    per_dt = {}
    for f in doc.get("custom_fields", []):
        per_dt[f["dt"]] = per_dt.get(f["dt"], 0) + 1
        rows.append(dict({k: f.get(k, "") for k in FIELD_CSV}, doctype=f["dt"], origin="custom_field:" + str(f.get("source", "")), idx=per_dt[f["dt"]]))
    return rows


def cmd_fields(a) -> int:
    import csv
    try:
        doc = json.loads(Path(a.discovery).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        sys.stderr.write("cannot read discovery: %s\n" % exc)
        return 2
    rows = field_rows(doc)
    if not a.dry_run and a.out:
        Path(a.out).parent.mkdir(parents=True, exist_ok=True)
        with open(a.out, "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=FIELD_CSV, lineterminator="\n")
            w.writeheader()
            w.writerows(rows)
    summary(cmd="fields", ok=True, out=a.out, rows=len(rows))
    return 0


def build_parser():
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0], formatter_class=argparse.RawDescriptionHelpFormatter,
                                epilog="Run `discover.py <command> --help` for options.")
    sub = p.add_subparsers(dest="command", required=True)
    lv = sub.add_parser("live", help="read a running site through bench console")
    lv.add_argument("--resolved", help="fbux.resolved.json (gives benches, apps, modules, prefix, root)")
    lv.add_argument("--version", help="bench key in the config, default v16")
    lv.add_argument("--bench", help="bench path (overrides config)")
    lv.add_argument("--site")
    lv.add_argument("--user", help="OS user that owns the bench (su when running as root)")
    lv.add_argument("--node-dir", help="directories (colon separated) put first on PATH, for node and bench")
    lv.add_argument("--bench-bin", help="folder that holds the `bench` executable when it is not on PATH or in ~/.local/bin (config: benches.vNN.bench_bin)")
    lv.add_argument("--apps", nargs="+")
    lv.add_argument("--modules", nargs="+", help="restrict to these modules (default all modules of the apps)")
    lv.add_argument("--prefix", help="custom field / custom block name prefix to include as well")
    lv.add_argument("--out")
    lv.add_argument("--bench-cmd", help="full shell command that reads a Frappe console script on stdin (docker, ssh ...)")
    lv.add_argument("--timeout", type=int, default=600)
    lv.add_argument("--dry-run", action="store_true", help="print the command and payload size, run nothing")
    lv.set_defaults(fn=cmd_live)
    of = sub.add_parser("offline", help="parse the app source tree, no bench")
    of.add_argument("--repo", required=True, help="repository root or the python package folder")
    of.add_argument("--app", required=True)
    of.add_argument("--modules", nargs="+")
    of.add_argument("--also-scan", nargs="+", help="other app folders used only to look up flags of touched core doctypes")
    of.add_argument("--out")
    of.add_argument("--dry-run", action="store_true")
    of.set_defaults(fn=cmd_offline)
    fl = sub.add_parser("fields", help="discovery JSON -> fields CSV")
    fl.add_argument("--discovery", required=True)
    fl.add_argument("--out")
    fl.add_argument("--dry-run", action="store_true")
    fl.set_defaults(fn=cmd_fields)
    pr = sub.add_parser("probe", help="grep the bench's Frappe source for v16 mechanisms")
    pr.add_argument("--bench", help="bench path (or the frappe app folder); default: benches.<version>.path of --resolved")
    pr.add_argument("--resolved", help="fbux.resolved.json: gives the bench path and the default --out <root>/capabilities.json")
    pr.add_argument("--version", help="bench key in the config, default v16")
    pr.add_argument("--out")
    pr.add_argument("--dry-run", action="store_true")
    pr.set_defaults(fn=cmd_probe)
    return p


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
