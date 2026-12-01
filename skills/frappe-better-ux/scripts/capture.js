#!/usr/bin/env node
'use strict';
/**
 * capture.js - plan-driven Playwright capture of Frappe desk screens.
 *
 * Reads a plan (from plan_states.py), logs in through the API, visits every step,
 * applies its actions, shoots a PNG, extracts metadata with hooks, and writes:
 *   <root>/screens/real/<lane>/<ver>/<lane>_<NN>_<state>[__dark|__rtl].png
 *   <root>/inventory/rendered.<ver>.<lane>.json        what the DOM said, per step
 *   <root>/inventory/created.<lane>.jsonl              throwaway docs (for cleanup.js)
 *   <root>/status/screenshots.jsonl                    append-only register
 * Existing PNGs are skipped (resume); use --force to redo. One JSON summary line
 * on stdout. Exit 0 ok, 1 some step failed, 2 usage or config error.
 */
const fs = require('fs');
const path = require('path');
const lib = require('./pwlib');

const HELP = `usage: node capture.js --resolved R.json --plan P.json --version v16 --lane L [options]

required
  --resolved FILE     resolved config JSON (fbux.resolved.json). Optional if --base-url is given.
  --plan FILE         plan JSON from plan_states.py
  --version v16|v15   which bench entry of the config to use
  --lane ID           lane id from the plan (use --list-lanes to see them)

options
  --only 6,9,12-14    capture only these step numbers (NN)
  --theme dark        capture only steps that declare this theme; files get __dark
  --dir rtl           capture only steps that declare this direction; files get __rtl
  --all-variants      base shot plus every declared theme and direction variant
  --force             re-shoot even when the PNG already exists
  --dry-run           print the planned files as JSON, start no browser, write nothing
  --root DIR          run workspace (default: config root)
  --out-dir DIR       override PNG folder (default root/screens/real/LANE/VER, or screens/after/... for plan phase "after")
  --register FILE     register JSONL (default root/status/screenshots.jsonl)
  --base-url URL      use instead of config benches.<ver>.url (smoke tests, stubs)
  --user NAME         login user (default config login.user)
  --now ISO           fixed timestamp for register lines (also env FBUX_NOW)
  --list-lanes        print lane ids and step counts, then exit
  --help

environment
  NODE_PATH           must contain the folder with "playwright"
  FBUX_PASSWORD       login password (name set by config login.password_env)
`;

function die(msg, code = 2) { process.stderr.write(msg + '\n'); process.exit(code); }

function loadJson(file, what) {
  try { return JSON.parse(fs.readFileSync(file, 'utf8')); } catch (e) { return die(`cannot read ${what} ${file}: ${e.message}`); }
}

/** The files one step would produce: [{variant, theme, dir, suffix, file}] */
function variantsFor(step, args) {
  const themes = step.themes || [], dirs = step.dirs || [];
  const out = [];
  if (args.theme) { if (themes.includes(args.theme)) out.push({ theme: args.theme, dir: null, suffix: args.theme }); return out; }
  if (args.dir) { if (dirs.includes(args.dir)) out.push({ theme: null, dir: args.dir, suffix: args.dir }); return out; }
  out.push({ theme: null, dir: null, suffix: '' });
  if (args['all-variants']) {
    for (const t of themes) if (t !== 'light') out.push({ theme: t, dir: null, suffix: t });
    for (const d of dirs) if (d !== 'ltr') out.push({ theme: null, dir: d, suffix: d });
  }
  return out;
}

function planFiles(plan, laneId, version, args, outDir) {
  const lane = (plan.lanes || []).find((l) => l.id === laneId);
  if (!lane) return die(`lane not in plan: ${laneId}. Lanes: ${(plan.lanes || []).map((l) => l.id).join(', ')}`);
  const only = lib.parseOnly(args.only);
  const items = [];
  for (const step of lane.steps || []) {
    if (only && !only.includes(step.n)) continue;
    if (step.versions && !step.versions.includes(version)) continue;
    for (const v of variantsFor(step, args)) {
      const name = lib.shotName({ lane: lane.id, n: step.n, state: step.state, suffix: v.suffix });
      items.push({ step, variant: v, name, file: path.join(outDir, name) });
    }
  }
  return { lane, items };
}

