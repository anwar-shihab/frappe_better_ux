'use strict';
/**
 * pwlib.js - shared Playwright helpers for the frappe-better-ux capture tools.
 *
 * Pure helpers (no browser needed) are exported first and are unit tested.
 * Browser helpers take a Playwright `page`/`context` as argument; Playwright
 * itself is loaded lazily from NODE_PATH, so `require('./pwlib')` never fails
 * on a machine without Playwright.
 *
 * Node 18+. No dependencies except Playwright (browser helpers only).
 */
const fs = require('fs');
const path = require('path');
const zlib = require('zlib');

// ---------------------------------------------------------------- pure helpers

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

/** snake_case slug: "Sales Invoice (draft)" -> "sales_invoice_draft". */
function slug(s, sep = '_') {
  const out = String(s == null ? '' : s)
    .normalize('NFKD')
    .replace(/[̀-ͯ]/g, '')
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, sep)
    .replace(new RegExp(`^${sep}+|${sep}+$`, 'g'), '');
  return out || 'x';
}

const pad = (n, width = 2) => String(n).padStart(width, '0');

/** `<lane>_<NN>_<state>[__suffix].png` ; suffix is e.g. "dark" or "rtl". */
function shotName({ lane, n, state, suffix }) {
  const sfx = suffix ? `__${slug(suffix)}` : '';
  return `${lane}_${pad(n)}_${slug(state)}${sfx}.png`;
}

/** Name prefix of every document the harness may create or delete. */
function throwawayPrefix(prefix) {
  return `ZZ ${prefix || 'fbux'} Tmp`;
}

/**
 * Run `fn` up to `tries` times. `fn(attempt)` may throw. Backoff is linear
 * (backoffMs * attempt). `sleepFn` is injectable for tests.
 */
async function withRetry(fn, { tries = 3, backoffMs = 2000, onError = null, sleepFn = sleep } = {}) {
  let lastErr;
  for (let attempt = 1; attempt <= tries; attempt++) {
    try {
      return await fn(attempt);
    } catch (e) {
      lastErr = e;
      if (onError) await onError(e, attempt);
      if (attempt < tries) await sleepFn(backoffMs * attempt);
    }
  }
  throw lastErr;
}

/** Stable JSON: object keys sorted recursively, 2-space indent, trailing newline. */
function sortKeys(v) {
  if (Array.isArray(v)) return v.map(sortKeys);
  if (v && typeof v === 'object') {
    const o = {};
    for (const k of Object.keys(v).sort()) o[k] = sortKeys(v[k]);
    return o;
  }
  return v;
}
const stableJson = (v, indent = 2) => JSON.stringify(sortKeys(v), null, indent) + '\n';
const stableLine = (v) => JSON.stringify(sortKeys(v));

function writeJson(file, v) {
  fs.mkdirSync(path.dirname(file), { recursive: true });
  fs.writeFileSync(file, stableJson(v));
}

/** Append one JSON line (key-sorted). Append-only: never rewrites the file. */
function appendJsonl(file, record) {
  fs.mkdirSync(path.dirname(file), { recursive: true });
  fs.appendFileSync(file, stableLine(record) + '\n');
}

/** ISO time; `--now` / FBUX_NOW override gives byte-stable registers in tests. */
function nowIso(override) {
  const o = override || process.env.FBUX_NOW;
  return o || new Date().toISOString();
}

/** Parse `a=b --flag --k v` style argv into {_: [], flag: true, k: 'v'}. Supports --k=v. */
function parseArgs(argv, { bool = [] } = {}) {
  const out = { _: [] };
  const boolSet = new Set(bool);
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    if (a.startsWith('--')) {
      const eq = a.indexOf('=');
      if (eq > 0) { out[a.slice(2, eq)] = a.slice(eq + 1); continue; }
      const key = a.slice(2);
      if (boolSet.has(key) || i + 1 >= argv.length || argv[i + 1].startsWith('--')) out[key] = true;
      else out[key] = argv[++i];
    } else out._.push(a);
  }
  return out;
}

