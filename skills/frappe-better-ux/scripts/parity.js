#!/usr/bin/env node
'use strict';
/**
 * parity.js - compare two screenshot folders (for example v15 vs v16, or before vs after).
 * Pairs files by relative path (recursive). Verdict per pair:
 *   identical    same size, zero differing pixels
 *   cosmetic     same size, differing pixel ratio <= --cosmetic-ratio (default 0.02)
 *   needs_review different size, larger diff, or PNG not decodable (an LLM or a person
 *                decides if it is functional; the script never claims "functional")
 *   only_a / only_b   file exists on one side only
 * Output: JSON to --out (default stdout), sorted keys. Exit 0 always unless --strict
 * is set (then 1 when any needs_review/only_*). Exit 2 on usage error.
 */
const fs = require('fs');
const path = require('path');
const lib = require('./pwlib');

const HELP = `usage: node parity.js --a DIR --b DIR [--out FILE] [--cosmetic-ratio 0.02] [--tolerance 8] [--strict]
  --a, --b            folders to compare (recursive, *.png)
  --cosmetic-ratio R  max share of differing pixels still called cosmetic (default 0.02)
  --tolerance N       per-channel delta ignored as anti-aliasing noise (default 8)
  --strict            exit 1 when any pair needs review or exists on one side only
  --out FILE          write the report there instead of stdout`;

function walk(dir, base = dir) {
  const out = [];
  for (const e of fs.readdirSync(dir, { withFileTypes: true })) {
    const p = path.join(dir, e.name);
    if (e.isDirectory()) out.push(...walk(p, base));
    else if (e.name.toLowerCase().endsWith('.png')) out.push(path.relative(base, p));
  }
  return out.sort();
}

function compare(dirA, dirB, { cosmeticRatio = 0.02, tolerance = 8 } = {}) {
  const A = new Set(walk(dirA)), B = new Set(walk(dirB));
  const names = [...new Set([...A, ...B])].sort();
  const pairs = [];
  for (const n of names) {
    if (!A.has(n)) { pairs.push({ file: n, verdict: 'only_b' }); continue; }
    if (!B.has(n)) { pairs.push({ file: n, verdict: 'only_a' }); continue; }
    const d = lib.diffPng(fs.readFileSync(path.join(dirA, n)), fs.readFileSync(path.join(dirB, n)), { tolerance });
    let verdict;
    if (!d.decoded || !d.same_size || d.diff_pixels === null) verdict = 'needs_review';
    else if (d.diff_pixels === 0) verdict = 'identical';
    else if (d.ratio <= cosmeticRatio) verdict = 'cosmetic';
    else verdict = 'needs_review';
    pairs.push({ file: n, verdict, a: d.a, b: d.b, diff_pixels: d.diff_pixels, ratio: d.ratio === null ? null : Math.round(d.ratio * 1e6) / 1e6 });
  }
  const counts = {};
  for (const p of pairs) counts[p.verdict] = (counts[p.verdict] || 0) + 1;
  return { a: dirA, b: dirB, counts, pairs };
}

if (require.main === module) {
  const args = lib.parseArgs(process.argv.slice(2), { bool: ['help', 'strict'] });
  if (args.help) { console.log(HELP); process.exit(0); }
  if (!args.a || !args.b || !fs.existsSync(args.a) || !fs.existsSync(args.b)) {
    process.stderr.write('need existing --a and --b folders\n\n' + HELP + '\n'); process.exit(2);
  }
  const rep = compare(args.a, args.b, { cosmeticRatio: Number(args['cosmetic-ratio'] || 0.02), tolerance: Number(args.tolerance || 8) });
  if (args.out) { lib.writeJson(args.out, rep); }
  process.stdout.write((args.out ? lib.stableLine({ counts: rep.counts, report: args.out }) : lib.stableJson(rep)).replace(/\n?$/, '\n'));
  const bad = (rep.counts.needs_review || 0) + (rep.counts.only_a || 0) + (rep.counts.only_b || 0);
  process.exit(args.strict && bad ? 1 : 0);
}
module.exports = { compare, walk };
