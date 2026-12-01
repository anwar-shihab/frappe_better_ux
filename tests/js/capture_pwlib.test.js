'use strict';
const test = require('node:test');
const assert = require('node:assert');
const fs = require('fs');
const os = require('os');
const path = require('path');
const { spawnSync } = require('child_process');
const lib = require('../../skills/frappe-better-ux/scripts/pwlib');
const cap = require('../../skills/frappe-better-ux/scripts/capture');
const cleanup = require('../../skills/frappe-better-ux/scripts/cleanup');
const parity = require('../../skills/frappe-better-ux/scripts/parity');
const { makePng } = require('./capture_helpers');

const SCRIPTS = path.resolve(__dirname, '../../skills/frappe-better-ux/scripts');

test('slug and shotName are stable', () => {
  assert.strictEqual(lib.slug('Sales Invoice (draft)'), 'sales_invoice_draft');
  assert.strictEqual(lib.slug('  '), 'x');
  assert.strictEqual(lib.shotName({ lane: 'day_to_day_forms', n: 3, state: 'New, Empty' }), 'day_to_day_forms_03_new_empty.png');
  assert.strictEqual(lib.shotName({ lane: 'a', n: 12, state: 's', suffix: 'dark' }), 'a_12_s__dark.png');
});

test('parseOnly handles lists and ranges', () => {
  assert.deepStrictEqual(lib.parseOnly('6,9,12-14'), [6, 9, 12, 13, 14]);
  assert.strictEqual(lib.parseOnly(undefined), null);
  assert.throws(() => lib.parseOnly('x'));
});

test('withRetry retries then succeeds, then throws after the limit', async () => {
  const waits = [];
  let calls = 0;
  const ok = await lib.withRetry(async () => { if (++calls < 3) throw new Error('boom'); return 'fine'; },
    { tries: 3, backoffMs: 10, sleepFn: async (ms) => waits.push(ms) });
  assert.strictEqual(ok, 'fine');
  assert.deepStrictEqual(waits, [10, 20]);
  calls = 0;
  await assert.rejects(lib.withRetry(async () => { calls++; throw new Error('always'); }, { tries: 2, sleepFn: async () => {} }), /always/);
  assert.strictEqual(calls, 2);
});

test('stableJson sorts keys recursively', () => {
  assert.strictEqual(lib.stableJson({ b: 1, a: { d: 1, c: 2 } }, 0), '{"a":{"c":2,"d":1},"b":1}\n');
});

test('normalizeConfig defaults and overrides', () => {
  const c = lib.normalizeConfig({ prefix: 'acme', benches: { v16: { url: 'http://x.localhost:8000/' } }, capture: { viewport: [1000, 700] } }, 'v16');
  assert.strictEqual(c.base, 'http://x.localhost:8000');
  assert.deepStrictEqual(c.viewport, { width: 1000, height: 700 });
  assert.strictEqual(c.retries, 3);
  assert.strictEqual(lib.throwawayPrefix(c.prefix), 'ZZ acme Tmp');
});

test('blank PNG detection: small, flat colour, real content', () => {
  const flat = makePng(200, 200, () => [255, 255, 255], { padBytes: 9000 });
  assert.strictEqual(lib.isBlankPng(flat).reason, 'single colour');
  const tiny = makePng(4, 4, (x, y) => [x * 40, y * 40, 0]);
  assert.match(lib.isBlankPng(tiny).reason, /smaller than/);
  const real = makePng(200, 200, (x, y) => [(x * 7) & 255, (y * 13) & 255, (x ^ y) & 255]);
  assert.strictEqual(lib.isBlankPng(real).blank, false);
  assert.strictEqual(lib.isBlankPng(Buffer.from('nope')).blank, true);
});

test('diffPng counts differing pixels and respects tolerance', () => {
  const a = makePng(20, 20, () => [10, 10, 10]);
  const b = makePng(20, 20, (x) => (x < 5 ? [200, 10, 10] : [10, 10, 10]));
  const c = makePng(20, 20, () => [12, 10, 10]);
  assert.strictEqual(lib.diffPng(a, a).diff_pixels, 0);
  assert.strictEqual(lib.diffPng(a, b).diff_pixels, 100);
  assert.strictEqual(lib.diffPng(a, c, { tolerance: 8 }).diff_pixels, 0);
  assert.strictEqual(lib.diffPng(a, makePng(10, 10, () => [0, 0, 0])).same_size, false);
});

