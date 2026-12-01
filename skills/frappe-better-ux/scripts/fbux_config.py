#!/usr/bin/env python3
"""fbux_config.py - validate and resolve the frappe-better-ux run config (fbux.yaml).

Commands
  check  --config fbux.yaml [--write fbux.resolved.json]   validate, resolve "auto", print ONE JSON line
  show   --config fbux.yaml                                 same, pretty printed

Importable: ``load(path, cpus=None, ram_gb=None) -> dict`` (raises ConfigError).

Determinism: output has sorted keys. "auto" values depend on the machine, so the machine
numbers are overridable (--cpus/--ram-gb or env FBUX_CPUS/FBUX_RAM_GB) and are echoed in
the result under "machine".

Exit codes: 0 ok, 2 usage or config error (this script has no gate, so never 1).
Stdlib only; PyYAML is needed only to read .yaml/.yml files (a .json config needs nothing).
"""
import argparse
import difflib
import json
import math
import os
import re
import sys

DEFAULT_CATEGORIES = ["onboarding", "day_to_day", "cycle_close", "insight", "configuration", "admin_tools"]
DEFAULT_LABELS = {
    "onboarding": "Onboarding",
    "day_to_day": "Day-to-day",
    "cycle_close": "Cycle close",
    "insight": "Insight",
    "configuration": "Configuration",
    "admin_tools": "Admin tools",
}
DEFAULT_PERSONAS = [
    {"id": "owner", "label": "Owner"},
    {"id": "operator", "label": "Operator"},
    {"id": "admin", "label": "Admin"},
]
ID_RE = re.compile(r"^[a-z][a-z0-9_]*$")
PREFIX_RE = re.compile(r"^[a-z][a-z0-9]{1,15}$")
ENV_RE = re.compile(r"^[A-Z][A-Z0-9_]*$")
TOP_KEYS = {
    "app", "apps", "modules", "prefix", "product", "reference_app", "root", "project_rules", "target",
    "benches", "login", "personas", "role_persona", "categories", "cycle_label", "capture",
    "concurrency", "models", "surfaces_extra",
}


class ConfigError(Exception):
    """Raised with a list of human readable problems (one per line)."""

    def __init__(self, errors):
        super().__init__("; ".join(errors))
        self.errors = list(errors)


def read_data(path):
    """Read a .json, .yaml or .yml file into plain Python data."""
    try:
        with open(path, encoding="utf-8") as fh:
            text = fh.read()
    except OSError as exc:
        raise ConfigError(["cannot read %s: %s" % (path, exc.strerror or exc)]) from None
    if path.lower().endswith(".json"):
        try:
            return json.loads(text)
        except ValueError as exc:
            raise ConfigError(["%s is not valid JSON: %s" % (path, exc)]) from None
    try:
        import yaml  # PyYAML, orchestrator side only
    except ImportError:
        raise ConfigError(["PyYAML is needed to read %s (pip install pyyaml) or use a .json file" % path]) from None
    try:
        return yaml.safe_load(text)
    except yaml.YAMLError as exc:
        raise ConfigError(["%s is not valid YAML: %s" % (path, str(exc).replace("\n", " "))]) from None


def machine_info(cpus=None, ram_gb=None):
    """CPU count and RAM in GB. Overrides: arguments, then FBUX_CPUS / FBUX_RAM_GB, then the OS."""
    if cpus is None and os.environ.get("FBUX_CPUS"):
        cpus = int(os.environ["FBUX_CPUS"])
    if ram_gb is None and os.environ.get("FBUX_RAM_GB"):
        ram_gb = float(os.environ["FBUX_RAM_GB"])
    if cpus is None:
        cpus = os.cpu_count() or 2
    if ram_gb is None:
        try:
            ram_gb = os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 2 ** 30
        except (ValueError, OSError, AttributeError):
            ram_gb = 8.0
    return {"cpus": int(cpus), "ram_gb": round(float(ram_gb), 1)}


