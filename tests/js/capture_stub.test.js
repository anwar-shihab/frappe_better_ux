'use strict';
// End-to-end test of capture.js, verify_pages.js and cleanup.js against a stub "Frappe" HTTP server.
// Needs Playwright + Chromium (NODE_PATH); skips with a reason when they are missing.
const test = require('node:test');
const assert = require('node:assert');
const fs = require('fs');
const os = require('os');
const path = require('path');
const http = require('http');
const { spawn } = require('child_process');

const SCRIPTS = path.resolve(__dirname, '../../skills/frappe-better-ux/scripts');
let haveBrowser = true, why = '';
try { const pw = require('playwright'); if (!require('fs').existsSync(pw.chromium.executablePath())) { haveBrowser = false; why = 'chromium not installed'; } }
catch (e) { haveBrowser = false; why = 'playwright not on NODE_PATH'; }

const page = (title, body) => `<!doctype html><html><head><title>${title}</title><style>
body{font:16px sans-serif;margin:0;background:linear-gradient(90deg,#fde,#def)}h1{padding:20px}
.ce-block{padding:10px;margin:8px;background:#fff;border:1px solid #aaa}</style></head><body>
<h1>${title}</h1>${body}${'<p>lorem ipsum dolor sit amet </p>'.repeat(60)}</body></html>`;

function makeServer(state) {
  return http.createServer((req, res) => {
    let body = '';
    req.on('data', (c) => { body += c; });
    req.on('end', () => {
      const url = req.url.split('?')[0];
      const send = (code, data, type = 'application/json') => { res.writeHead(code, { 'Content-Type': type }); res.end(typeof data === 'string' ? data : JSON.stringify(data)); };
      if (url === '/api/method/login' && req.method === 'POST') {
        const ok = /pwd=pw/.test(body);
        res.writeHead(ok ? 200 : 401, { 'Content-Type': 'application/json', 'Set-Cookie': ok ? 'sid=1; Path=/' : '' }); return res.end('{"message":"Logged In"}');
      }
      if (url === '/app') return send(200, 'csrf_token = "tok"', 'text/html');
      if (url === '/app/home') return send(200, page('Stub Home', '<div class="ce-block">Block one</div>'), 'text/html');
      if (url === '/app/broken') return send(200, page('Broken', '<pre>Traceback (most recent call last)</pre>'), 'text/html');
      if (url.startsWith('/api/resource/Note/')) {
        const name = decodeURIComponent(url.split('/').pop());
        const doc = state.docs[name];
        if (req.method === 'GET') return doc ? send(200, { data: doc }) : send(404, {});
        if (req.method === 'DELETE') { state.deleted.push(name); return send(202, { message: 'ok' }); }
      }
      send(404, 'nope', 'text/plain');
    });
  });
}