/** "6,9,12-14" -> [6,9,12,13,14]; empty -> null (meaning all). */
function parseOnly(s) {
  if (s == null || s === true || String(s).trim() === '') return null;
  const set = new Set();
  for (const part of String(s).split(',')) {
    const m = part.trim().match(/^(\d+)(?:-(\d+))?$/);
    if (!m) throw new Error(`bad --only item: ${part}`);
    const a = Number(m[1]), b = m[2] ? Number(m[2]) : a;
    for (let i = a; i <= b; i++) set.add(i);
  }
  return [...set].sort((x, y) => x - y);
}

/**
 * Normalise the resolved config (fbux.resolved.json from fbux_config.py, or any
 * object with the same keys) into the flat options the harness uses.
 * Everything has a default so a tiny hand-written file also works.
 */
function normalizeConfig(resolved, version, overrides = {}) {
  const r = resolved || {};
  const bench = (r.benches && r.benches[version]) || {};
  const cap = r.capture || {};
  const login = r.login || {};
  const viewport = Array.isArray(cap.viewport) ? cap.viewport : [1440, 900];
  const passEnv = login.password_env || 'FBUX_PASSWORD';
  const base = String(overrides.baseUrl || bench.url || '').replace(/\/+$/, '');
  return {
    version,
    app: Array.isArray(r.apps) ? r.apps[0] : (r.app || ''),
    prefix: r.prefix || 'fbux',
    root: path.resolve(overrides.root || r.root || './fbux-work'),
    base,
    site: bench.site || '',
    user: overrides.user || login.user || 'Administrator',
    passwordEnv: passEnv,
    password: overrides.password || process.env[passEnv] || login.password || '',
    viewport: { width: Number(viewport[0]), height: Number(viewport[1]) },
    settleMs: Number(cap.settle_ms != null ? cap.settle_ms : 1500),
    retries: Number(cap.retries != null ? cap.retries : 3),
    navTimeoutMs: Number(cap.nav_timeout_ms != null ? cap.nav_timeout_ms : 60000),
    themes: cap.themes || ['light', 'dark'],
    rtlLang: cap.rtl_lang || 'ar',
    routePrefix: cap.route_prefix || '/app',
    hostMap: cap.host_map || {},
    hostHeader: cap.host_header || null,
    hooksFile: cap.hooks_file || null,
    ignoreConsole: cap.ignore_console || ['socket\\.io', 'favicon', 'ERR_CONNECTION_REFUSED.*(9000|9001)', 'Failed to load resource: the server responded with a status of 404'],
    errorRegex: cap.error_regex || 'Traceback|Invalid depends|Not found|Page Missing|Internal Server Error',
    minPngBytes: Number(cap.min_png_bytes != null ? cap.min_png_bytes : 8192),
    mobile: cap.mobile_viewport || [390, 844],
  };
}

/** Resolve a plan URL (path or absolute) against the base URL. */
function absUrl(base, u) {
  if (/^https?:\/\//i.test(u)) return u;
  return base + (u.startsWith('/') ? u : '/' + u);
}

// ------------------------------------------------------------------- PNG tools
// Minimal PNG reader (8-bit, non-interlaced; gray, RGB, palette, gray+alpha, RGBA)
// used for blank detection and pixel diff. Returns null when it cannot decode.

const PNG_SIG = Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]);

function pngSize(buf) {
  if (!buf || buf.length < 24 || !buf.subarray(0, 8).equals(PNG_SIG)) return null;
  return { width: buf.readUInt32BE(16), height: buf.readUInt32BE(20) };
}

