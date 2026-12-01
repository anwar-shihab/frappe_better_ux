#!/usr/bin/env python3
"""index_shots.py - build a static contact-sheet gallery from the screenshot register.

Reads the append-only register (JSON lines: ts, lane, path, title, state, version, optional
kind, theme, dir, phase) and writes one self-contained HTML page (images are linked by
relative path, no external assets). Grouped by lane, then version, then state order of the
register. Output is byte-stable: no timestamps, sorted groups, later register lines win.

A shot is labelled "Proposed design, not built" when its register line has state "proposed",
phase "proposed", proposed true, or its path contains a /proposed/ folder.

Compare mode (--compare BEFORE_DIR AFTER_DIR) adds a before/after table: files are paired by
relative path; one-sided files show as "new" or "removed".
"""
from __future__ import annotations

import argparse
import html
import json
import os
import sys
from pathlib import Path

PROPOSED_LABEL = "Proposed design, not built"

CSS = """
:root{--bg:#fff;--fg:#1f272e;--muted:#5b6670;--card:#f4f5f6;--line:#d9dde1;--accent:#2490ef;--warn:#b54708;--warnbg:#fef0c7}
@media (prefers-color-scheme:dark){:root:not([data-theme=light]){--bg:#171717;--fg:#e8eaec;--muted:#9aa3ab;--card:#232425;--line:#3a3d40;--accent:#70b6f5;--warn:#fec84b;--warnbg:#4e3a05}}
:root[data-theme=dark]{--bg:#171717;--fg:#e8eaec;--muted:#9aa3ab;--card:#232425;--line:#3a3d40;--accent:#70b6f5;--warn:#fec84b;--warnbg:#4e3a05}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--fg);font:15px/1.5 system-ui,sans-serif}
main{max-width:1280px;margin:0 auto;padding:16px}h1{font-size:1.4rem;margin:.2rem 0}h2{font-size:1.1rem;margin:0}
.muted{color:var(--muted)}input[type=search]{width:100%;max-width:420px;padding:8px;border:1px solid var(--line);border-radius:6px;background:var(--bg);color:var(--fg)}
details{border:1px solid var(--line);border-radius:8px;margin:12px 0;background:var(--card)}summary{cursor:pointer;padding:10px 12px;font-weight:600}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(220px,1fr));gap:12px;padding:12px}
figure{margin:0;background:var(--bg);border:1px solid var(--line);border-radius:6px;overflow:hidden}
figure img{width:100%;height:auto;display:block;border-bottom:1px solid var(--line)}figcaption{padding:6px 8px;font-size:.8rem;word-break:break-word}
.tag{display:inline-block;padding:0 6px;border-radius:10px;font-size:.7rem;border:1px solid var(--line);margin-right:4px}
.warn{background:var(--warnbg);color:var(--warn);border-color:var(--warn)}.ver{padding:0 12px;font-weight:600}
table{border-collapse:collapse;width:100%}td,th{border:1px solid var(--line);padding:6px;vertical-align:top;text-align:left;font-size:.85rem}
td img{max-width:100%;height:auto}.hide{display:none}
"""

JS = """
document.getElementById('q').addEventListener('input',function(e){var t=e.target.value.toLowerCase();
document.querySelectorAll('figure').forEach(function(f){f.classList.toggle('hide',t&&f.dataset.t.indexOf(t)<0)});});
"""


def read_register(path: Path) -> list[dict]:
    """Parse JSONL; later lines win per path. Bad lines are counted, not fatal."""
    latest: dict[str, dict] = {}
    order: list[str] = []
    bad = 0
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            rec = json.loads(line)
            p = rec["path"]
        except (ValueError, KeyError, TypeError):
            bad += 1
            continue
        if p not in latest:
            order.append(p)
        latest[p] = rec
    rows = [latest[p] for p in order]
    rows.append({"_bad_lines": bad}) if bad else None
    return rows


def is_proposed(rec: dict) -> bool:
    p = str(rec.get("path", "")).replace("\\", "/")
    return (rec.get("state") == "proposed" or rec.get("phase") == "proposed" or rec.get("proposed") is True
            or "/proposed/" in p)


def e(s) -> str:
    return html.escape(str(s if s is not None else ""), quote=True)


def resolve(path: str, root: Path) -> Path:
    p = Path(path)
    return p if p.is_absolute() else root / p


def rel(target: Path, out_dir: Path) -> str:
    return os.path.relpath(target, out_dir).replace(os.sep, "/")


def figure(rec: dict, root: Path, out_dir: Path) -> str:
    src = rel(resolve(rec["path"], root), out_dir)
    tags = []
    if is_proposed(rec):
        tags.append(f'<span class="tag warn">{PROPOSED_LABEL}</span>')
    for key in ("theme", "dir", "phase"):
        v = rec.get(key)
        if v and v not in ("light", "ltr", "before", "proposed"):
            tags.append(f'<span class="tag">{e(v)}</span>')
    title = rec.get("title") or rec.get("state") or Path(rec["path"]).name
    hay = " ".join(str(rec.get(k, "")) for k in ("lane", "title", "state", "version", "theme", "dir")).lower()
    return (f'<figure data-t="{e(hay)}"><a href="{e(src)}"><img loading="lazy" src="{e(src)}" alt="{e(title)}"></a>'
            f'<figcaption>{"".join(tags)}<strong>{e(rec.get("state", ""))}</strong><br>{e(title)}</figcaption></figure>')