test('capture, verify and cleanup against a stub server', { skip: haveBrowser ? false : why, timeout: 180000 }, async (t) => {
  const state = {
    deleted: [],
    docs: {
      'ZZ stub Tmp 1': { name: 'ZZ stub Tmp 1', owner: 'Administrator', docstatus: 0 },
      'Real Note': { name: 'Real Note', owner: 'Administrator', docstatus: 0 },
      'ZZ stub Tmp 2': { name: 'ZZ stub Tmp 2', owner: 'Administrator', docstatus: 1 },
    },
  };
  const server = makeServer(state);
  await new Promise((r) => server.listen(0, '127.0.0.1', r));
  t.after(() => server.close());
  const base = `http://127.0.0.1:${server.address().port}`;
  const root = fs.mkdtempSync(path.join(os.tmpdir(), 'fbux-stub-'));
  const resolved = path.join(root, 'resolved.json');
  fs.writeFileSync(resolved, JSON.stringify({ prefix: 'stub', root, benches: { v16: { url: base } },
    capture: { settle_ms: 100, retries: 1, min_png_bytes: 500, viewport: [800, 600] } }));
  const plan = path.join(root, 'plan.json');
  fs.writeFileSync(plan, JSON.stringify({ schema: 'fbux.plan/1', phase: 'before', lanes: [{ id: 'stub_pages', steps: [
    { n: 1, state: 'home', title: 'Stub home', url: '/app/home', collect: [{ hook: 'workspace_blocks' }], themes: ['dark'] },
    { n: 2, state: 'home_long', title: 'Stub home long', url: '/app/home', full_page: true },
    { n: 3, state: 'gone', title: 'Missing page', url: '/app/missing' },
  ] }] }));
  const env = { ...process.env, FBUX_PASSWORD: 'pw', FBUX_NOW: '2026-01-01T00:00:00Z' };
  const run = (script, args) => new Promise((resolve) => {
    const p = spawn('node', [path.join(SCRIPTS, script), ...args], { env });
    let out = '', err = '';
    p.stdout.on('data', (d) => { out += d; }); p.stderr.on('data', (d) => { err += d; });
    p.on('close', (code) => resolve({ code, out: out.trim(), err }));
  });

  await t.test('capture shoots, registers, skips on rerun', async () => {
    const a = await run('capture.js', ['--resolved', resolved, '--plan', plan, '--version', 'v16', '--lane', 'stub_pages']);
    assert.strictEqual(a.code, 0, a.err + a.out);
    const j = JSON.parse(a.out);
    assert.strictEqual(j.captured, 3); assert.strictEqual(j.failed, 0);
    const dir = path.join(root, 'screens/real/stub_pages/v16');
    assert.deepStrictEqual(fs.readdirSync(dir).sort(), ['stub_pages_01_home.png', 'stub_pages_02_home_long.png', 'stub_pages_03_gone.png']);
    const reg = fs.readFileSync(path.join(root, 'status/screenshots.jsonl'), 'utf8').trim().split('\n').map((l) => JSON.parse(l));
    assert.strictEqual(reg.length, 3);
    assert.strictEqual(reg[0].ts, '2026-01-01T00:00:00Z');
    const rendered = JSON.parse(fs.readFileSync(path.join(root, 'inventory/rendered.v16.stub_pages.json'), 'utf8'));
    assert.strictEqual(rendered.steps['01'].meta.workspace_blocks.blocks_total, 1);
    const b = await run('capture.js', ['--resolved', resolved, '--plan', plan, '--version', 'v16', '--lane', 'stub_pages']);
    assert.strictEqual(JSON.parse(b.out).skipped, 3);
    const d = await run('capture.js', ['--resolved', resolved, '--plan', plan, '--version', 'v16', '--lane', 'stub_pages', '--theme', 'dark']);
    assert.strictEqual(JSON.parse(d.out).captured, 1);
    assert.ok(fs.existsSync(path.join(dir, 'stub_pages_01_home__dark.png')));
  });

  await t.test('a failing login exits 1 with the step logged', async () => {
    const bad = await new Promise((resolve) => {
      const p = spawn('node', [path.join(SCRIPTS, 'capture.js'), '--resolved', resolved, '--plan', plan, '--version', 'v16', '--lane', 'stub_pages', '--force', '--root', path.join(root, 'other')], { env: { ...env, FBUX_PASSWORD: 'wrong' } });
      let out = ''; p.stdout.on('data', (d) => { out += d; }); p.on('close', (code) => resolve({ code, out }));
    });
    assert.strictEqual(bad.code, 1);
    assert.match(bad.out, /login failed/);
  });

  await t.test('verify_pages flags Traceback pages and passes clean ones', async () => {
    const urls = path.join(root, 'urls.txt');
    fs.writeFileSync(urls, '/app/home\n/app/broken\n');
    const v = await run('verify_pages.js', ['--resolved', resolved, '--urls', urls, '--shots', path.join(root, 'screens')]);
    assert.strictEqual(v.code, 1);
    const rep = JSON.parse(fs.readFileSync(path.join(root, 'reports/verify.json'), 'utf8'));
    const byUrl = Object.fromEntries(rep.pages.map((p) => [p.url, p.problems]));
    assert.deepStrictEqual(byUrl['/app/home'], []);
    assert.ok(byUrl['/app/broken'].some((p) => /Traceback/.test(p)));
    assert.strictEqual(rep.summary.blank_shots, 0);
  });

  await t.test('cleanup deletes only prefixed, owned drafts', async () => {
    const created = path.join(root, 'created.jsonl');
    fs.writeFileSync(created, ['ZZ stub Tmp 1', 'Real Note', 'ZZ stub Tmp 2'].map((n) => JSON.stringify({ doctype: 'Note', name: n })).join('\n') + '\n');
    const dry = await run('cleanup.js', ['--resolved', resolved, '--created', created, '--dry-run']);
    assert.strictEqual(JSON.parse(dry.out).would_delete, 1);
    assert.deepStrictEqual(state.deleted, []);
    const real = await run('cleanup.js', ['--resolved', resolved, '--created', created]);
    assert.strictEqual(real.code, 0, real.err);
    assert.deepStrictEqual(state.deleted, ['ZZ stub Tmp 1']);
    assert.strictEqual(JSON.parse(real.out).kept, 2);
  });
});