function decodePng(buf) {
  if (!buf || buf.length < 33 || !buf.subarray(0, 8).equals(PNG_SIG)) return null;
  let pos = 8, hdr = null;
  const idat = [];
  while (pos + 8 <= buf.length) {
    const len = buf.readUInt32BE(pos);
    const type = buf.toString('latin1', pos + 4, pos + 8);
    const data = buf.subarray(pos + 8, pos + 8 + len);
    if (type === 'IHDR') hdr = { w: data.readUInt32BE(0), h: data.readUInt32BE(4), depth: data[8], ctype: data[9], interlace: data[12] };
    else if (type === 'IDAT') idat.push(data);
    else if (type === 'IEND') break;
    pos += 12 + len;
  }
  if (!hdr || hdr.depth !== 8 || hdr.interlace !== 0) return null;
  const channels = { 0: 1, 2: 3, 3: 1, 4: 2, 6: 4 }[hdr.ctype];
  if (!channels) return null;
  let raw;
  try { raw = zlib.inflateSync(Buffer.concat(idat)); } catch (e) { return null; }
  const stride = hdr.w * channels;
  if (raw.length < (stride + 1) * hdr.h) return null;
  const out = Buffer.alloc(stride * hdr.h);
  for (let y = 0; y < hdr.h; y++) {
    const f = raw[y * (stride + 1)];
    const src = y * (stride + 1) + 1, dst = y * stride;
    for (let x = 0; x < stride; x++) {
      const a = x >= channels ? out[dst + x - channels] : 0;
      const b = y > 0 ? out[dst - stride + x] : 0;
      const c = x >= channels && y > 0 ? out[dst - stride + x - channels] : 0;
      let v = raw[src + x];
      if (f === 1) v += a;
      else if (f === 2) v += b;
      else if (f === 3) v += (a + b) >> 1;
      else if (f === 4) {
        const p = a + b - c, pa = Math.abs(p - a), pb = Math.abs(p - b), pc = Math.abs(p - c);
        v += pa <= pb && pa <= pc ? a : pb <= pc ? b : c;
      } else if (f !== 0) return null;
      out[dst + x] = v & 255;
    }
  }
  return { width: hdr.w, height: hdr.h, channels, data: out };
}

function isSingleColour(png) {
  const { data, channels } = png;
  if (data.length < channels) return true;
  for (let i = channels; i < data.length; i += channels) {
    for (let c = 0; c < channels; c++) if (data[i + c] !== data[c]) return false;
  }
  return true;
}

/** {blank, reason}. blank when smaller than minBytes or one flat colour. */
function isBlankPng(buf, { minBytes = 8192 } = {}) {
  if (!buf || buf.length === 0) return { blank: true, reason: 'empty file' };
  if (!pngSize(buf)) return { blank: true, reason: 'not a PNG' };
  if (buf.length < minBytes) return { blank: true, reason: `smaller than ${minBytes} bytes (${buf.length})` };
  const png = decodePng(buf);
  if (png && isSingleColour(png)) return { blank: true, reason: 'single colour' };
  return { blank: false, reason: '' };
}

/** Pixel diff of two PNG buffers. {same_size, width, height, diff_pixels, ratio, decoded}. */
function diffPng(bufA, bufB, { tolerance = 0 } = {}) {
  const sa = pngSize(bufA), sb = pngSize(bufB);
  if (!sa || !sb) return { decoded: false, same_size: false, a: sa, b: sb, diff_pixels: null, ratio: null };
  if (sa.width !== sb.width || sa.height !== sb.height) {
    return { decoded: true, same_size: false, a: sa, b: sb, diff_pixels: null, ratio: null };
  }
  const A = decodePng(bufA), B = decodePng(bufB);
  if (!A || !B) return { decoded: false, same_size: true, a: sa, b: sb, diff_pixels: null, ratio: null };
  const n = A.width * A.height;
  let diff = 0;
  for (let i = 0; i < n; i++) {
    let d = false;
    for (let c = 0; c < Math.min(A.channels, 3) && !d; c++) {
      const va = A.data[i * A.channels + c], vb = B.data[i * B.channels + c];
      if (Math.abs(va - vb) > tolerance) d = true;
    }
    if (d) diff++;
  }
  return { decoded: true, same_size: true, a: sa, b: sb, diff_pixels: diff, ratio: n ? diff / n : 0 };
}

