'use strict';
// Syntax check every JavaScript file in the skill and the tests. No dependencies.
const test = require('node:test');
const assert = require('node:assert');
const fs = require('node:fs');
const path = require('node:path');
const { spawnSync } = require('node:child_process');

const root = path.resolve(__dirname, '..', '..');

function walk(dir, out) {
  if (!fs.existsSync(dir)) return out;
  for (const e of fs.readdirSync(dir, { withFileTypes: true })) {
    if (e.name === 'node_modules' || e.name === '.git') continue;
    const p = path.join(dir, e.name);
    if (e.isDirectory()) walk(p, out);
    else if (e.name.endsWith('.js')) out.push(p);
  }
  return out;
}

test('every .js file passes node --check', () => {
  const files = walk(path.join(root, 'skills'), []).concat(walk(path.join(root, 'tests'), [])).sort();
  assert.ok(files.length > 0);
  for (const f of files) {
    const r = spawnSync(process.execPath, ['--check', f], { encoding: 'utf8' });
    assert.strictEqual(r.status, 0, `${f}: ${r.stderr}`);
  }
});

test('every CLI script answers --help with exit 0', (t) => {
  const dir = path.join(root, 'skills', 'frappe-better-ux', 'scripts');
  const files = walk(dir, []).filter((f) => fs.readFileSync(f, 'utf8').includes('process.argv')).sort();
  if (files.length === 0) return t.skip('no node CLI scripts yet');
  for (const f of files) {
    const r = spawnSync(process.execPath, [f, '--help'], { encoding: 'utf8', cwd: root });
    assert.strictEqual(r.status, 0, `${f}: ${r.stderr}`);
    assert.ok((r.stdout + r.stderr).trim().length > 0, `${f}: empty help`);
  }
});

test('pwlib exports are functions when present', (t) => {
  const p = path.join(root, 'skills', 'frappe-better-ux', 'scripts', 'pwlib.js');
  if (!fs.existsSync(p)) return t.skip('pwlib.js not built yet');
  const lib = require(p);
  for (const name of ['login', 'go', 'step', 'reveal', 'setValue', 'shoot', 'register']) {
    if (name in lib) assert.strictEqual(typeof lib[name], 'function', name);
  }
});
