'use strict';
// run_units.js is the body of an async workflow function (top-level await and return).
// These tests run it through an AsyncFunction wrapper with fake engine globals.
const test = require('node:test');
const assert = require('node:assert');
const fs = require('node:fs');
const path = require('node:path');

const file = path.resolve(__dirname, '..', '..', 'skills', 'frappe-better-ux', 'scripts', 'run_units.js');
const AsyncFunction = Object.getPrototypeOf(async function () {}).constructor;

function load() {
  const src = fs.readFileSync(file, 'utf8').replace(/^export const meta/m, 'const meta');
  return new AsyncFunction('args', 'phase', 'parallel', 'agent', src);
}

async function run(args, reply = (id) => `done ${id}`) {
  const calls = [];
  const phases = [];
  const fn = load();
  const result = await fn(
    args,
    (name) => phases.push(name),
    (thunks) => Promise.all(thunks.map((t) => t())),
    async (prompt, opts) => {
      calls.push({ prompt, opts });
      return reply(opts.label);
    },
  );
  return { result, calls, phases };
}

test('prompt and options stay compatible with the original runner', async () => {
  const { result, calls, phases } = await run({ name: 'w-01', units: ['a', 'b-1'], opus: ['b-1'], root: '/r/' });
  assert.deepStrictEqual(phases, ['Units']);
  assert.strictEqual(
    calls[0].prompt,
    'Read /r/specs/a.md with the Read tool and execute it exactly as written, starting with its STEP 0 ' +
      '(waiting for dependency files) if it has one. The spec contains the full context and the definition of done, ' +
      'including the marker file you must create at the end.',
  );
  assert.deepStrictEqual(calls[0].opts, { label: 'a', phase: 'Units' });
  assert.deepStrictEqual(calls[1].opts, { label: 'b-1', phase: 'Units', model: 'opus', effort: 'medium' });
  assert.deepStrictEqual(result.units, ['a', 'b-1']);
  assert.strictEqual(result.group, 'w-01');
  assert.deepStrictEqual(result.done, ['done a', 'done b-1']);
  assert.deepStrictEqual(result.warnings, []);
});

test('effort, specs_dir, truncation and null results', async () => {
  const long = 'x'.repeat(500);
  const { result, calls } = await run(
    { units: ['a', 'b'], opus: ['a'], effort: 'high', specs_dir: '/s' },
    (id) => (id === 'a' ? long : null),
  );
  assert.strictEqual(calls[0].opts.effort, 'high');
  assert.ok(calls[0].prompt.startsWith('Read /s/a.md '));
  assert.strictEqual(result.done[0].length, 300);
  assert.strictEqual(result.done[1], null);
  assert.strictEqual(result.group, 'fbux-units');
});

test('warns when units exceed per_workflow or opus names an unknown unit', async () => {
  const { result } = await run({ units: ['a', 'b', 'c'], root: '/r', per_workflow: 2, opus: ['zz'] });
  assert.strictEqual(result.warnings.length, 2);
  assert.match(result.warnings[0], /exceed per_workflow 2/);
  assert.match(result.warnings[1], /zz/);
});

test('bad arguments throw before any agent starts', async () => {
  const cases = [
    [{ units: ['a'] }, /args\.root/],
    [{ root: '/r', units: [] }, /non-empty/],
    [{ root: '/r', units: ['A b'] }, /invalid unit id/],
    [{ root: '/r', units: ['a', 'a'] }, /duplicate/],
    [{ root: '/r', units: [1] }, /invalid unit id/],
  ];
  for (const [args, re] of cases) {
    await assert.rejects(() => run(args), re);
  }
});

test('meta names one phase', () => {
  const src = fs.readFileSync(file, 'utf8');
  assert.match(src, /export const meta = \{/);
  assert.match(src, /phases: \[\{ title: 'Units' \}\]/);
});