// ------------------------------------------------------------- browser helpers

function loadPlaywright() {
  try { return require('playwright'); } catch (e) {
    const err = new Error('Playwright not found. Set NODE_PATH to the folder that contains "playwright", e.g. NODE_PATH=/opt/node22/lib/node_modules');
    err.code = 'NO_PLAYWRIGHT';
    throw err;
  }
}

function launchArgs(cfg) {
  const args = [];
  const rules = Object.entries(cfg.hostMap || {}).map(([h, ip]) => `MAP ${h} ${ip}`);
  if (rules.length) args.push(`--host-resolver-rules=${rules.join(',')}`);
  return args;
}

/** Session = one browser + one logged-in context + one page, relaunched on demand. */
class Session {
  constructor(cfg, { playwright } = {}) {
    this.cfg = cfg;
    this.pw = playwright || null;
    this.browser = null; this.ctx = null; this.page = null;
    this.csrf = '';
    this.events = this._fresh();
    this.theme = null; this.dir = null;
  }
  _fresh() { return { pageerrors: [], console: [], dialogs: [], failed_requests: [], not_found: [] }; }
  resetEvents() { this.events = this._fresh(); }

  async start() {
    if (!this.pw) this.pw = loadPlaywright();
    this.browser = await this.pw.chromium.launch({ args: launchArgs(this.cfg) });
    const ctxOpts = { viewport: this.cfg.viewport };
    if (this.cfg.hostHeader) ctxOpts.extraHTTPHeaders = { Host: this.cfg.hostHeader };
    this.ctx = await this.browser.newContext(ctxOpts);
    await login(this.ctx, this.cfg);
    this.csrf = '';
    this.page = await this.ctx.newPage();
    this.page.on('pageerror', (e) => this.events.pageerrors.push(String(e).slice(0, 400)));
    this.page.on('console', (m) => { if (m.type() === 'error') this.events.console.push(m.text().slice(0, 300)); });
    this.page.on('dialog', async (d) => { this.events.dialogs.push(d.message().slice(0, 300)); try { await d.accept(); } catch (e) { /* closed */ } });
    this.page.on('response', (r) => {
      const st = r.status(), u = r.url().slice(0, 200);
      if (st >= 500 || st === 417) this.events.failed_requests.push(`${st} ${u}`);
      else if (st === 404 && !/socket\.io|favicon/.test(u)) this.events.not_found.push(u);
    });
    return this;
  }
  alive() { return !!(this.browser && this.browser.isConnected() && this.page && !this.page.isClosed()); }
  async ensure() { if (!this.alive()) { await this.close(); await this.start(); } return this; }
  async close() { try { if (this.browser) await this.browser.close(); } catch (e) { /* ignore */ } this.browser = this.ctx = this.page = null; }

  /** Run `fn(session)` with up to cfg.retries attempts, relaunching a dead browser. */
  async step(name, fn, { onFail } = {}) {
    let lastErr;
    for (let a = 1; a <= this.cfg.retries; a++) {
      try {
        await this.ensure();
        this.resetEvents();
        return await fn(this);
      } catch (e) {
        lastErr = e;
        if (onFail) onFail(name, a, e);
        if (a < this.cfg.retries) await sleep(2000 * a);
      }
    }
    throw lastErr;
  }