def gallery(rows: list[dict], root: Path, out_dir: Path) -> tuple[str, dict]:
    stats = {"shots": 0, "missing": 0, "proposed": 0, "lanes": 0}
    lanes: dict[str, dict[str, list[dict]]] = {}
    for r in rows:
        if "_bad_lines" in r:
            stats["bad_lines"] = r["_bad_lines"]
            continue
        if not resolve(r["path"], root).exists():
            stats["missing"] += 1
            continue
        stats["shots"] += 1
        stats["proposed"] += is_proposed(r)
        lanes.setdefault(str(r.get("lane", "unknown")), {}).setdefault(str(r.get("version", "")), []).append(r)
    stats["lanes"] = len(lanes)
    parts = []
    for lane in sorted(lanes):
        n = sum(len(v) for v in lanes[lane].values())
        parts.append(f'<details open><summary>{e(lane)} <span class="muted">({n})</span></summary>')
        for ver in sorted(lanes[lane]):
            parts.append(f'<div class="ver muted">{e(ver) or "no version"}</div><div class="grid">')
            parts.extend(figure(r, root, out_dir) for r in lanes[lane][ver])
            parts.append("</div>")
        parts.append("</details>")
    summary = f'{stats["shots"]} screenshots in {stats["lanes"]} lanes' + (f', {stats["proposed"]} proposed' if stats["proposed"] else "")
    return f'<p class="muted">{e(summary)}</p>' + "".join(parts), stats


def walk_pngs(d: Path) -> dict[str, Path]:
    return {p.relative_to(d).as_posix(): p for p in sorted(d.rglob("*.png"))}


def compare_html(before: Path, after: Path, out_dir: Path) -> tuple[str, dict]:
    b, a = walk_pngs(before), walk_pngs(after)
    names = sorted(set(a) | set(b))
    rows = []
    for n in names:
        cell_b = f'<img loading="lazy" src="{e(rel(b[n], out_dir))}" alt="before {e(n)}">' if n in b else '<span class="muted">new</span>'
        cell_a = f'<img loading="lazy" src="{e(rel(a[n], out_dir))}" alt="after {e(n)}">' if n in a else '<span class="muted">removed</span>'
        rows.append(f"<tr><td>{e(n)}</td><td>{cell_b}</td><td>{cell_a}</td></tr>")
    body = ("<h2>Before and after</h2><table><tr><th>File</th><th>Before</th><th>After</th></tr>" + "".join(rows) + "</table>")
    return body, {"pairs": sum(1 for n in names if n in a and n in b), "new": sum(1 for n in names if n not in b),
                  "removed": sum(1 for n in names if n not in a)}


def page(title: str, body: str, extra: str = "") -> str:
    return ("<!doctype html><html lang=\"en\"><head><meta charset=\"utf-8\">"
            "<meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">"
            f"<title>{e(title)}</title><style>{CSS}</style></head><body><main><h1>{e(title)}</h1>"
            "<p><input id=\"q\" type=\"search\" placeholder=\"Filter by lane, state, title, theme\"></p>"
            f"{body}{extra}</main><script>{JS}</script></body></html>\n")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Static gallery of registered screenshots.", epilog=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--register", required=True, help="screenshots.jsonl")
    ap.add_argument("--out", required=True, help="index.html to write")
    ap.add_argument("--root", help="base for relative paths in the register (default: parent of the register folder)")
    ap.add_argument("--title", default="Screenshots")
    ap.add_argument("--compare", nargs=2, metavar=("BEFORE_DIR", "AFTER_DIR"), help="add a before/after table")
    ap.add_argument("--dry-run", action="store_true", help="print the summary, write nothing")
    a = ap.parse_args(argv)
    reg = Path(a.register)
    if not reg.is_file():
        print(f"error: register not found: {reg}", file=sys.stderr)
        return 2
    root = Path(a.root) if a.root else reg.resolve().parent.parent
    out = Path(a.out)
    out_dir = out.resolve().parent
    rows = read_register(reg)
    body, stats = gallery(rows, root.resolve(), out_dir)
    extra = ""
    if a.compare:
        b, af = Path(a.compare[0]), Path(a.compare[1])
        if not b.is_dir() or not af.is_dir():
            print("error: --compare needs two existing folders", file=sys.stderr)
            return 2
        extra, cstats = compare_html(b.resolve(), af.resolve(), out_dir)
        stats["compare"] = cstats
    doc = page(a.title, body, extra)
    if not a.dry_run:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(doc, encoding="utf-8")
    print(json.dumps({"out": str(out), "dry_run": a.dry_run, **stats}, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
