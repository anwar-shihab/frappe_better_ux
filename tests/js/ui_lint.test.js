'use strict';
/* Tests for skills/frappe-better-ux/scripts/ui_lint.js. Needs Playwright with a Chromium build; the browser tests skip
 * themselves when it is missing. Run: node --test tests/js/ui_lint.test.js */
const test = require('node:test');
const assert = require('node:assert');
const path = require('node:path');
const fs = require('node:fs');
const os = require('node:os');
const { spawnSync } = require('node:child_process');

const ROOT = path.resolve(__dirname, '..', '..');
const SCRIPT = path.join(ROOT, 'skills', 'frappe-better-ux', 'scripts', 'ui_lint.js');
const FIX = path.join(ROOT, 'tests', 'fixtures', 'ui_lint');
const lint = require(SCRIPT);

function browserSkip() {
  let chromium;
  try { ({ chromium } = require('playwright')); } catch (e) { return 'playwright not installed (set NODE_PATH)'; }
  try { const p = chromium.executablePath(); if (!p || !fs.existsSync(p)) return 'chromium not installed'; } catch (e) { return 'chromium not installed'; }
  return false;
}
const SKIP = browserSkip();
const base = { mocks: FIX, rules: path.resolve(path.dirname(SCRIPT), 'ui_lint_rules.json'), spec: null, prefix: null, sets: [], themes: ['light', 'dark'], dirs: ['ltr', 'rtl'], files: [], urls: null, concurrency: 2, quiet: true, root: null };
const cli = (...args) => spawnSync(process.execPath, [SCRIPT, ...args], { encoding: 'utf8' });

test('contrast helper', () => {
  assert.ok(lint.contrast([0, 0, 0], [255, 255, 255]) > 20.9);
  assert.ok(lint.contrast([187, 187, 187], [255, 255, 255]) < 2);
});

test('--help exits 0 and lists the main options', () => {
  const r = cli('--help');
  assert.strictEqual(r.status, 0);
  for (const flag of ['--mocks', '--prefix', '--rules', '--set', '--out', '--filter']) assert.ok(r.stdout.includes(flag), flag);
});

test('unknown option is a usage error (exit 2)', () => { assert.strictEqual(cli('--definitely-not-a-flag').status, 2); });

test('rules: {prefix} is replaced, --set overrides allowed sets', () => {
  const rules = lint.loadRules(base.rules, null, 'acme', [['R1.heights', [30]], ['R9.text', 7]]);
  assert.strictEqual(rules.classPrefix, 'acme');
  assert.ok(rules.selectors.control.includes('.acme-btn'));
  assert.ok(!JSON.stringify(rules).includes('{prefix}'));
  assert.deepStrictEqual(rules.R1.heights, [30]);
  assert.strictEqual(rules.R9.text, 7);
});

test('rules: a json ui-lint block in a spec is merged', () => {
  const f = path.join(os.tmpdir(), `ui-lint-spec-${process.pid}.md`);
  fs.writeFileSync(f, 'Spec\n\n```json ui-lint\n{ "R21": { "radius": [4] } }\n```\n');
  try { assert.deepStrictEqual(lint.loadRules(base.rules, f, null, []).R21.radius, [4]); } finally { fs.unlinkSync(f); }
});

test('no app-specific terms in the shipped lint and rules', () => {
  const dir = path.dirname(SCRIPT);
  for (const f of ['ui_lint.js', 'ui_lint_rules.json']) assert.ok(!new RegExp('u' + 'ae', 'i').test(fs.readFileSync(path.join(dir, f), 'utf8')), f);
});

test('clean fixture has no error-level findings (light, dark, ltr, rtl)', { skip: SKIP }, async () => {
  const r = await lint.runLint({ ...base, files: ['good.html'] });
  assert.deepStrictEqual(r.errors, []);
  assert.strictEqual(r.runs.length, 4);
  assert.deepStrictEqual(r.findings.filter((f) => f.severity === 'error').map((f) => `${f.rule}.${f.sub} ${f.selector} ${f.message}`), []);
});

test('tiny fixture: wrapping button, two primaries, low-contrast text', { skip: SKIP }, async () => {
  const r = await lint.runLint({ ...base, files: ['tiny.html'] });
  assert.deepStrictEqual(r.errors, []);
  const has = (rule, sub, sel) => r.findings.some((f) => f.rule === rule && (!sub || f.sub === sub) && (!sel || f.selector.includes(sel)) && f.severity === 'error');
  assert.ok(has('R2', 'wraps', '#wrap'), 'wrapping button');
  assert.ok(has('R3', 'region'), 'two primaries in one region');
  assert.ok(has('R9'), 'low-contrast text');
});

test('defective fixture trips every rule', { skip: SKIP }, async () => {
  const r = await lint.runLint({ ...base, files: ['bad.html'] });
  assert.deepStrictEqual(r.errors, []);
  const got = new Set(r.findings.map((f) => f.rule));
  for (const rule of ['R1', 'R2', 'R3', 'R4', 'R5', 'R6', 'R7', 'R8', 'R9', 'R10', 'R11', 'R12', 'R13', 'R14', 'R15', 'R16', 'R17', 'R19', 'R20', 'R21']) assert.ok(got.has(rule), `missing ${rule}; got ${[...got].sort()}`);
  const has = (rule, sub, sel) => r.findings.some((f) => f.rule === rule && (!sub || f.sub === sub) && (!sel || f.selector.includes(sel)));
  assert.ok(has('R6', 'aria-label', '#nolabel'));
  assert.ok(has('R14', null, '#nofocus'));
  assert.ok(has('R16', null, '#lnk'));
  assert.ok(has('R19', 'no-hierarchy'));
});

test('report is deterministic and sorted, whatever the concurrency', { skip: SKIP }, async () => {
  const a = await lint.runLint({ ...base, files: ['bad.html'], concurrency: 1 });
  const b = await lint.runLint({ ...base, files: ['bad.html'], concurrency: 3 });
  assert.strictEqual(JSON.stringify(a), JSON.stringify(b));
  assert.ok(!/\d{4}-\d{2}-\d{2}T/.test(JSON.stringify(a)), 'no timestamps');
});

test('CLI: exit 1 on errors, exit 0 when clean, report files written', { skip: SKIP }, () => {
  const out = fs.mkdtempSync(path.join(os.tmpdir(), 'ui-lint-'));
  try {
    const bad = cli('--mocks', FIX, '--filter', 'tiny.html', '--out', path.join(out, 'bad.json'), '--quiet');
    assert.strictEqual(bad.status, 1, bad.stderr);
    assert.ok(fs.existsSync(path.join(out, 'bad.json')) && fs.existsSync(path.join(out, 'bad.md')));
    const good = cli('--mocks', FIX, '--filter', 'good.html', '--out', path.join(out, 'good.json'), '--quiet');
    assert.strictEqual(good.status, 0, good.stdout + good.stderr);
    const rep = JSON.parse(fs.readFileSync(path.join(out, 'bad.json'), 'utf8'));
    assert.deepStrictEqual(rep.findings.map((f) => f.file), rep.findings.map((f) => f.file).slice().sort());
  } finally { fs.rmSync(out, { recursive: true, force: true }); }
});

test('--set changes the allowed heights', { skip: SKIP }, async () => {
  const rules = { ...base, files: ['good.html'], sets: [['R1.heights', [40]]] };
  const r = await lint.runLint(rules);
  assert.ok(r.findings.some((f) => f.rule === 'R1' && f.severity === 'error'));
});