  /** Authenticated API call with CSRF token (scraped from /app once per context). `url` must already be URL-encoded. */
  async api(method, url, data) {
    if (!this.csrf) {
      const html = await (await this.ctx.request.get(this.cfg.base + '/app')).text();
      const m = html.match(/csrf_token\s*=\s*"([^"]+)"/);
      this.csrf = m ? m[1] : '';
    }
    const opts = { method, headers: { Accept: 'application/json', 'X-Frappe-CSRF-Token': this.csrf } };
    if (data !== undefined) { opts.data = data; opts.headers['Content-Type'] = 'application/json'; }
    const r = await this.ctx.request.fetch(absUrl(this.cfg.base, url), opts);
    const text = await r.text();
    let body; try { body = JSON.parse(text); } catch (e) { body = text; }
    return { status: r.status(), body };
  }
}

/** API login (POST /api/method/login), retried. Throws with the HTTP status. */
async function login(ctx, cfg) {
  if (!cfg.password) throw new Error(`no password: export ${cfg.passwordEnv}=...`);
  await withRetry(async () => {
    const r = await ctx.request.post(cfg.base + '/api/method/login', { form: { usr: cfg.user, pwd: cfg.password } });
    if (!r.ok()) throw new Error(`login failed: HTTP ${r.status()} for ${cfg.base}`);
  }, { tries: 3, backoffMs: 1000 });
}

/** Navigate with 3 tries: networkidle, fall back to load, then settle. */
async function go(page, cfg, url, { waitFor = null } = {}) {
  const target = absUrl(cfg.base, url);
  await withRetry(async (attempt) => {
    try {
      await page.goto(target, { waitUntil: 'networkidle', timeout: cfg.navTimeoutMs });
    } catch (e) {
      if (attempt >= 2) {
        await page.goto(target, { waitUntil: 'load', timeout: cfg.navTimeoutMs });
        await page.waitForLoadState('networkidle', { timeout: 15000 }).catch(() => {});
      } else throw e;
    }
  }, { tries: 3, backoffMs: 2000 });
  if (waitFor) await page.waitForSelector(waitFor, { timeout: 30000 }).catch(() => {});
  await sleep(cfg.settleMs);
}

/** Scroll a form field into view, opening its tab and section first. */
async function reveal(page, fieldname) {
  await page.evaluate((fn) => {
    const f = window.cur_frm && cur_frm.fields_dict[fn];
    if (!f) return;
    if (f.section && f.section.is_collapsed && f.section.is_collapsed()) f.section.collapse(false);
    if (f.tab && f.tab.set_active) f.tab.set_active();
    cur_frm.scroll_to_field(fn);
  }, fieldname);
  await sleep(900);
  await page.evaluate(() => {
    if (document.activeElement) document.activeElement.blur();
    document.querySelectorAll('.awesomplete ul').forEach((u) => u.setAttribute('hidden', ''));
    window.scrollBy(0, -140);
  });
  await sleep(500);
}

/** Set a form value through cur_frm (no click, no stale locator). */
async function setValue(page, fieldname, value) {
  await page.waitForFunction(() => window.cur_frm && cur_frm.doc, null, { timeout: 30000 });
  await page.evaluate(async ([fn, v]) => { await cur_frm.set_value(fn, v); }, [fieldname, value]);
  await sleep(600);
}

async function setReportFilter(page, fieldname, value) {
  await page.waitForFunction(() => window.frappe && frappe.query_report, null, { timeout: 30000 });
  await page.evaluate(async ([fn, v]) => { await frappe.query_report.set_filter_value(fn, v); }, [fieldname, value]);
  await sleep(1200);
}

async function activateTab(page, label) {
  const ok = await page.evaluate((l) => {
    if (!window.cur_frm) return false;
    const tabs = cur_frm.layout && cur_frm.layout.tabs ? cur_frm.layout.tabs : [];
    const t = tabs.find((x) => x.label === l || x.df.fieldname === l);
    if (!t) return false;
    t.set_active();
    return true;
  }, label);
  if (!ok) throw new Error(`tab not found: ${label}`);
  await sleep(700);
}