test('parity.compare verdicts', () => {
  const d = fs.mkdtempSync(path.join(os.tmpdir(), 'fbux-par-'));
  for (const s of ['a', 'b']) fs.mkdirSync(path.join(d, s));
  const w = (s, n, buf) => fs.writeFileSync(path.join(d, s, n), buf);
  const base = makePng(30, 30, (x, y) => [x * 8, y * 8, 0]);
  w('a', 'same.png', base); w('b', 'same.png', base);
  w('a', 'moved.png', base); w('b', 'moved.png', makePng(30, 30, () => [0, 0, 0]));
  w('a', 'size.png', base); w('b', 'size.png', makePng(31, 30, () => [0, 0, 0]));
  w('a', 'left.png', base); w('b', 'right.png', base);
  const r = parity.compare(path.join(d, 'a'), path.join(d, 'b'));
  const v = Object.fromEntries(r.pairs.map((p) => [p.file, p.verdict]));
  assert.deepStrictEqual(v, { 'left.png': 'only_a', 'moved.png': 'needs_review', 'right.png': 'only_b', 'same.png': 'identical', 'size.png': 'needs_review' });
});

test('cleanup.decide only allows prefix + owner + draft', () => {
  const o = { prefix: 'ZZ acme Tmp', user: 'Administrator' };
  assert.strictEqual(cleanup.decide({ name: 'ZZ acme Tmp 1', owner: 'Administrator', docstatus: 0 }, o).delete, true);
  assert.strictEqual(cleanup.decide({ name: 'zz ACME tmp 1', owner: 'Administrator', docstatus: 0 }, o).delete, true);
  assert.match(cleanup.decide({ name: 'Real Customer', owner: 'Administrator', docstatus: 0 }, o).reason, /prefix/);
  assert.match(cleanup.decide({ name: 'ZZ acme Tmp 1', owner: 'someone', docstatus: 0 }, o).reason, /owner/);
  assert.match(cleanup.decide({ name: 'ZZ acme Tmp 1', owner: 'Administrator', docstatus: 1 }, o).reason, /docstatus/);
  assert.strictEqual(cleanup.decide(null, o).delete, false);
});

test('variantsFor picks base, theme and dir variants', () => {
  const step = { themes: ['dark'], dirs: ['rtl'] };
  assert.deepStrictEqual(cap.variantsFor(step, {}).map((v) => v.suffix), ['']);
  assert.deepStrictEqual(cap.variantsFor(step, { 'all-variants': true }).map((v) => v.suffix), ['', 'dark', 'rtl']);
  assert.deepStrictEqual(cap.variantsFor(step, { theme: 'dark' }).map((v) => v.suffix), ['dark']);
  assert.deepStrictEqual(cap.variantsFor({}, { theme: 'dark' }), []);
});

test('capture.js --dry-run lists files without a browser and is byte-stable', () => {
  const plan = path.join(os.tmpdir(), `fbux-plan-${process.pid}.json`);
  fs.writeFileSync(plan, JSON.stringify({ schema: 'fbux.plan/1', phase: 'before', lanes: [{ id: 'l', steps: [
    { n: 1, state: 'new_empty', url: '/app/x/new', themes: ['dark'] }, { n: 2, state: 'only15', url: '/app/y', versions: ['v15'] }] }] }));
  const run = () => spawnSync('node', [path.join(SCRIPTS, 'capture.js'), '--plan', plan, '--version', 'v16', '--lane', 'l',
    '--base-url', 'http://x.localhost:8000', '--root', os.tmpdir(), '--dry-run', '--all-variants'], { encoding: 'utf8', env: { ...process.env, NODE_PATH: '' } });
  const a = run(), b = run();
  assert.strictEqual(a.status, 0, a.stderr);
  assert.strictEqual(a.stdout, b.stdout);
  const j = JSON.parse(a.stdout);
  assert.deepStrictEqual(j.files.map((f) => f.file), ['l_01_new_empty.png', 'l_01_new_empty__dark.png']);
  const bad = spawnSync('node', [path.join(SCRIPTS, 'capture.js'), '--plan', plan, '--version', 'v16', '--lane', 'nope', '--base-url', 'http://x', '--dry-run'], { encoding: 'utf8' });
  assert.strictEqual(bad.status, 2);
  fs.unlinkSync(plan);
});
