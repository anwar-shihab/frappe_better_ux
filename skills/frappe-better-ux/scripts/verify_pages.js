#!/usr/bin/env node
'use strict';
/**
 * verify_pages.js - gate for "no blank, login or Traceback screen".
 *
 * Mode A (pages): visit URLs, collect page errors, console errors, dialogs, 5xx
 *   responses, login redirects, and body text matching the error regex.
 * Mode B (shots): check PNG files for blank (small file or one colour).
 * Writes reports/verify.json (sorted keys). Exit 0 clean, 1 findings, 2 usage.
 */
const fs = require('fs');
const path = require('path');
const lib = require('./pwlib');

const HELP = `usage: node verify_pages.js [--resolved R.json | --base-url URL] --version v16 (--urls FILE | --plan P.json) [options]
       node verify_pages.js --shots DIR [--min-bytes 8192]          (PNG blank check only, no browser)

  --urls FILE        one URL path per line (# comments allowed)
  --plan FILE        take every distinct step URL of the plan (filtered by --lane, --version)
  --lane ID          limit --plan to one lane
  --shots DIR        also check every *.png under DIR (recursive) for blank files
  --min-bytes N      blank threshold in bytes (default config capture.min_png_bytes or 8192)
  --out FILE         report path (default root/reports/verify.json)
  --root DIR, --user NAME, --base-url URL   as in capture.js
  --help
exit: 0 no findings, 1 findings, 2 usage or config error`;

function die(m, c = 2) { process.stderr.write(m + '\n'); process.exit(c); }

function walkPngs(dir) {
  const out = [];
  for (const e of fs.readdirSync(dir, { withFileTypes: true })) {
    const p = path.join(dir, e.name);
    if (e.isDirectory()) out.push(...walkPngs(p));
    else if (e.name.toLowerCase().endsWith('.png')) out.push(p);
  }
  return out.sort();
}

function urlsFromPlan(plan, version, lane) {
  const set = new Set();
  for (const l of plan.lanes || []) {
    if (lane && l.id !== lane) continue;
    for (const s of l.steps || []) if (!s.versions || s.versions.includes(version)) set.add(s.url);
  }
  return [...set].sort();
}

async function main() {
  const args = lib.parseArgs(process.argv.slice(2), { bool: ['help'] });
  if (args.help) { console.log(HELP); return 0; }
  const resolved = args.resolved ? JSON.parse(fs.readFileSync(args.resolved, 'utf8')) : {};
  const version = args.version || 'v16';
  const cfg = lib.normalizeConfig(resolved, version, { baseUrl: args['base-url'], root: args.root, user: args.user });
  const minBytes = Number(args['min-bytes'] || cfg.minPngBytes);
  const report = { version, pages: [], shots: [], summary: {} };

  let urls = [];
  if (args.urls) urls = fs.readFileSync(args.urls, 'utf8').split('\n').map((s) => s.trim()).filter((s) => s && !s.startsWith('#'));
  else if (args.plan) urls = urlsFromPlan(JSON.parse(fs.readFileSync(args.plan, 'utf8')), version, args.lane);
  if (!urls.length && !args.shots) return die('nothing to verify: give --urls, --plan or --shots\n\n' + HELP);

  if (args.shots) {
    if (!fs.existsSync(args.shots)) return die(`no such folder: ${args.shots}`);
    for (const f of walkPngs(args.shots)) {
      const b = fs.readFileSync(f);
      const r = lib.isBlankPng(b, { minBytes });
      report.shots.push({ file: path.relative(args.shots, f), bytes: b.length, blank: r.blank, reason: r.reason });
    }
  }

  if (urls.length) {
    if (!cfg.base) return die('no base URL: use --resolved or --base-url');
    const ignore = cfg.ignoreConsole.map((s) => new RegExp(s, 'i'));
    const errRe = new RegExp(cfg.errorRegex, 'i');
    const sess = new lib.Session(cfg);
    try {
      for (const u of urls) {
        const rec = { url: u, problems: [] };
        try {
          await sess.step(`verify ${u}`, async (s) => {
            rec.problems = [];
            await lib.go(s.page, cfg, u);
            const text = await s.page.innerText('body').catch(() => '');
            const final = s.page.url().replace(cfg.base, '');
            rec.final_url = final;
            if (/\/login\b/.test(final) && !/\/login\b/.test(u)) rec.problems.push('redirected to login');
            if (errRe.test(text.slice(0, 4000))) rec.problems.push(`body matches /${cfg.errorRegex}/`);
            for (const e of s.events.pageerrors) rec.problems.push('pageerror: ' + e);
            for (const m of s.events.console) if (!ignore.some((r) => r.test(m))) rec.problems.push('console: ' + m);
            for (const d of s.events.dialogs) rec.problems.push('dialog: ' + d);
            for (const x of s.events.failed_requests) rec.problems.push('http: ' + x);
            rec.not_found = [...new Set(s.events.not_found)].sort();
          });
        } catch (e) { rec.problems.push('navigation failed: ' + String(e.message).split('\n')[0].slice(0, 200)); }
        rec.problems = [...new Set(rec.problems)].sort();
        report.pages.push(rec);
      }
    } finally { await sess.close(); }
  }

  const badPages = report.pages.filter((p) => p.problems.length).length;
  const badShots = report.shots.filter((s) => s.blank).length;
  report.summary = { pages_checked: report.pages.length, pages_with_problems: badPages, shots_checked: report.shots.length, blank_shots: badShots };
  const out = path.resolve(args.out || path.join(cfg.root, 'reports/verify.json'));
  lib.writeJson(out, report);
  process.stdout.write(lib.stableLine({ ...report.summary, report: out }) + '\n');
  return badPages + badShots > 0 ? 1 : 0;
}

if (require.main === module) {
  main().then((c) => process.exit(c)).catch((e) => {
    if (e && e.code === 'NO_PLAYWRIGHT') die(e.message, 2);
    die('FATAL ' + (e && e.stack ? e.stack : e), 1);
  });
}
module.exports = { walkPngs, urlsFromPlan };