async function expandSection(page, labelOrFieldname) {
  const ok = await page.evaluate((l) => {
    if (!window.cur_frm) return false;
    const secs = (cur_frm.layout && cur_frm.layout.sections) || [];
    const s = secs.find((x) => (x.df && (x.df.label === l || x.df.fieldname === l)));
    if (!s) return false;
    if (s.collapse) s.collapse(false);
    if (s.wrapper && s.wrapper[0] && s.wrapper[0].scrollIntoView) s.wrapper[0].scrollIntoView();
    return true;
  }, labelOrFieldname);
  if (!ok) throw new Error(`section not found: ${labelOrFieldname}`);
  await sleep(700);
}

/** Desk theme / direction overrides applied after navigation (CSS-variable level). */
async function applyTheme(page, theme) {
  if (!theme || theme === 'light') return;
  await page.evaluate((t) => {
    document.documentElement.setAttribute('data-theme', t);
    document.documentElement.setAttribute('data-theme-mode', t);
  }, theme);
  await sleep(500);
}
async function applyDir(page, dir) {
  if (!dir || dir === 'ltr') return;
  await page.evaluate((d) => {
    document.documentElement.setAttribute('dir', d);
    document.body.classList.toggle('frappe-rtl', d === 'rtl');
  }, dir);
  await sleep(500);
}

/** Take a screenshot to `file` (dirs created, mode 644). Returns the path. */
async function shoot(page, file, { fullPage = false, clip = null, selector = null } = {}) {
  fs.mkdirSync(path.dirname(file), { recursive: true });
  if (selector) await page.locator(selector).first().screenshot({ path: file });
  else await page.screenshot({ path: file, fullPage: !!fullPage, ...(clip ? { clip } : {}) });
  fs.chmodSync(file, 0o644);
  return file;
}

/** Register line: {lane, path, state, title, ts, version, [kind, theme, dir]} appended to the JSONL. */
function register(registerFile, rec, now) {
  appendJsonl(registerFile, { ts: nowIso(now), ...rec });
}

// ------------------------------------------------------------- metadata hooks
// Built-in extraction hooks. Each is `async (page, args, cfg) => JSON-able`.
// A project can add its own in capture.hooks_file (module.exports = {name: fn}).