async function main() {
  const args = lib.parseArgs(process.argv.slice(2), { bool: ['dry-run', 'force', 'help', 'all-variants', 'list-lanes'] });
  if (args.help) { process.stdout.write(HELP); return 0; }
  if (!args.plan) return die('missing --plan\n\n' + HELP);
  const plan = loadJson(args.plan, 'plan');
  if (args['list-lanes']) {
    process.stdout.write(lib.stableLine({ lanes: (plan.lanes || []).map((l) => ({ id: l.id, steps: (l.steps || []).length })) }) + '\n');
    return 0;
  }
  if (!args.version) return die('missing --version');
  if (!args.lane) return die('missing --lane (see --list-lanes)');
  const resolved = args.resolved ? loadJson(args.resolved, 'resolved config') : {};
  if (!args.resolved && !args['base-url']) return die('give --resolved or --base-url');
  const cfg = lib.normalizeConfig(resolved, args.version, { baseUrl: args['base-url'], root: args.root, user: args.user });
  if (!cfg.base) return die(`no URL for ${args.version}: set benches.${args.version}.url or pass --base-url`);

  const phase = plan.phase === 'after' ? 'after' : 'before';
  const outDir = path.resolve(args['out-dir'] || path.join(cfg.root, phase === 'after' ? 'screens/after' : 'screens/real', args.lane, args.version));
  const registerFile = path.resolve(args.register || path.join(cfg.root, 'status/screenshots.jsonl'));
  const tag = phase === 'after' ? 'rendered.after' : 'rendered';
  const renderedFile = path.join(cfg.root, 'inventory', `${tag}.${args.version}.${args.lane}.json`);
  const createdFile = path.join(cfg.root, 'inventory', `created.${args.lane}.jsonl`);
  const now = args.now || undefined;

  const { lane, items } = planFiles(plan, args.lane, args.version, args, outDir);
  const todo = items.map((it) => ({ ...it, exists: fs.existsSync(it.file) }));

  if (args['dry-run']) {
    process.stdout.write(lib.stableLine({
      dry_run: true, lane: lane.id, version: args.version, out_dir: outDir,
      files: todo.map((t) => ({ file: t.name, n: t.step.n, state: t.step.state, url: t.step.url, exists: t.exists, will_skip: t.exists && !args.force })),
    }) + '\n');
    return 0;
  }

  let hooks;
  try { hooks = lib.loadHooks(cfg.hooksFile); } catch (e) { return die(`cannot load hooks file: ${e.message}`); }
  const ignore = cfg.ignoreConsole.map((s) => new RegExp(s, 'i'));
  const errRe = new RegExp(cfg.errorRegex, 'i');

  let rendered = { lane: lane.id, version: args.version, phase, steps: {} };
  if (fs.existsSync(renderedFile)) { try { rendered = JSON.parse(fs.readFileSync(renderedFile, 'utf8')); } catch (e) { /* start fresh */ } }
  rendered.steps = rendered.steps || {};

  const summary = { lane: lane.id, version: args.version, planned: todo.length, captured: 0, skipped: 0, failed: 0, errors: [] };
  const sess = new lib.Session(cfg);
  const onCreated = (rec) => lib.appendJsonl(createdFile, rec);

  try {
    for (const it of todo) {
      if (it.exists && !args.force) { summary.skipped++; continue; }
      const { step, variant } = it;
      const key = `${String(step.n).padStart(2, '0')}${variant.suffix ? '__' + variant.suffix : ''}`;
      try {
        await sess.step(`${lane.id}#${step.n}`, async (s) => {
          const entry = { state: step.state, file: it.name, title: step.title || step.state, url: step.url, errors: [], meta: {} };
          const vp = step.viewport ? { width: step.viewport[0], height: step.viewport[1] } : cfg.viewport;
          await s.page.setViewportSize(vp);
          await lib.go(s.page, cfg, step.url, { waitFor: step.wait_for });
          for (const act of step.actions || []) await lib.runAction(s, act, { onCreated });
          await lib.applyTheme(s.page, variant.theme);
          await lib.applyDir(s.page, variant.dir);
          // metadata hooks: page_meta always, then the step's own list
          const wanted = [{ hook: 'page_meta' }, ...(step.collect || [])];
          for (const w of wanted) {
            const fn = hooks[w.hook];
            if (!fn) { entry.errors.push(`unknown hook ${w.hook}`); continue; }
            try { entry.meta[w.as || w.hook] = await fn(s.page, w, cfg); } catch (e) { entry.errors.push(`hook ${w.hook}: ${String(e.message).slice(0, 200)}`); }
          }
          const bodyText = await s.page.innerText('body').catch(() => '');
          entry.final_url = s.page.url().replace(cfg.base, '');
          const ev = s.events;
          entry.pageerrors = ev.pageerrors;
          entry.console_errors = ev.console.filter((m) => !ignore.some((r) => r.test(m)));
          entry.dialogs = ev.dialogs;
          entry.http_errors = ev.failed_requests;
          entry.http_404 = ev.not_found;
          if (/\/login\b/.test(entry.final_url) && !/\/login\b/.test(step.url)) entry.errors.push('redirected to login');
          if (errRe.test(bodyText.slice(0, 4000))) entry.errors.push(`page text matches /${cfg.errorRegex}/`);
          await lib.shoot(s.page, it.file, { fullPage: !!step.full_page, selector: step.clip_selector || null });
          lib.register(registerFile, {
            lane: lane.id, path: it.file, title: entry.title, state: step.state, version: args.version,
            kind: step.kind || null, theme: variant.theme || 'light', dir: variant.dir || 'ltr', phase,
          }, now);
          rendered.steps[key] = entry;
          summary.captured++;
        }, { onFail: (name, a, e) => process.stderr.write(`retry ${name} attempt ${a}: ${String(e.message).slice(0, 160)}\n`) });
      } catch (e) {
        summary.failed++;
        const msg = String(e.message).split('\n')[0].slice(0, 300);
        summary.errors.push({ step: step.n, state: step.state, error: msg });
        rendered.steps[key] = { state: step.state, file: it.name, url: step.url, error: msg };
      }
    }
  } finally {
    await sess.close();
    lib.writeJson(renderedFile, rendered);
  }
  process.stdout.write(lib.stableLine(summary) + '\n');
  return summary.failed > 0 ? 1 : 0;
}

if (require.main === module) {
  main().then((c) => process.exit(c)).catch((e) => {
    if (e && e.code === 'NO_PLAYWRIGHT') die(e.message, 2);
    die('FATAL ' + (e && e.stack ? e.stack : e), 1);
  });
}
module.exports = { variantsFor, planFiles };