def auto_per_workflow(cpus):
    """One workflow runs at most min(16, CPUs - 2) agents at once (never below 1)."""
    return max(1, min(16, cpus - 2))


def auto_max_workflows(ram_gb, per_workflow):
    """floor((RAM_GB / 2) / per_workflow), never below 1 (about 2 GB per concurrent agent)."""
    return max(1, int(math.floor((ram_gb / 2.0) / per_workflow)))


def _is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def _is_num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _str_list(errs, name, v, allow_empty=True):
    if not isinstance(v, list) or any(not isinstance(x, str) or not x for x in v):
        errs.append("%s: must be a list of non-empty strings" % name)
        return False
    if not allow_empty and not v:
        errs.append("%s: must not be empty" % name)
        return False
    return True


def validate(cfg):
    """Return (errors, warnings) for a raw config dict. Pure function, no I/O."""
    errs, warns = [], []
    if not isinstance(cfg, dict):
        return ["config: top level must be a mapping"], warns
    for key in sorted(cfg):
        if key not in TOP_KEYS:
            hint = difflib.get_close_matches(key, sorted(TOP_KEYS), n=1)
            errs.append("unknown key %r%s" % (key, " (did you mean %r?)" % hint[0] if hint else ""))
    has_app, has_apps = "app" in cfg, "apps" in cfg
    if has_app == has_apps:
        errs.append("exactly one of 'app' or 'apps' is required")
    if has_app and not (isinstance(cfg["app"], str) and ID_RE.match(cfg["app"])):
        errs.append("app: must be a Python module name (lowercase, digits, underscore)")
    if has_apps:
        if _str_list(errs, "apps", cfg["apps"], allow_empty=False):
            for a in cfg["apps"]:
                if not ID_RE.match(a):
                    errs.append("apps: %r is not a valid app name" % a)
    if "modules" in cfg:
        _str_list(errs, "modules", cfg["modules"])
    if "prefix" in cfg and not (isinstance(cfg["prefix"], str) and PREFIX_RE.match(cfg["prefix"])):
        errs.append("prefix: 2-16 chars, lowercase letters and digits, starting with a letter")
    for key in ("product", "root", "cycle_label"):
        if key in cfg and not (isinstance(cfg[key], str) and cfg[key].strip()):
            errs.append("%s: must be a non-empty string" % key)
    if "reference_app" in cfg and cfg["reference_app"] is not None and not isinstance(cfg["reference_app"], str):
        errs.append("reference_app: must be a path string or null")
    if "project_rules" in cfg:
        _str_list(errs, "project_rules", cfg["project_rules"])

    target = cfg.get("target", {})
    version, fallback = 16, 15
    if not isinstance(target, dict):
        errs.append("target: must be a mapping {version, fallback}")
    else:
        version = target.get("version", 16)
        fallback = target.get("fallback", 15 if version == 16 else None)
        if version not in (15, 16):
            errs.append("target.version: must be 15 or 16")
        if fallback not in (15, None):
            errs.append("target.fallback: must be 15 or null")
        if version == 15 and fallback is not None:
            errs.append("target.version 15 cannot have a fallback (use fallback: null)")
        for k in target:
            if k not in ("version", "fallback"):
                errs.append("target: unknown key %r" % k)

    benches = cfg.get("benches", {})
    if not isinstance(benches, dict):
        errs.append("benches: must be a mapping of v15/v16 entries")
    else:
        for name in sorted(benches):
            b = benches[name]
            if name not in ("v15", "v16"):
                errs.append("benches: key %r must be v15 or v16" % name)
                continue
            if not isinstance(b, dict):
                errs.append("benches.%s: must be a mapping" % name)
                continue
            for req in ("path", "site", "url"):
                if not (isinstance(b.get(req), str) and b[req]):
                    errs.append("benches.%s.%s: required string" % (name, req))
            for k in b:
                if k not in ("path", "site", "url", "user", "node", "bench_bin"):
                    errs.append("benches.%s: unknown key %r" % (name, k))
            if isinstance(b.get("url"), str) and not re.match(r"^https?://", b["url"]):
                errs.append("benches.%s.url: must start with http:// or https://" % name)
        if version in (15, 16) and ("v%d" % version) not in benches:
            warns.append("benches.v%d missing: capture and verify need a bench for the target version" % version)
        if fallback and ("v%d" % fallback) not in benches:
            warns.append("benches.v%d missing: parity and v15 capture will be skipped" % fallback)

    login = cfg.get("login", {})
    if not isinstance(login, dict):
        errs.append("login: must be a mapping {user, password_env}")
    else:
        if "password" in login:
            errs.append("login.password: never store a password in the config; use password_env")
        if "password_env" in login and not (isinstance(login["password_env"], str) and ENV_RE.match(login["password_env"])):
            errs.append("login.password_env: must be an environment variable NAME, e.g. FBUX_PASSWORD")
        if "user" in login and not isinstance(login["user"], str):
            errs.append("login.user: must be a string")

    persona_ids = set()
    personas = cfg.get("personas", DEFAULT_PERSONAS)
    if not isinstance(personas, list) or not personas:
        errs.append("personas: must be a non-empty list of {id, label}")
    else:
        for i, p in enumerate(personas):
            if not (isinstance(p, dict) and isinstance(p.get("id"), str) and ID_RE.match(p["id"])
                    and isinstance(p.get("label"), str) and p["label"]):
                errs.append("personas[%d]: needs id (lowercase) and label" % i)
                continue
            if p["id"] in persona_ids:
                errs.append("personas[%d]: duplicate id %r" % (i, p["id"]))
            persona_ids.add(p["id"])
    rp = cfg.get("role_persona", {})
    if not isinstance(rp, dict):
        errs.append("role_persona: must be a mapping role -> persona id")
    else:
        for role in sorted(rp):
            if rp[role] not in persona_ids:
                errs.append("role_persona[%r]: unknown persona %r" % (role, rp[role]))

    cats = cfg.get("categories", DEFAULT_CATEGORIES)
    if not isinstance(cats, list) or not cats:
        errs.append("categories: must be a non-empty list")
    else:
        seen = set()
        for i, c in enumerate(cats):
            cid = c.get("id") if isinstance(c, dict) else c
            if not (isinstance(cid, str) and ID_RE.match(cid)):
                errs.append("categories[%d]: id must be lowercase letters, digits, underscore" % i)
                continue
            if cid in seen:
                errs.append("categories[%d]: duplicate %r" % (i, cid))
            seen.add(cid)
            if isinstance(c, dict):
                for k in c:
                    if k not in ("id", "label", "question", "frequency"):
                        errs.append("categories[%d]: unknown key %r" % (i, k))
                if cid not in DEFAULT_CATEGORIES and not c.get("question"):
                    errs.append("categories[%d]: custom category %r needs a 'question'" % (i, cid))
            elif cid not in DEFAULT_CATEGORIES:
                errs.append("categories[%d]: custom category %r must be a mapping with id and question" % (i, cid))

    cap = cfg.get("capture", {})
    if not isinstance(cap, dict):
        errs.append("capture: must be a mapping")
    else:
        vp = cap.get("viewport", [1440, 900])
        if not (isinstance(vp, list) and len(vp) == 2 and all(_is_int(x) and x >= 320 for x in vp)):
            errs.append("capture.viewport: [width, height] integers, each at least 320")
        for k, lo in (("settle_ms", 0), ("retries", 1), ("max_lanes_per_bench", 1)):
            if k in cap and not (_is_int(cap[k]) and cap[k] >= lo):
                errs.append("capture.%s: integer >= %d" % (k, lo))
        th = cap.get("themes", ["light", "dark"])
        if not (isinstance(th, list) and th and all(t in ("light", "dark") for t in th)):
            errs.append("capture.themes: list of light and/or dark")
        st = cap.get("states", "auto")
        if st != "auto" and not isinstance(st, list):
            errs.append("capture.states: 'auto' or a list of state names")
        if "rtl_lang" in cap and not (cap["rtl_lang"] is None or isinstance(cap["rtl_lang"], str)):
            errs.append("capture.rtl_lang: language code or null")
        for k in cap:
            if k not in ("viewport", "settle_ms", "retries", "states", "themes", "rtl_lang", "max_lanes_per_bench"):
                errs.append("capture: unknown key %r" % k)

    conc = cfg.get("concurrency", {})
    if not isinstance(conc, dict):
        errs.append("concurrency: must be a mapping")
    else:
        for k in ("per_workflow", "max_workflows"):
            if k in conc and conc[k] != "auto" and not (_is_int(conc[k]) and conc[k] >= 1):
                errs.append("concurrency.%s: 'auto' or an integer >= 1" % k)
        if "max_waiters_ratio" in conc and not (_is_num(conc["max_waiters_ratio"]) and 0 <= conc["max_waiters_ratio"] <= 1):
            errs.append("concurrency.max_waiters_ratio: number between 0 and 1")
        if "wait_cap_min" in conc and not (_is_int(conc["wait_cap_min"]) and conc["wait_cap_min"] >= 1):
            errs.append("concurrency.wait_cap_min: integer >= 1 (minutes)")
        for k in conc:
            if k not in ("per_workflow", "max_workflows", "max_waiters_ratio", "wait_cap_min"):
                errs.append("concurrency: unknown key %r" % k)

    models = cfg.get("models", {})
    if not isinstance(models, dict):
        errs.append("models: must be a mapping")
    else:
        if "default" in models and not isinstance(models["default"], str):
            errs.append("models.default: string")
        if "opus_units" in models:
            _str_list(errs, "models.opus_units", models["opus_units"])
        if "opus_effort" in models and models["opus_effort"] not in ("low", "medium", "high"):
            errs.append("models.opus_effort: low, medium or high")
        for k in models:
            if k not in ("default", "opus_units", "opus_effort"):
                errs.append("models: unknown key %r" % k)

    extra = cfg.get("surfaces_extra", [])
    if not isinstance(extra, list):
        errs.append("surfaces_extra: must be a list of {id, kind, route}")
    else:
        for i, s in enumerate(extra):
            if not (isinstance(s, dict) and all(isinstance(s.get(k), str) and s[k] for k in ("id", "kind", "route"))):
                errs.append("surfaces_extra[%d]: needs id, kind and route" % i)
    return errs, warns


