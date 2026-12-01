#!/usr/bin/env python3
"""Paste ONE css, ONE js and ONE html source into every Custom HTML Block fixture.

Why: a Custom HTML Block renders in a shadow root, so page CSS does not reach it. The CSS and JS must be
copied into each block. Keeping one source and a build step makes the copies identical; --check is the test.

Usage:
  build_blocks.py [--src DIR] [--blocks FILE ...]            write the sources into the block files
  build_blocks.py --check [--src DIR] [--blocks FILE ...]    exit 1 when a block file differs from the sources
Default --src is the `src` folder next to this script; default --blocks is ../custom_html_block.json.
Block files are JSON with the fields html, script, style (a Custom HTML Block fixture). Output is sorted, indented
with 2 spaces, UTF-8, trailing newline; running twice gives the same bytes. Exit codes: 0 ok, 1 differs, 2 usage error.
"""
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
FIELDS = {"html": "block.html", "script": "block.js", "style": "block.css"}


def read_sources(src):
    out = {}
    for field, name in FIELDS.items():
        with open(os.path.join(src, name), encoding="utf-8") as fh:
            out[field] = fh.read()
    return out


def dump(doc):
    return json.dumps(doc, indent=2, sort_keys=True, ensure_ascii=False) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--src", default=os.path.join(HERE, "src"))
    ap.add_argument("--blocks", nargs="+", default=[os.path.join(HERE, "..", "custom_html_block.json")])
    ap.add_argument("--check", action="store_true", help="do not write; exit 1 if any block differs")
    args = ap.parse_args(argv)
    try:
        sources = read_sources(args.src)
    except OSError as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, sort_keys=True))
        return 2
    differs = []
    for path in sorted(args.blocks):
        try:
            with open(path, encoding="utf-8") as fh:
                doc = json.load(fh)
        except (OSError, ValueError) as exc:
            print(json.dumps({"ok": False, "error": "%s: %s" % (path, exc)}, sort_keys=True))
            return 2
        new = dict(doc, **sources)
        if new != doc:
            differs.append(path)
            if not args.check:
                with open(path, "w", encoding="utf-8") as fh:
                    fh.write(dump(new))
    ok = not (args.check and differs)
    print(json.dumps({"ok": ok, "blocks": len(args.blocks), "differs": [os.path.basename(p) for p in differs],
                      "mode": "check" if args.check else "write"}, sort_keys=True))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