const HOOKS = {
  /** Title, URL, breadcrumbs, visible buttons, indicators, msgprint text. Always collected. */
  async page_meta(page) {
    return page.evaluate(() => {
      const vis = (el) => !!(el && el.offsetParent !== null);
      const texts = (sel) => [...document.querySelectorAll(sel)].filter(vis).map((e) => e.innerText.trim()).filter(Boolean);
      return {
        title: document.title,
        route: window.frappe && frappe.get_route ? frappe.get_route().join('/') : null,
        breadcrumbs: texts('#navbar-breadcrumbs a, .navbar-breadcrumbs a, #navbar-breadcrumbs li'),
        buttons: texts('.page-actions button, .page-head .btn, .page-actions .btn'),
        indicators: texts('.page-head .indicator-pill, .page-head .indicator'),
        messages: texts('.msgprint, .modal.show .msgprint, .desk-alert, .alert-message'),
        sidebar_items: texts('.desk-sidebar .sidebar-item-label, .standard-sidebar-section .item-anchor').slice(0, 60),
      };
    });
  },
  /** args: {fields: [fieldnames] | "all"} - what the DOM says about form fields. */
  async form_fields(page, args = {}) {
    return page.evaluate((a) => {
      if (!window.cur_frm || !cur_frm.doc) return { error: 'no form' };
      const names = a.fields === 'all' || !a.fields ? Object.keys(cur_frm.fields_dict) : a.fields;
      const out = {};
      for (const fn of names) {
        const f = cur_frm.fields_dict[fn];
        if (!f) { out[fn] = { present: false }; continue; }
        const w = f.wrapper && (f.wrapper.jquery ? f.wrapper[0] : f.wrapper);
        const r = w && w.getBoundingClientRect ? w.getBoundingClientRect() : { width: 0, top: 0, bottom: 0 };
        const df = f.df || {};
        const vis = !!(w && w.offsetParent) && r.width > 0 && !df.hidden;
        out[fn] = {
          present: true, visible: vis,
          in_viewport: vis && r.top >= 0 && r.bottom <= innerHeight,
          fieldtype: df.fieldtype, label: df.label || null, reqd: df.reqd ? 1 : 0,
          read_only: df.read_only ? 1 : 0, hidden: df.hidden ? 1 : 0,
          description: df.description || null,
          value: cur_frm.doc[fn] === undefined ? null : cur_frm.doc[fn],
        };
      }
      return { doctype: cur_frm.doctype, is_new: cur_frm.is_new(), docstatus: cur_frm.doc.docstatus, fields: out };
    }, args);
  },
  /** Tabs and sections of the open form. */
  async form_layout(page) {
    return page.evaluate(() => {
      if (!window.cur_frm || !cur_frm.layout) return { error: 'no form' };
      const L = cur_frm.layout;
      return {
        tabs: (L.tabs || []).map((t) => t.label || t.df.fieldname),
        sections: (L.sections || []).map((s) => ({ label: s.df && (s.df.label || s.df.fieldname) || null, collapsed: s.is_collapsed ? !!s.is_collapsed() : null })),
      };
    });
  },
  /** List or report-view columns and standard filters currently shown. */
  async list_columns(page) {
    return page.evaluate(() => {
      const t = (sel) => [...document.querySelectorAll(sel)].map((e) => e.innerText.trim()).filter(Boolean);
      return {
        columns: t('.list-row-head .list-row-col, .dt-header .dt-cell__content'),
        filters: t('.standard-filter-section .form-group label, .filter-section .filter-button'),
        rows_visible: document.querySelectorAll('.list-row-container, .dt-row').length,
        empty_state: t('.no-result .msg-box, .no-result').slice(0, 1),
      };
    });
  },
  /** Query report filters (frappe.query_report) and column labels. */
  async report_info(page) {
    return page.evaluate(() => {
      const q = window.frappe && frappe.query_report;
      if (!q) return { error: 'no report' };
      return {
        report_name: q.report_name,
        filters: (q.filters || []).map((f) => ({ fieldname: f.df.fieldname, label: f.df.label, fieldtype: f.df.fieldtype, reqd: f.df.reqd ? 1 : 0, value: f.get_value ? f.get_value() : null })),
        columns: (q.columns || []).map((c) => c.label || c.name),
        rows: q.data ? q.data.length : null,
        menu_items: [...document.querySelectorAll('.menu-btn-group .dropdown-menu .dropdown-item')].map((e) => e.innerText.trim()).filter(Boolean),
      };
    });
  },
  /** Workspace content: headings, shortcut labels, card and chart titles. */
  async workspace_blocks(page) {
    return page.evaluate(() => {
      const t = (sel) => [...document.querySelectorAll(sel)].map((e) => e.innerText.trim().replace(/\s+/g, ' ')).filter(Boolean);
      return {
        headers: t('.ce-block .widget-title, .ce-header, .ce-block h1, .ce-block h2, .ce-block h3'),
        shortcuts: t('.shortcut-widget-box .widget-title, .shortcut-widget-box'),
        number_cards: t('.number-widget-box'),
        charts: t('.chart-widget-box .widget-title, .chart-widget-box'),
        links: t('.links-widget-box .link-content, .links-widget-box .widget-title'),
        onboarding: t('.onboarding-widget-box'),
        blocks_total: document.querySelectorAll('.ce-block').length,
      };
    });
  },
  /** args: {js: "expression returning JSON"} - last resort, evaluated in the page. */
  async eval(page, args = {}) {
    if (!args.js) return { error: 'no js' };
    return page.evaluate(`(async () => { return (${args.js}); })()`);
  },
};