def resolve(cfg, base_dir=".", cpus=None, ram_gb=None):
    """Fill defaults, resolve "auto" and make paths absolute. Input must be valid."""
    machine = machine_info(cpus, ram_gb)
    out = {k: cfg[k] for k in cfg}
    apps = [cfg["app"]] if "app" in cfg else list(cfg["apps"])
    out["apps"] = apps
    out["app"] = apps[0]
    out.setdefault("modules", [])
    out.setdefault("prefix", re.sub(r"[^a-z0-9]", "", apps[0].split("_")[0])[:16] or "app")
    out.setdefault("product", apps[0].replace("_", " "))
    out.setdefault("reference_app", None)
    out.setdefault("project_rules", [])
    out["root"] = os.path.normpath(os.path.join(base_dir, cfg.get("root", "./fbux-work")))
    version = cfg.get("target", {}).get("version", 16)
    out["target"] = {"version": version, "fallback": cfg.get("target", {}).get("fallback", 15 if version == 16 else None)}
    out["benches"] = {k: dict(v) for k, v in sorted(cfg.get("benches", {}).items())}
    login = {"user": "Administrator", "password_env": "FBUX_PASSWORD"}
    login.update(cfg.get("login", {}))
    out["login"] = login
    out["personas"] = [dict(p) for p in cfg.get("personas", DEFAULT_PERSONAS)]
    out.setdefault("role_persona", {})

    ids, labels, custom = [], {}, []
    for c in cfg.get("categories", DEFAULT_CATEGORIES):
        cid = c["id"] if isinstance(c, dict) else c
        ids.append(cid)
        labels[cid] = (c.get("label") if isinstance(c, dict) and c.get("label")
                       else DEFAULT_LABELS.get(cid, cid.replace("_", " ").capitalize()))
        if isinstance(c, dict) and cid not in DEFAULT_CATEGORIES:
            custom.append({"id": cid, "question": c["question"], "frequency": c.get("frequency", "")})
    if cfg.get("cycle_label") and "cycle_close" in labels:
        labels["cycle_close"] = cfg["cycle_label"]
    out["categories"], out["category_labels"], out["custom_categories"] = ids, labels, custom
    out.setdefault("cycle_label", labels.get("cycle_close", ""))

    cap = {"viewport": [1440, 900], "settle_ms": 1500, "retries": 3, "states": "auto",
           "themes": ["light", "dark"], "rtl_lang": "ar", "max_lanes_per_bench": 3}
    cap.update(cfg.get("capture", {}))
    out["capture"] = cap

    conc = {"per_workflow": "auto", "max_workflows": "auto", "max_waiters_ratio": 0.33, "wait_cap_min": 150}
    conc.update(cfg.get("concurrency", {}))
    if conc["per_workflow"] == "auto":
        conc["per_workflow"] = auto_per_workflow(machine["cpus"])
    if conc["max_workflows"] == "auto":
        conc["max_workflows"] = auto_max_workflows(machine["ram_gb"], conc["per_workflow"])
    out["concurrency"] = conc
    models = {"default": "default", "opus_units": ["synthesis", "lead", "review", "replan", "architect"],
              "opus_effort": "medium"}
    models.update(cfg.get("models", {}))
    out["models"] = models
    out.setdefault("surfaces_extra", [])
    out["machine"] = machine
    return out