function loadHooks(hooksFile) {
  const all = { ...HOOKS };
  if (hooksFile) {
    const mod = require(path.resolve(hooksFile));
    for (const k of Object.keys(mod)) if (typeof mod[k] === 'function') all[k] = mod[k];
  }
  return all;
}

// -------------------------------------------------------------------- actions
// Plan step actions: {do: "<name>", ...args}. Deterministic vocabulary.

const ACTION_NAMES = ['wait', 'wait_selector', 'click', 'fill', 'press', 'set_value', 'reveal', 'activate_tab',
  'expand_section', 'set_filter', 'scroll_to', 'scroll_by', 'save', 'viewport', 'eval', 'create_doc', 'hover', 'goto'];

async function runAction(sess, act, ctx = {}) {
  const page = sess.page, cfg = sess.cfg;
  switch (act.do) {
    case 'wait': await sleep(Number(act.ms || 500)); break;
    case 'wait_selector': await page.waitForSelector(act.selector, { timeout: Number(act.timeout || 30000) }); break;
    case 'click': await page.click(act.selector, { timeout: Number(act.timeout || 15000) }); await sleep(Number(act.settle_ms || 800)); break;
    case 'hover': await page.hover(act.selector, { timeout: 15000 }); await sleep(500); break;
    case 'fill': await page.fill(act.selector, String(act.value)); await sleep(500); break;
    case 'press': await page.keyboard.press(act.key); await sleep(Number(act.settle_ms || 800)); break;
    case 'set_value': await setValue(page, act.fieldname, act.value); break;
    case 'reveal': await reveal(page, act.fieldname); break;
    case 'activate_tab': await activateTab(page, act.label || act.name); break;
    case 'expand_section': await expandSection(page, act.label || act.fieldname); break;
    case 'set_filter': await setReportFilter(page, act.fieldname, act.value); break;
    case 'scroll_to': await page.evaluate((s) => { const e = document.querySelector(s); if (e) e.scrollIntoView(); }, act.selector); await sleep(500); break;
    case 'scroll_by': await page.evaluate((y) => window.scrollBy(0, y), Number(act.y || 0)); await sleep(400); break;
    case 'save': await page.keyboard.press('Control+s'); await sleep(Number(act.settle_ms || 3000)); break;
    case 'viewport': await page.setViewportSize({ width: Number(act.width), height: Number(act.height) }); await sleep(800); break;
    case 'goto': await go(page, cfg, act.url); break;
    case 'eval': await page.evaluate(act.js); await sleep(500); break;
    case 'create_doc': {
      // Safety: the document name must carry the throwaway prefix.
      const name = act.values && act.values[act.name_field || 'name'];
      const pref = throwawayPrefix(cfg.prefix);
      if (!name || !String(name).toUpperCase().startsWith(pref.toUpperCase())) {
        throw new Error(`create_doc refused: "${name}" must start with "${pref}"`);
      }
      const r = await sess.api('POST', '/api/resource/' + encodeURIComponent(act.doctype), { doctype: act.doctype, ...act.values });
      if (r.status >= 300) throw new Error(`create_doc ${act.doctype} -> HTTP ${r.status}`);
      const created = r.body && r.body.data ? r.body.data.name : name;
      if (ctx.onCreated) ctx.onCreated({ doctype: act.doctype, name: created, owner: cfg.user });
      break;
    }
    default: throw new Error(`unknown action: ${act.do}`);
  }
}

module.exports = {
  sleep, slug, pad, shotName, throwawayPrefix, withRetry, sortKeys, stableJson, stableLine, writeJson, appendJsonl,
  nowIso, parseArgs, parseOnly, normalizeConfig, absUrl,
  pngSize, decodePng, isSingleColour, isBlankPng, diffPng,
  loadPlaywright, launchArgs, Session, login, go, reveal, setValue, setReportFilter, activateTab, expandSection,
  applyTheme, applyDir, shoot, register, HOOKS, loadHooks, ACTION_NAMES, runAction,
};