def load(path, cpus=None, ram_gb=None):
    """Read, validate and resolve a config file. Raises ConfigError. Warnings are in result['warnings']."""
    raw = read_data(path)
    errs, warns = validate(raw)
    if errs:
        raise ConfigError(errs) from None
    res = resolve(raw, os.path.dirname(os.path.abspath(path)), cpus, ram_gb)
    res["warnings"] = warns
    return res


def dumps(obj, pretty=False):
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, indent=2 if pretty else None,
                      separators=None if pretty else (",", ":"))


def main(argv=None):
    ap = argparse.ArgumentParser(
        prog="fbux_config.py",
        description="Validate and resolve fbux.yaml. Prints the resolved config as sorted JSON; exit 2 on error.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name, hlp in (("check", "validate, resolve, print one JSON line"), ("show", "same, pretty printed")):
        p = sub.add_parser(name, help=hlp)
        p.add_argument("--config", required=True, help="path to fbux.yaml (or .json)")
        p.add_argument("--cpus", type=int, help="override CPU count for 'auto' rules")
        p.add_argument("--ram-gb", type=float, help="override RAM in GB for 'auto' rules")
        if name == "check":
            p.add_argument("--write", metavar="FILE", help="also write the resolved JSON to FILE (e.g. fbux.resolved.json)")
    args = ap.parse_args(argv)
    try:
        res = load(args.config, args.cpus, args.ram_gb)
    except ConfigError as exc:
        print(dumps({"ok": False, "errors": exc.errors}))
        for e in exc.errors:
            print("error: " + e, file=sys.stderr)
        return 2
    if args.cmd == "check" and args.write:
        try:
            os.makedirs(os.path.dirname(os.path.abspath(args.write)), exist_ok=True)
            with open(args.write, "w", encoding="utf-8") as fh:
                fh.write(dumps(res, pretty=True) + "\n")
        except OSError as exc:
            print("error: cannot write %s: %s" % (args.write, exc.strerror), file=sys.stderr)
            return 2
    for w in res["warnings"]:
        print("warning: " + w, file=sys.stderr)
    print(dumps(res, pretty=args.cmd == "show"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
