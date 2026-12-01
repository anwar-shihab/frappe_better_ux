#!/usr/bin/env node
/* ui_lint.js - deterministic UI lint for static HTML mock-ups (and URLs).
 * Needs Node 18+ and Playwright (found through NODE_PATH). Run: node scripts/ui_lint.js --mocks <dir> --prefix <app prefix>
 * Rules are data: scripts/ui_lint_rules.json (allowed sets and thresholds), overridable with --rules and --set.
 * Docs: references/controls-spec.md and docs/ui-lint.md. Exit 0 clean, 1 error-level finding or run error, 2 crash or usage.
 * Generic on purpose: only `classPrefix` and the selector lists in the rules file know about an app.
 * The report has no timestamps and is sorted, so two runs on unchanged input are byte-identical.
 */
'use strict';
const fs = require('fs');
const path = require('path');
const { pathToFileURL } = require('url');

/* ------------------------------------------------------------------ colour helpers (Node side) */
const lum = (c) => {
  const f = (v) => { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); };
  return 0.2126 * f(c[0]) + 0.7152 * f(c[1]) + 0.0722 * f(c[2]);
};
const contrast = (a, b) => { const la = lum(a), lb = lum(b); return (Math.max(la, lb) + 0.05) / (Math.min(la, lb) + 0.05); };
const flatten = (fg, bg) => { const a = fg[3] == null ? 1 : fg[3]; return [0, 1, 2].map((i) => Math.round(fg[i] * a + bg[i] * (1 - a))); };
const near = (a, b, tol) => Math.abs(a[0] - b[0]) <= tol && Math.abs(a[1] - b[1]) <= tol && Math.abs(a[2] - b[2]) <= tol;
const hsl = (c) => {
  const r = c[0] / 255, g = c[1] / 255, b = c[2] / 255, mx = Math.max(r, g, b), mn = Math.min(r, g, b), d = mx - mn;
  let h = 0; const l = (mx + mn) / 2; const s = d === 0 ? 0 : d / (1 - Math.abs(2 * l - 1));
  if (d) { if (mx === r) h = ((g - b) / d) % 6; else if (mx === g) h = (b - r) / d + 2; else h = (r - g) / d + 4; h *= 60; if (h < 0) h += 360; }
  return { h, s, l };
};
const r1 = (n) => Math.round(n * 10) / 10;
const r2 = (n) => Math.round(n * 100) / 100;

/* ------------------------------------------------------------------ in-page extraction */
/* Runs inside the browser. Returns plain JSON. No rule decisions here, only measurements. */
function extractInPage(cfg) {
  const S = cfg.selectors;
  const r1 = (n) => Math.round(n * 10) / 10;
  const r2 = (n) => Math.round(n * 100) / 100;
  const flatten = (fg, bg) => { const a = fg[3] == null ? 1 : fg[3]; return [0, 1, 2].map((i) => Math.round(fg[i] * a + bg[i] * (1 - a))); };
  const st = document.createElement('style');
  st.textContent = '*,*::before,*::after{transition:none!important;animation:none!important;caret-color:transparent!important}';
  document.head.appendChild(st);
  const cvs = document.createElement('canvas'); cvs.width = cvs.height = 1;
  const cx = cvs.getContext('2d', { willReadFrequently: true });
  const cc = new Map();
  const col = (s) => {
    if (cc.has(s)) return cc.get(s);
    let m, out = null;
    if ((m = /^rgba?\(([^)]+)\)$/.exec(s))) {
      const p = m[1].split(/[ ,/]+/).filter(Boolean).map(Number); out = [p[0], p[1], p[2], p.length > 3 ? p[3] : 1];
    } else if ((m = /^color\(srgb\s+([^)]+)\)$/.exec(s))) {
      const p = m[1].split(/[ /]+/).filter(Boolean).map(Number); out = [Math.round(p[0] * 255), Math.round(p[1] * 255), Math.round(p[2] * 255), p.length > 3 ? p[3] : 1];
    } else if (s && s !== 'none') {
      cx.clearRect(0, 0, 1, 1); cx.fillStyle = '#000'; cx.fillStyle = s; cx.fillRect(0, 0, 1, 1);
      const d = cx.getImageData(0, 0, 1, 1).data; out = [d[0], d[1], d[2], d[3] / 255];
    }
    cc.set(s, out); return out;
  };
  const px = (v) => parseFloat(v) || 0;
  const vis = (el) => { try { return el.checkVisibility({ checkOpacity: true, checkVisibilityCSS: true }); } catch (e) { return true; } };
  const ignored = (el) => !!el.closest(S.ignore);
  const rectOf = (el) => { const r = el.getBoundingClientRect(); return { l: r1(r.left), r: r1(r.right), t: r1(r.top + scrollY), b: r1(r.bottom + scrollY), w: r1(r.width), h: r1(r.height) }; };
  const ids = new Map(); const els = [];
  const idOf = (el) => { if (!el) return -1; if (!ids.has(el)) { ids.set(el, els.length); els.push(el); } return ids.get(el); };
  const sel = (el) => {
    const parts = [];
    for (let e = el; e && e.nodeType === 1 && e !== document.documentElement; e = e.parentElement) {
      let s = e.tagName.toLowerCase();
      if (e.id) { parts.unshift(s + '#' + e.id); break; }
      const cls = [...e.classList].filter((c) => !/^\d/.test(c)).slice(0, 2);
      if (cls.length) s += '.' + cls.join('.');
      const p = e.parentElement;
      if (p) { const sib = [...p.children].filter((c) => c.tagName === e.tagName); if (sib.length > 1) s += ':nth-of-type(' + (sib.indexOf(e) + 1) + ')'; }
      parts.unshift(s);
      if (parts.length >= 7) break;
    }
    return parts.join(' > ');
  };
  const pageBg = () => {
    for (const e of [document.body, document.documentElement]) { const c = col(getComputedStyle(e).backgroundColor); if (c && c[3] > 0.99) return c.slice(0, 3); }
    return [255, 255, 255];
  };
  const base = pageBg();
  /* effective background behind an element's own content, flattened */
  const effBg = (el, includeSelf) => {
    const layers = []; let unknown = false;
    for (let e = includeSelf ? el : el.parentElement; e; e = e.parentElement) {
      const cs = getComputedStyle(e); const c = col(cs.backgroundColor);
      if (cs.backgroundImage && cs.backgroundImage !== 'none') { if (!c || c[3] < 0.99) unknown = true; }
      if (c && c[3] > 0) { layers.push(c); if (c[3] >= 0.99) break; }
    }
    let b = base.slice();
    for (let i = layers.length - 1; i >= 0; i--) b = flatten(layers[i], b);
    return { rgb: b, unknown };
  };
  const chainOpacity = (el) => { let o = 1; for (let e = el; e; e = e.parentElement) o *= parseFloat(getComputedStyle(e).opacity); return o; };
  const textColor = (el) => { const cs = getComputedStyle(el); return col(el instanceof SVGElement ? cs.fill : cs.color); };

  const out = { page: {}, controls: [], badges: [], rows: [], texts: [], progress: [], clipped: [], offscreen: [], tokens: {} };
  const vw = document.documentElement.clientWidth;
  out.page = { vw, scrollW: document.documentElement.scrollWidth, scrollH: document.documentElement.scrollHeight, title: document.title, base };

  /* tokens: resolve every token string used by rules to rgba in this theme */
  const probe = document.createElement('i'); probe.style.cssText = 'position:absolute;visibility:hidden;inline-size:1px;block-size:1px';
  document.body.appendChild(probe);
  for (const t of cfg.tokenStrings) {
    probe.style.backgroundColor = ''; probe.style.backgroundColor = t;
    const c = col(getComputedStyle(probe).backgroundColor);
    if (c && (c[3] > 0 || /^(transparent)$/i.test(t))) out.tokens[t] = c;
  }
  probe.remove();

  /* controls */
  let ctrlEls = [...document.querySelectorAll(S.control)].filter((e) => !e.matches(S.controlExclude) && !ignored(e) && vis(e));
  ctrlEls = ctrlEls.filter((e) => !ctrlEls.some((o) => o !== e && e.contains(o)));
  const regionEl = (el) => { const r = el.parentElement && el.parentElement.closest(S.region); return r; };
  const ctrlSet = new Set(ctrlEls);
  const groupOf = (el) => {
    let c = el.parentElement;
    for (let i = 0; i < 3 && c && c !== document.body; i++, c = c.parentElement) {
      let n = 0; for (const o of ctrlEls) if (c.contains(o)) n++;
      if (n > 1) return c;
    }
    return null;
  };
  const rowCands = new Set([...document.querySelectorAll(S.row)].filter((e) => vis(e)));
  const rowOf = (el) => { for (let e = el.parentElement; e && e !== document.body; e = e.parentElement) if (rowCands.has(e)) return e; return null; };
  const snap = (el) => { const c = getComputedStyle(el); return [c.outlineStyle, c.outlineWidth, c.outlineColor, c.boxShadow, c.backgroundColor, c.borderTopColor, c.color, c.textDecorationLine, c.borderTopWidth].join('|'); };
  const lineCount = (el) => {
    const tops = new Set(); const w = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
    for (let n = w.nextNode(); n; n = w.nextNode()) {
      if (!n.nodeValue.trim()) continue; const rg = document.createRange(); rg.selectNodeContents(n);
      for (const r of rg.getClientRects()) if (r.width > 1 && r.height > 1) tops.add(Math.round(r.top / 3));
    }
    return tops.size;
  };
  for (const el of ctrlEls) {
    const cs = getComputedStyle(el); const rc = rectOf(el);
    const icons = [...el.querySelectorAll(S.icon)].filter((i) => vis(i)).map((i) => { const r = i.getBoundingClientRect(); return { w: r1(r.width), h: r1(r.height), l: r1(r.left - el.getBoundingClientRect().left), r: r1(el.getBoundingClientRect().right - r.right) }; });
    if (el.matches(S.icon) && !icons.length) { /* the control itself is an icon element */ }
    let visText = ''; const tw = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
    for (let n = tw.nextNode(); n; n = tw.nextNode()) { const t = n.nodeValue.trim(); if (!t) continue; const pr = n.parentElement.getBoundingClientRect(); if (pr.width >= 4 && pr.height >= 4) visText += t + ' '; }
    visText = visText.trim();
    const textNode = (() => { const w = document.createTreeWalker(el, NodeFilter.SHOW_TEXT); for (let n = w.nextNode(); n; n = w.nextNode()) if (n.nodeValue.trim()) return n; return null; })();
    const lead = icons.length && textNode ? (el.compareDocumentPosition(textNode) && [...el.querySelectorAll(S.icon)][0].compareDocumentPosition(textNode) & Node.DOCUMENT_POSITION_FOLLOWING ? 'lead' : 'trail') : null;
    const dis = el.matches(':disabled') || el.getAttribute('aria-disabled') === 'true';
    let focusChanged = null, disabledDiffers = null;
    if (!dis) {
      const before = snap(el);
      try { el.focus({ focusVisible: true, preventScroll: true }); } catch (e) { try { el.focus(); } catch (e2) { /* ignore */ } }
      if (document.activeElement === el) { focusChanged = snap(el) !== before; el.blur(); }
    } else {
      const cl = el.cloneNode(true); cl.removeAttribute('disabled'); cl.removeAttribute('aria-disabled');
      cl.className = [...el.classList].filter((c) => !/disabled/i.test(c)).join(' ');
      el.after(cl); const a = getComputedStyle(el), b = getComputedStyle(cl);
      const d = (x, y) => { const p = col(x), q = col(y); return p && q ? Math.abs(p[0] - q[0]) + Math.abs(p[1] - q[1]) + Math.abs(p[2] - q[2]) + Math.abs(p[3] - q[3]) * 255 : 0; };
      disabledDiffers = Math.abs(parseFloat(a.opacity) - parseFloat(b.opacity)) > 0.1 || d(a.color, b.color) > 20 || d(a.backgroundColor, b.backgroundColor) > 12 || a.cursor !== b.cursor || a.textDecorationLine !== b.textDecorationLine;
      cl.remove();
    }
    const reg = regionEl(el); const grp = groupOf(el); const row = rowOf(el);
    const cb = cs.backgroundColor, c = col(cb);
    out.controls.push({
      id: idOf(el), sel: sel(el), tag: el.tagName.toLowerCase(), cls: [...el.classList].join(' '), text: (visText || el.getAttribute('aria-label') || '').slice(0, 60),
      rect: rc, hit: (() => { const b = getComputedStyle(el, '::before'); return b.content !== 'none' && b.position === 'absolute' ? { w: Math.max(rc.w, px(b.width) || 0), h: Math.max(rc.h, px(b.height) || 0) } : { w: rc.w, h: rc.h }; })(), bg: c, color: col(cs.color), borderW: px(cs.borderTopWidth), borderStyle: cs.borderTopStyle, border: col(cs.borderTopColor), radius: px(cs.borderTopLeftRadius),
      padL: px(cs.paddingLeft), padR: px(cs.paddingRight), padT: px(cs.paddingTop), padB: px(cs.paddingBottom), fontSize: px(cs.fontSize), fontWeight: parseInt(cs.fontWeight, 10),
      underline: cs.textDecorationLine.includes('underline'), parentBg: effBg(el, false).rgb, dir: getComputedStyle(el).direction,
      lines: lineCount(el), overflowX: (el.scrollWidth > el.clientWidth + 1) && (el.textContent || "").trim().length > 0, icons, iconOnly: icons.length > 0 && !visText, iconPos: lead,
      label: !!(el.getAttribute('aria-label') || el.getAttribute('aria-labelledby') || (el.textContent || '').trim()), titleOnly: !el.getAttribute('aria-label') && !el.getAttribute('aria-labelledby') && !(el.textContent || '').trim() && !!el.getAttribute('title'),
      disabled: dis, focusChanged, disabledDiffers, isLink: el.tagName === 'A',
      region: reg ? idOf(reg) : -1, regionSel: reg ? sel(reg) : '', regionCls: reg ? (reg.className && reg.className.baseVal === undefined ? reg.className : '') + ' ' + (reg.getAttribute('role') || '') + ' ' + reg.tagName.toLowerCase() : '',
      group: grp ? idOf(grp) : -1, row: row ? idOf(row) : -1, inDialog: !!el.closest(S.dialog), dim: chainOpacity(el),
    });
  }

  /* link actions in rows (R16): anchors that are not button-like but sit in a row/banner action lane */
  out.linkActions = [];
  for (const a of document.querySelectorAll('a[href], a[role=link], [role=link]')) {
    if (ctrlSet.has(a) || a.closest(S.controlExclude) || ignored(a) || !vis(a)) continue;
    const row = rowOf(a); const reg = regionEl(a); if (!row && !(reg && reg.matches('[class*=callout],[class*=banner],[role=alert]'))) continue;
    const parent = a.parentElement; const own = (a.textContent || '').trim();
    const ptxt = (parent.textContent || '').trim();
    out.linkActions.push({ id: idOf(a), sel: sel(a), text: own.slice(0, 60), rect: rectOf(a), inProse: ptxt.length - own.length > cfg.R16.proseSlackChars && !a.matches('td a'), nav: !!a.closest('nav,[role=navigation]'), color: col(getComputedStyle(a).color), row: row ? idOf(row) : -1 });
  }

  /* badges */
  const badgeEls = [...document.querySelectorAll(S.badge)].filter((e) => vis(e) && !ctrlSet.has(e) && !ignored(e) && !e.querySelector(S.control) && (e.textContent || '').trim().length > 0 && (e.textContent || '').trim().length <= 28 && e.getBoundingClientRect().height <= 36 && !e.querySelector('div,p,ul'));
  const leafBadges = badgeEls.filter((e) => !badgeEls.some((o) => o !== e && e.contains(o)));
  for (const el of leafBadges) {
    const cs = getComputedStyle(el); const rc = rectOf(el);
    const list = el.closest('nav, aside, ul, ol, [role=list], [class*=sidebar], [class*=side], table, [class*=card], section') || document.body;
    out.badges.push({ id: idOf(el), sel: sel(el), text: (el.textContent || '').trim(), rect: rc, bg: col(cs.backgroundColor), color: col(cs.color), border: col(cs.borderTopColor), borderW: px(cs.borderTopWidth), radius: px(cs.borderTopLeftRadius), fontSize: px(cs.fontSize), fontWeight: parseInt(cs.fontWeight, 10), parentBg: effBg(el, false).rgb, parent: idOf(el.parentElement), list: idOf(list), listSel: sel(list), display: cs.display });
  }

  /* rows */
  const parents = new Map();
  for (const r of rowCands) { if (r.matches(S.control) || ignored(r)) continue; const p = r.parentElement; if (!p) continue; if (!parents.has(p)) parents.set(p, []); parents.get(p).push(r); }
  const iconIn = (r) => { const rr = r.getBoundingClientRect(); const rtl = getComputedStyle(r).direction === 'rtl'; for (const i of r.querySelectorAll(S.icon)) { if (!vis(i) || i.closest(S.control)) continue; const b = i.getBoundingClientRect(); const off = rtl ? rr.right - b.right : b.left - rr.left; if (off < 72 && b.width >= 10 && b.width <= 40) return { w: r1(b.width), h: r1(b.height), off: r1(off) }; } return null; };
  for (const [p, list] of parents) {
    const groups = new Map();
    for (const r of list) { const k = r.tagName + '|' + r.className + '|' + (r.getAttribute('role') || ''); if (!groups.has(k)) groups.set(k, []); groups.get(k).push(r); }
    for (const [k, g] of groups) {
      const vg = g.filter((r) => r.getBoundingClientRect().height >= 16 && !r.closest('thead')); if (vg.length < 2) continue;
      const rows = vg.map((r) => {
        const rr = r.getBoundingClientRect(); const rtl = getComputedStyle(r).direction === 'rtl';
        const cs = [...r.querySelectorAll(S.control)].filter((c) => ctrlSet.has(c)); const act = cs.length ? cs[cs.length - 1] : null;
        let a = null; if (act) { const b = act.getBoundingClientRect(); a = { start: r1(rtl ? rr.right - b.right : b.left - rr.left), end: r1(rtl ? b.left - rr.left : rr.right - b.right), sel: sel(act) }; }
        const dim = chainOpacity(r);
        return { id: idOf(r), sel: sel(r), h: r1(rr.height), action: a, lead: iconIn(r), dim, hasText: (r.textContent || '').trim().length > 0 };
      });
      out.rows.push({ parent: idOf(p), parentSel: sel(p), key: k, rows });
    }
  }

  /* texts (contrast, size, dimming) */
  const seen = new Set(); const tw = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  for (let n = tw.nextNode(); n && out.texts.length < 6000; n = tw.nextNode()) {
    if (!n.nodeValue.trim()) continue; const el = n.parentElement; if (!el || seen.has(el) || ignored(el) || !vis(el)) continue;
    seen.add(el); const cs = getComputedStyle(el); const rc = el.getBoundingClientRect(); if (rc.width < 1 || rc.height < 1) continue;
    const tc = textColor(el); if (!tc) continue; const bg = effBg(el, true); const op = chainOpacity(el);
    const eff = flatten([tc[0], tc[1], tc[2], tc[3] * op], bg.rgb);
    out.texts.push({ id: idOf(el), sel: sel(el), text: n.nodeValue.trim().slice(0, 50), fg: eff, bg: bg.rgb, bgUnknown: bg.unknown, size: px(cs.fontSize), weight: parseInt(cs.fontWeight, 10), opacity: r2(op), caption: el.matches(S.caption) || !!el.closest(S.caption), disabled: !!el.closest(':disabled, [aria-disabled=true]'), inControl: !!el.closest(S.control), inDialog: !!el.closest(S.dialog) });
  }

  /* progress fills */
  for (const el of document.querySelectorAll(S.progress)) {
    if (!vis(el) || ignored(el)) continue; const cs = getComputedStyle(el); const c = col(cs.backgroundColor);
    if (!c || c[3] < 0.5) continue; const r = el.getBoundingClientRect(); if (r.height > 16 || r.width < 4) continue;
    out.progress.push({ id: idOf(el), sel: sel(el), bg: c, parentBg: effBg(el, false).rgb, color: col(cs.color) });
  }

  /* clipped / overflowing text containers and off-screen leaves */
  const all = [...document.body.querySelectorAll('*')].slice(0, 6000);
  for (const el of all) {
    if (ignored(el) || el instanceof SVGElement) continue; const cs = getComputedStyle(el);
    const clips = /hidden|clip/.test(cs.overflowX) || /hidden|clip/.test(cs.overflowY);
    const isUiBox = ctrlSet.has(el) || leafBadges.includes(el);
    if ((clips || isUiBox) && el.clientWidth > 0 && (el.scrollWidth > el.clientWidth + 1) && (el.textContent || '').trim() && vis(el)) {
      out.clipped.push({ id: idOf(el), sel: sel(el), text: (el.textContent || '').trim().slice(0, 50), sw: el.scrollWidth, cw: el.clientWidth, ellipsis: cs.textOverflow === 'ellipsis', title: !!el.getAttribute('title'), ui: isUiBox && !clips });
    }
  }
  const scrollParent = (el) => { for (let e = el.parentElement; e && e !== document.body; e = e.parentElement) { const o = getComputedStyle(e); if (/auto|scroll|hidden|clip/.test(o.overflowX) && e.scrollWidth <= e.clientWidth + 1) { /* clipping, not scroller */ } if (/auto|scroll/.test(o.overflowX)) return true; } return false; };
  for (const el of all) {
    if (el.children.length || !(el.textContent || '').trim() || ignored(el) || !vis(el) || el instanceof SVGElement) continue;
    const r = el.getBoundingClientRect(); const cs = getComputedStyle(el); if (cs.position === 'fixed') continue;
    if ((r.right > vw + 2 || r.left < -2) && !scrollParent(el)) out.offscreen.push({ id: idOf(el), sel: sel(el), text: (el.textContent || '').trim().slice(0, 40), l: r1(r.left), r: r1(r.right) });
  }
  out.offscreen = out.offscreen.slice(0, 20);
  st.remove();
  return out;
}

/* ------------------------------------------------------------------ rules */
function deepMerge(t, s) { for (const k of Object.keys(s)) { if (s[k] && typeof s[k] === 'object' && !Array.isArray(s[k]) && t[k] && typeof t[k] === 'object' && !Array.isArray(t[k])) deepMerge(t[k], s[k]); else t[k] = s[k]; } return t; }
/* Replace the {prefix} token in every string of the rules (selectors, ignore lists, page variants). */
function applyPrefix(node, prefix) {
  if (typeof node === 'string') return node.split('{prefix}').join(prefix);
  if (Array.isArray(node)) return node.map((x) => applyPrefix(x, prefix));
  if (node && typeof node === 'object') { const o = {}; for (const k of Object.keys(node)) o[k] = applyPrefix(node[k], prefix); return o; }
  return node;
}
/* Order of precedence, lowest first: rules file, controls spec block (```json ui-lint), --set overrides. */
function loadRules(file, controlsSpecFile, prefix, sets) {
  let rules = JSON.parse(fs.readFileSync(file, 'utf8'));
  if (controlsSpecFile && fs.existsSync(controlsSpecFile)) {
    const md = fs.readFileSync(controlsSpecFile, 'utf8'); const m = /```json\s+ui-lint\s*\n([\s\S]*?)```/.exec(md);
    if (m) {
      try { deepMerge(rules, JSON.parse(m[1])); rules._controlsSpec = path.basename(controlsSpecFile); } catch (e) { rules._controlsSpecError = String(e.message); }
    }
  }
  for (const [keyPath, value] of sets || []) {
    const keys = keyPath.split('.'); let t = rules;
    for (let i = 0; i < keys.length - 1; i++) { if (!t[keys[i]] || typeof t[keys[i]] !== 'object') t[keys[i]] = {}; t = t[keys[i]]; }
    t[keys[keys.length - 1]] = value;
  }
  if (prefix) rules.classPrefix = prefix;
  rules = applyPrefix(rules, rules.classPrefix || 'app');
  return rules;
}

function tokenStrings(rules) {
  const s = new Set(['transparent']);
  const add = (a) => (a || []).forEach((x) => s.add(x));
  for (const v of Object.values(rules.R5.variants)) { add(v.bg); add(v.fg); add(v.border); }
  add(rules.R5.border);
  for (const v of Object.values(rules.R7.styles)) { add(v.bg); add(v.fg); }
  return [...s].sort();
}
const globRe = (g) => new RegExp(g.split('*').map((x) => x.replace(/[.+?^${}()|[\]\\]/g, '\\$&')).join('.*'));
const fileIgnored = (list, file) => (list || []).some((g) => globRe(g).test(file));

function classify(c, T, rules) {
  /* visual variant from computed style; returns {variant, bgFlat, fgFlat} */
  const parent = c.parentBg; const bgA = c.bg ? c.bg[3] : 0;
  let bgFlat = c.bg && bgA > 0.04 ? flatten(c.bg, parent) : null;
  if (bgFlat && near(bgFlat, parent, 2)) bgFlat = null; /* fill equals its surroundings: no visible fill */
  const fgFlat = c.color ? flatten(c.color, bgFlat || parent) : [0, 0, 0];
  const hasBorder = c.borderW >= 0.5 && c.borderStyle !== 'none' && c.border && c.border[3] > 0.1;
  const borderFlat = hasBorder ? flatten(c.border, bgFlat || parent) : null;
  let variant;
  if (bgFlat) {
    const hs = hsl(bgFlat); const cr = contrast(bgFlat, parent);
    const red = hs.s > 0.3 && (hs.h < 20 || hs.h > 340);
    if (red) variant = 'danger';
    else if (cr >= rules.R5.fillMinContrastForPrimary || (hs.s > 0.35 && hs.l < 0.6)) variant = 'primary';
    else variant = 'secondary';
  } else if (hasBorder && contrast(borderFlat, parent) > 1.15) variant = 'outline';
  else {
    const hs = hsl(fgFlat);
    variant = hs.s > 0.35 && c.underline !== undefined && hs.l < 0.7 ? 'link' : (hs.s > 0.35 ? 'link' : 'ghost');
  }
  return { variant, bgFlat, fgFlat, borderFlat };
}

function applyRules(run, rules, memo) {
  const F = []; const D = run.data; const T = D.tokens;
  const tol = rules.tolerance.color; const px = rules.tolerance.px;
  const add = (rule, sub, severity, selector, message, data) => F.push({ file: run.file, variant: run.variant, mode: run.theme + '-' + run.dir, rule, sub: sub || '', severity, selector: selector || '', message, data: data || {} });
  const tk = (list) => (list || []).map((t) => T[t]).filter(Boolean);
  const inList = (rgb, list, a) => tk(list).some((t) => near(t[3] < 0.99 ? flatten(t, a) : t, rgb, tol));
  const skip = (r) => fileIgnored(rules[r].ignoreFiles, run.file);

  /* page-level */
  if (D.page.scrollW > D.page.vw + 1 && rules.R12) add('R12', 'page-overflow', rules.R12.severity, 'html', 'Page scrolls horizontally', { scrollWidth: D.page.scrollW, viewport: D.page.vw });

  const controls = D.controls; const byId = new Map(controls.map((c) => [c.id, c]));
  for (const c of controls) { Object.assign(c, classify(c, T, rules)); }

  /* R1 heights, R21 radius, R20 padding symmetry */
  for (const c of controls) {
    if (!rules.R1.heights.some((h) => Math.abs(h - c.rect.h) <= px)) add('R1', 'height', rules.R1.severity, c.sel, `Button "${c.text}" is ${c.rect.h}px high; allowed ${rules.R1.heights.join('/')}`, { height: c.rect.h, allowed: rules.R1.heights });
    if (!c.iconOnly && c.variant !== 'link' && Math.abs(c.padL - c.padR) > rules.R20.tolerancePx) add('R20', 'padding-asymmetric', rules.R20.severity, c.sel, `Button "${c.text}" has uneven inline padding ${c.padL}/${c.padR}px`, { padL: c.padL, padR: c.padR });
    if ((c.bgFlat || c.borderFlat) && !rules.R21.radius.some((r) => Math.abs(r - c.radius) <= px)) add('R21', 'radius', rules.R21.severity, c.sel, `Button "${c.text}" radius ${c.radius}px; allowed ${rules.R21.radius.join('/')}`, { radius: c.radius });
  }
  /* R2 wrapping */
  for (const c of controls) if (c.lines > 1 || c.overflowX) add('R2', c.lines > 1 ? 'wraps' : 'overflow', rules.R2.severity, c.sel, c.lines > 1 ? `Button "${c.text}" label wraps onto ${c.lines} lines (${c.rect.w}px wide)` : `Button "${c.text}" content is wider than the button`, { lines: c.lines, width: c.rect.w });

  /* R3 primary count */
  const primaries = controls.filter((c) => c.variant === 'primary' && !c.disabled);
  if (!skip('R3')) {
    const byReg = new Map();
    for (const c of primaries) { if (c.inDialog) { const k = 'dlg:' + c.region; if (!byReg.has(k)) byReg.set(k, []); byReg.get(k).push(c); continue; } const k = String(c.region); if (!byReg.has(k)) byReg.set(k, []); byReg.get(k).push(c); }
    for (const [k, list] of byReg) if (list.length > rules.R3.maxPerRegion) add('R3', 'region', rules.R3.severity, list[0].regionSel || 'body', `${list.length} primary buttons in one region (${list.map((x) => '"' + x.text + '"').join(', ')}); max ${rules.R3.maxPerRegion}`, { labels: list.map((x) => x.text) });
    const page = primaries.filter((c) => !c.inDialog);
    if (controls.length && page.length !== rules.R3.pageExact && !controls.every((c) => c.inDialog)) add('R3', 'page', rules.R3.pageSeverity, 'body', `${page.length} primary buttons on the page; exactly ${rules.R3.pageExact} expected`, { count: page.length, labels: page.map((x) => x.text) });
  }

  /* R4 sibling consistency + R19 hierarchy, over adjacent same-row chains per group */
  const groups = new Map();
  for (const c of controls) if (c.group >= 0) { if (!groups.has(c.group)) groups.set(c.group, []); groups.get(c.group).push(c); }
  const chains = [];
  for (const [g, list] of [...groups].sort((a, b) => a[0] - b[0])) {
    const sorted = list.slice().sort((a, b) => a.rect.t - b.rect.t || a.rect.l - b.rect.l); const used = new Set();
    for (const s of sorted) {
      if (used.has(s.id)) continue; const chain = [s]; used.add(s.id);
      for (const o of sorted) { if (used.has(o.id)) continue; const cy = (o.rect.t + o.rect.b) / 2; const sameRow = chain.some((m) => Math.abs((m.rect.t + m.rect.b) / 2 - cy) <= Math.max(m.rect.h, o.rect.h) / 2); const adj = chain.some((m) => Math.min(Math.abs(m.rect.l - o.rect.r), Math.abs(o.rect.l - m.rect.r)) <= rules.R4.adjacentGapPx); if (sameRow && adj) { chain.push(o); used.add(o.id); } }
      if (chain.length > 1) chains.push(chain.sort((a, b) => a.rect.l - b.rect.l));
    }
  }
  for (const ch of chains) {
    const real = ch.filter((c) => c.variant !== 'link' || c.bgFlat);
    const prop = { height: (c) => c.rect.h, fontSize: (c) => c.fontSize, radius: (c) => c.radius, paddingBlock: (c) => c.padT + c.padB, paddingInline: (c) => c.padL + c.padR, fontWeight: (c) => c.fontWeight };
    for (const p of rules.R4.props) {
      const pool = (p === 'paddingInline' ? real.filter((c) => !c.iconOnly) : real); if (pool.length < 2) continue;
      const vals = pool.map(prop[p]); const mn = Math.min(...vals), mx = Math.max(...vals); const tolp = p === 'fontWeight' ? 100 : (p === 'paddingInline' ? 1.5 : px);
      if (mx - mn >= tolp + (p === 'fontWeight' ? 0 : 0.0001) && (p !== 'fontWeight' || mx - mn >= 100)) add('R4', p, rules.R4.severity, pool[0].sel, `Sibling buttons differ in ${p}: ${pool.map((c) => `"${c.text}"=${r1(prop[p](c))}`).join(', ')}`, { values: vals });
    }
    const sig = (c) => c.variant;
    const regionCls = ch[0].regionCls || ''; const inHier = new RegExp(rules.R19.regionPattern, 'i').test(regionCls + ' ' + (ch[0].regionSel || ''));
    const solid = ch.filter((c) => c.variant === 'primary' || c.variant === 'secondary' || c.variant === 'outline');
    if (inHier && solid.length >= 2 && new Set(solid.map(sig)).size === 1 && solid.length === ch.length) add('R19', 'no-hierarchy', rules.R19.severity, ch[0].sel, `Buttons ${ch.map((c) => '"' + c.text + '"').join(' + ')} share one style (${solid[0].variant}); make one primary and the other secondary/ghost`, { variants: ch.map(sig) });
    /* R6 mixed icons */
    const withIcon = ch.filter((c) => !c.iconOnly && c.icons.length), without = ch.filter((c) => !c.iconOnly && !c.icons.length);
    if (withIcon.length && without.length && ch.filter((c) => !c.iconOnly).length > 1) add('R6', 'mixed-icons', rules.R6.mixedIconsSeverity, ch[0].sel, `Sibling buttons mix icon and no-icon: with ${withIcon.map((c) => '"' + c.text + '"').join(',')}; without ${without.map((c) => '"' + c.text + '"').join(',')}`, {});
    const kinds = new Set(ch.filter((c) => c.iconOnly).map((c) => c.icons.map((i) => i.w).join(',')));
    void kinds;
  }

  /* R5 variants and tokens */
  for (const c of controls) {
    if (c.disabled) continue;
    if (!rules.R5.allowedVariants.includes(c.variant)) { add('R5', 'variant', rules.R5.severity, c.sel, `Button "${c.text}" uses a "${c.variant}" style that is not in the allowed set (${rules.R5.allowedVariants.join(', ')})`, { variant: c.variant }); continue; }
    const v = rules.R5.variants[c.variant] || {}; const bad = [];
    if (c.bgFlat && v.bg && !inList(c.bgFlat, v.bg, c.parentBg)) bad.push('background rgb(' + c.bgFlat.join(',') + ')');
    if (v.fg && !inList(c.fgFlat, v.fg, c.bgFlat || c.parentBg)) bad.push('text colour rgb(' + c.fgFlat.join(',') + ')');
    if (c.borderFlat && !(c.bgFlat && near(c.borderFlat, c.bgFlat, tol)) && !inList(c.borderFlat, rules.R5.border.concat(v.border || []), c.parentBg)) bad.push('border rgb(' + c.borderFlat.join(',') + ')');
    if (bad.length) add('R5', 'tokens', rules.R5.severity, c.sel, `Button "${c.text}" (${c.variant}) has ad-hoc ${bad.join(', ')} that is not a ${c.variant} token`, { variant: c.variant });
  }

  /* R6 icons */
  for (const c of controls) {
    for (const i of c.icons) if (!rules.R6.iconSizes.some((s) => Math.abs(s - i.w) <= px && Math.abs(s - i.h) <= px)) { add('R6', 'icon-size', rules.R6.severity, c.sel, `Icon in "${c.text}" is ${i.w}x${i.h}px; allowed ${rules.R6.iconSizes.join('/')}`, { w: i.w, h: i.h }); break; }
    if (c.iconOnly && !c.label) add('R6', 'aria-label', rules.R6.labelSeverity, c.sel, 'Icon-only button has no aria-label', {});
    else if (c.iconOnly && c.titleOnly) add('R6', 'title-only', 'warn', c.sel, 'Icon-only button has a title but no aria-label', {});
  }

  /* R7 badges */
  const lists = new Map();
  for (const b of D.badges) {
    const bgFlat = b.bg && b.bg[3] > 0.04 ? flatten(b.bg, b.parentBg) : b.parentBg; const fg = flatten(b.color, bgFlat);
    const style = Object.entries(rules.R7.styles).find(([, s]) => inList(bgFlat, s.bg, b.parentBg) && inList(fg, s.fg, bgFlat));
    b.style = style ? style[0] : null;
    if (!style) add('R7', 'style', rules.R7.severity, b.sel, `Badge "${b.text}" is not one of the allowed badge styles (${Object.keys(rules.R7.styles).join('/')}); bg rgb(${bgFlat.join(',')}) text rgb(${fg.join(',')})`, {});
    if (!rules.R7.heights.some((h) => Math.abs(h - b.rect.h) <= 1)) add('R7', 'height', rules.R7.severity, b.sel, `Badge "${b.text}" is ${b.rect.h}px high; allowed ${rules.R7.heights.join('/')}`, { height: b.rect.h });
    if (rules.R7.shape === 'pill' && b.radius < b.rect.h / 2 - 1) add('R7', 'shape', rules.R7.severity, b.sel, `Badge "${b.text}" is not a pill (radius ${b.radius}px, height ${b.rect.h}px)`, {});
    if (!rules.R7.fontSizes.some((s) => Math.abs(s - b.fontSize) <= 0.3)) add('R7', 'font', rules.R7.severity, b.sel, `Badge "${b.text}" font ${b.fontSize}px; allowed ${rules.R7.fontSizes.join('/')}`, { fontSize: b.fontSize });
    if (!lists.has(b.list)) lists.set(b.list, []); lists.get(b.list).push(b);
  }
  for (const [, l] of lists) {
    if (l.length < 2) continue;
    const sigs = new Set(l.map((b) => `${r1(b.rect.h)}|${r1(b.radius >= b.rect.h / 2 - 1 ? 99 : b.radius)}|${b.fontSize}|${b.fontWeight}`));
    if (sigs.size > 1) add('R7', 'mixed-shape', rules.R7.severity, l[0].listSel, `Badges in one list differ in size/shape/weight: ${l.map((b) => `"${b.text}"=${b.rect.h}px/${b.fontSize}px/${b.fontWeight}`).slice(0, 6).join(', ')}`, {});
    const styles = new Set(l.map((b) => b.style || 'adhoc'));
    if (styles.size > rules.R7.maxStylesPerList) add('R7', 'mixed-tones', 'warn', l[0].listSel, `${styles.size} different badge tones in one list (${[...styles].join(', ')}); max ${rules.R7.maxStylesPerList}`, {});
  }

  /* R8 rows */
  for (const g of (skip("R8") ? [] : D.rows)) {
    const rs = g.rows.filter((r) => r.hasText); if (rs.length < rules.R8.minRows) continue;
    const hs = rs.map((r) => r.h); const mn = Math.min(...hs), mx = Math.max(...hs);
    if (mx - mn > rules.tolerance.rowPx) {
      const freq = {}; hs.forEach((h) => { freq[Math.round(h)] = (freq[Math.round(h)] || 0) + 1; }); const mode = +Object.entries(freq).sort((a, b) => b[1] - a[1] || a[0] - b[0])[0][0];
      add('R8', 'height', rules.R8.severity, g.parentSel, `Rows in one list have different heights ${mn}-${mx}px (most rows ${mode}px); ${rs.filter((r) => Math.abs(r.h - mode) > rules.tolerance.rowPx).length} differ`, { min: mn, max: mx, mode });
    }
    const withAct = rs.filter((r) => r.action);
    if (withAct.length >= 2) {
      const ends = withAct.map((r) => r.action.end), starts = withAct.map((r) => r.action.start);
      const se = Math.max(...ends) - Math.min(...ends), ss = Math.max(...starts) - Math.min(...starts);
      if (se > rules.tolerance.rowPx && ss > rules.tolerance.rowPx) add('R8', 'action-lane', rules.R8.actionLaneSeverity, g.parentSel, `Row actions are not in one lane: end offsets vary ${r1(se)}px, start offsets ${r1(ss)}px`, { endSpread: r1(se), startSpread: r1(ss) });
    }
    const leads = rs.filter((r) => r.lead);
    if (leads.length >= 2) {
      const ws = leads.map((r) => r.lead.w), os = leads.map((r) => r.lead.off);
      if (Math.max(...ws) - Math.min(...ws) > 1 || Math.max(...os) - Math.min(...os) > 1) add('R8', 'lead-icon', rules.R8.leadIconSeverity, g.parentSel, `Leading icons differ across rows: size ${Math.min(...ws)}-${Math.max(...ws)}px, start offset ${Math.min(...os)}-${Math.max(...os)}px`, {});
    }
    for (const r of rs) if (r.dim < rules.R17.minOpacity) { add('R17', 'dimmed-row', rules.R17.severity, r.sel, `Row is dimmed to opacity ${r.dim}; completed rows must stay readable (min ${rules.R17.minOpacity})`, { opacity: r.dim }); }
  }

  /* R9 contrast, R11 size, R17 dim text */
  let n9 = 0;
  for (const t of D.texts) {
    if (t.disabled) continue;
    const large = t.size >= rules.R9.largePx || (t.size >= rules.R9.largeBoldPx && t.weight >= 700);
    const need = large ? rules.R9.large : rules.R9.text;
    if (!t.bgUnknown) { const cr = contrast(t.fg, t.bg); if (cr < need && n9 < rules.R9.maxPerPage) { n9++; add('R9', large ? 'large' : 'text', rules.R9.severity, t.sel, `Text "${t.text}" has contrast ${r2(cr)}:1; needs ${need}:1`, { ratio: r2(cr), need, fg: t.fg, bg: t.bg }); } }
    const minSz = t.caption ? rules.R11.captionMin : rules.R11.min;
    if (t.size < minSz - 0.01) add('R11', t.caption ? 'caption' : 'text', rules.R11.severity, t.sel, `Text "${t.text}" is ${t.size}px; minimum ${minSz}px`, { size: t.size });
    if (t.opacity < rules.R17.minOpacity && !t.inControl) add('R17', 'dimmed-text', rules.R17.severity, t.sel, `Text "${t.text}" is dimmed to opacity ${t.opacity}`, { opacity: t.opacity });
  }
  /* UI border contrast for outline controls */
  for (const c of controls) if (c.variant === 'outline' && c.borderFlat) { const cr = contrast(c.borderFlat, c.parentBg); if (cr < rules.R9.uiBorder) add('R9', 'ui-border', rules.R9.uiBorderSeverity, c.sel, `Outline of "${c.text}" has contrast ${r2(cr)}:1; needs ${rules.R9.uiBorder}:1`, { ratio: r2(cr) }); }

  /* R10 hit area */
  for (const c of controls) {
    const w = c.hit ? c.hit.w : c.rect.w, h = c.hit ? c.hit.h : c.rect.h; if (w >= rules.R10.min - 0.01 && h >= rules.R10.min - 0.01) continue;
    const hard = w < rules.R10.hardMin - 0.01 || h < rules.R10.hardMin - 0.01;
    add('R10', hard ? 'below-min' : 'below-target', hard ? rules.R10.belowSeverity : rules.R10.severity, c.sel, `Button "${c.text}" hit area ${w}x${h}px; target ${rules.R10.min}x${rules.R10.min}${hard ? ', below the ' + rules.R10.hardMin + 'px minimum' : ''}`, { w, h });
  }
  for (const a of D.linkActions) { if (a.inProse || a.nav) continue; if (a.rect.h < rules.R10.hardMin - 0.01) add('R10', 'link-action', rules.R10.severity, a.sel, `Link "${a.text}" used as an action is ${a.rect.w}x${a.rect.h}px; make it a button (>= ${rules.R10.min}px)`, {}); }

  /* R12 clipping / overflow */
  for (const k of D.clipped) add('R12', k.ui ? 'content-overflow' : 'clipped', k.ui ? rules.R12.severity : rules.R12.clipSeverity, k.sel, `${k.ui ? 'Text sticks out of its box' : 'Text is clipped'} "${k.text}" (${k.sw}px in ${k.cw}px)${k.ellipsis && !k.title ? ' (ellipsis without title)' : ''}`, { scrollWidth: k.sw, clientWidth: k.cw });
  for (const k of D.offscreen) add('R12', 'offscreen', rules.R12.offscreenSeverity, k.sel, `Text "${k.text}" lies outside the viewport (${k.l}..${k.r})`, {});

  /* R14 focus, R15 disabled */
  for (const c of controls) {
    if (!c.disabled && c.focusChanged === false) add('R14', 'no-focus-style', rules.R14.severity, c.sel, `Button "${c.text}" shows no focus-visible change (outline removed?)`, {});
    if (c.disabled && c.disabledDiffers === false) add('R15', 'disabled-same', rules.R15.severity, c.sel, `Disabled button "${c.text}" looks the same as an enabled one`, {});
  }

  /* R16 link as button */
  for (const a of D.linkActions) {
    if (a.inProse || a.nav) continue;
    add('R16', 'link-action', rules.R16.severity, a.sel, `"${a.text}" is a bare text link used as an action in a row/banner; use the button component (ghost or secondary, 28px)`, {});
  }

  /* R18 progress colours */
  const fills = [];
  for (const p of D.progress) {
    const bg = p.bg[3] < 0.99 ? flatten(p.bg, p.parentBg) : p.bg;
    const ok = inList(bg, [].concat(...Object.values(rules.R5.variants).map((v) => v.bg || [])).concat(Object.values(rules.R7.styles).flatMap((s) => s.bg)), p.parentBg) || near(bg, p.parentBg, 8) || inList(bg, ['var(--ink-gray-9)', 'var(--ink-green-6)', 'var(--ink-green-7)', 'var(--ink-blue-6)', 'var(--ink-amber-5)', 'var(--ink-red-6)', 'var(--surface-gray-4)'], p.parentBg);
    fills.push({ p, bg }); if (!ok) add('R18', 'progress-colour', rules.R18.severity, p.sel, `Progress fill rgb(${bg.join(',')}) is not a semantic token colour`, {});
  }
  if (new Set(fills.filter((f) => !near(f.bg, f.p.parentBg, 8)).map((f) => f.bg.join(','))).size > 2) add('R18', 'progress-mixed', rules.R18.severity, 'body', 'More than 2 distinct progress/bar fill colours on one page; colour must carry meaning', {});

  /* store for RTL mirror comparison */
  memo.set(run.key, { controls: controls.map((c) => ({ sel: c.sel, l: c.rect.l, r: c.rect.r, icons: c.icons, text: c.text, vw: D.page.vw })), dir: run.dir });
  if (run.dir === 'rtl') {
    const ltr = memo.get(run.keyLtr);
    if (ltr && rules.R13) {
      const a = ltr.controls, b = controls;
      if (a.length !== b.length) add('R13', 'dom-differs', 'info', 'body', `LTR has ${a.length} controls, RTL has ${b.length}; mirror check skipped`, {});
      else {
        for (let i = 0; i < a.length; i++) {
          const exp = a[i].vw - a[i].r; const got = b[i].rect.l;
          if (Math.abs(exp - got) > rules.R13.tolerancePx) add('R13', 'not-mirrored', rules.R13.severity, b[i].sel, `"${b[i].text}" is not mirrored in RTL: left=${got}px, expected ${r1(exp)}px`, { got, expected: r1(exp) });
          const ia = a[i].icons[0], ib = b[i].icons[0];
          if (ia && ib && Math.abs(ia.l - ib.l) > rules.R13.tolerancePx && Math.abs(ia.l - ib.r) > rules.R13.tolerancePx) add('R13', 'icon-side', rules.R13.severity, b[i].sel, `Icon inside "${b[i].text}" does not swap sides in RTL`, {});
        }
      }
    }
  }
  return F;
}

/* ------------------------------------------------------------------ driver */
function discover(dir) {
  const out = [];
  (function walk(d) { for (const e of fs.readdirSync(d, { withFileTypes: true }).sort((a, b) => a.name.localeCompare(b.name))) { const p = path.join(d, e.name); if (e.isDirectory()) walk(p); else if (/\.html?$/i.test(e.name)) out.push(p); } })(dir);
  return out;
}
const withQuery = (u, kv) => { const [base, hash] = u.split('#'); const sep = base.includes('?') ? '&' : '?'; return base + sep + Object.entries(kv).map(([k, v]) => k + '=' + v).join('&') + (hash ? '#' + hash : ''); };

async function lintTarget(browser, t, rules, opts, memo) {
  const findings = []; const runs = []; const errors = [];
  const cfg = { selectors: rules.selectors, R16: rules.R16, tokenStrings: tokenStrings(rules) };
  for (const dir of opts.dirs) for (const theme of opts.themes) {
    const key = `${t.file}|${t.variant}|${theme}|${dir}`; const keyLtr = `${t.file}|${t.variant}|${theme}|ltr`;
    const ctx = await browser.newContext({ viewport: rules.viewport, colorScheme: theme, locale: dir === 'rtl' ? 'ar' : 'en', reducedMotion: 'reduce' });
    const page = await ctx.newPage(); let failed = 0;
    page.on('requestfailed', () => { failed++; });
    try {
      const url = withQuery(t.url, { theme, dir, tweak: 0 });
      await page.goto(url, { waitUntil: 'load', timeout: 30000 });
      await page.evaluate(([th, d]) => { document.documentElement.setAttribute('data-theme', th); document.documentElement.setAttribute('dir', d); if (document.body) { document.body.setAttribute('data-theme', th); } }, [theme, dir]);
      await page.evaluate(() => document.fonts && document.fonts.ready);
      await page.waitForTimeout(250);
      const data = await page.evaluate(extractInPage, cfg);
      const run = { file: t.file, variant: t.variant, theme, dir, data, key, keyLtr };
      runs.push({ file: t.file, variant: t.variant, mode: theme + '-' + dir, controls: data.controls.length, badges: data.badges.length, rowGroups: data.rows.length, texts: data.texts.length, failedRequests: failed, title: data.page.title });
      findings.push(...applyRules(run, rules, memo));
    } catch (e) { errors.push({ file: t.file, variant: t.variant, mode: theme + '-' + dir, error: String(e.message).split('\n')[0] }); }
    await ctx.close();
  }
  return { findings, runs, errors };
}

function merge(findings) {
  const m = new Map();
  for (const f of findings) {
    const k = [f.file, f.variant, f.rule, f.sub, f.selector, f.message.replace(/[\d.]+/g, '#')].join('\u0001');
    if (!m.has(k)) m.set(k, { ...f, modes: [] }); const e = m.get(k); if (!e.modes.includes(f.mode)) e.modes.push(f.mode);
    if (f.severity === 'error') e.severity = 'error';
  }
  const out = [...m.values()].map((f) => { delete f.mode; f.modes.sort(); return f; });
  const ruleNo = (r) => parseInt(r.slice(1), 10);
  out.sort((a, b) => a.file.localeCompare(b.file) || a.variant.localeCompare(b.variant) || ruleNo(a.rule) - ruleNo(b.rule) || a.sub.localeCompare(b.sub) || a.selector.localeCompare(b.selector) || a.message.localeCompare(b.message));
  return out;
}

function summarise(findings) {
  const byRule = {}, byFile = {}, bySev = { error: 0, warn: 0, info: 0 };
  for (const f of findings) {
    byRule[f.rule] = byRule[f.rule] || { error: 0, warn: 0, info: 0, total: 0 }; byRule[f.rule][f.severity]++; byRule[f.rule].total++;
    byFile[f.file] = byFile[f.file] || { total: 0, error: 0, warn: 0, rules: {} }; byFile[f.file].total++; if (byFile[f.file][f.severity] !== undefined) byFile[f.file][f.severity]++; byFile[f.file].rules[f.rule] = (byFile[f.file].rules[f.rule] || 0) + 1;
    bySev[f.severity] = (bySev[f.severity] || 0) + 1;
  }
  const sortObj = (o) => Object.fromEntries(Object.entries(o).sort((a, b) => a[0].localeCompare(b[0], undefined, { numeric: true })));
  const worst = Object.entries(byFile).map(([file, v]) => ({ file, errors: v.error, warnings: v.warn, total: v.total })).sort((a, b) => b.errors - a.errors || b.total - a.total || a.file.localeCompare(b.file)).slice(0, 15);
  const selCount = {};
  for (const f of findings) if (f.selector && f.severity === 'error') { const k = f.file + ' :: ' + f.selector; selCount[k] = (selCount[k] || 0) + 1; }
  const worstElements = Object.entries(selCount).sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0])).slice(0, 15).map(([k, n]) => ({ element: k, errors: n }));
  return { total: findings.length, bySeverity: bySev, byRule: sortObj(byRule), byFile: sortObj(Object.fromEntries(Object.entries(byFile).map(([k, v]) => [k, { ...v, rules: sortObj(v.rules) }]))), worstFiles: worst, worstElements };
}

const RULE_NAMES = { R1: 'Button height', R2: 'Label wrapping', R3: 'Primary count', R4: 'Sibling consistency', R5: 'Variant and tokens', R6: 'Icons', R7: 'Badges', R8: 'Rows and lanes', R9: 'Contrast', R10: 'Hit area', R11: 'Font size', R12: 'Overflow and clipping', R13: 'RTL mirroring', R14: 'Focus style', R15: 'Disabled style', R16: 'Link as action', R17: 'Dimmed content', R18: 'Progress colour', R19: 'Action hierarchy', R20: 'Padding symmetry', R21: 'Radius' };

function markdown(report) {
  const s = report.summary; const L = [];
  L.push('# UI lint report', '', `Files: ${report.files.length}, runs: ${report.runs.length}, findings: ${s.total} (errors ${s.bySeverity.error}, warnings ${s.bySeverity.warn}, info ${s.bySeverity.info || 0}).`, `Rules: ${report.config.rulesFile}${report.config.controlsSpec ? ', controls spec: ' + report.config.controlsSpec : ' (no controls spec, rules file values used)'}.`, '');
  if (report.errors.length) { L.push('## Run errors', '', ...report.errors.map((e) => `- ${e.file} ${e.variant} ${e.mode}: ${e.error}`), ''); }
  L.push('## Counts per rule', '', '| Rule | Name | Errors | Warnings | Total |', '|---|---|---|---|---|');
  for (const [r, v] of Object.entries(s.byRule)) L.push(`| ${r} | ${RULE_NAMES[r] || ''} | ${v.error} | ${v.warn} | ${v.total} |`);
  const rules = Object.keys(s.byRule);
  L.push('', '## Counts per rule per file', '', `| File | Errors | ${rules.join(' | ')} |`, `|---|---|${rules.map(() => '---').join('|')}|`);
  for (const [f, v] of Object.entries(s.byFile)) L.push(`| ${f} | ${v.error} | ${rules.map((r) => v.rules[r] || '').join(' | ')} |`);
  L.push('', '## Worst files', '', '| File | Errors | Warnings |', '|---|---|---|', ...s.worstFiles.map((w) => `| ${w.file} | ${w.errors} | ${w.warnings} |`));
  L.push('', '## Worst elements', '', '| Element | Errors |', '|---|---|', ...s.worstElements.map((w) => `| ${w.element.replace(/\|/g, '\\|')} | ${w.errors} |`));
  const ex = {}; for (const f of report.findings) { if (!ex[f.rule]) ex[f.rule] = []; if (ex[f.rule].length < 3 && f.severity !== 'info') ex[f.rule].push(f); }
  L.push('', '## Example findings (first 3 per rule)', '');
  for (const r of Object.keys(ex)) { L.push(`### ${r} ${RULE_NAMES[r] || ''}`, ''); for (const f of ex[r]) L.push(`- [${f.severity}] ${f.file}${f.variant ? ' ' + f.variant : ''} (${f.modes.join(', ')}): ${f.message}`); L.push(''); }
  return L.join('\n');
}

const HELP = `usage: ui_lint.js [options]
Lint HTML mock-ups (or URLs) for control, badge, row, contrast and RTL defects. Measures computed styles in a real browser.
  --mocks DIR|FILE    folder (searched for *.html) or one file; default ./mocks
  --prefix NAME       class prefix of the app (replaces {prefix} in the selectors); default from the rules file
  --rules FILE        rules file; default ui_lint_rules.json next to this script
  --set PATH=JSON     override one rule value, repeatable, e.g. --set R1.heights=[28,32] --set R9.text=4.5
  --spec FILE         optional controls spec: a fenced block tagged json ui-lint is deep-merged over the rules
  --filter SUBSTR     only files whose relative path contains SUBSTR, repeatable
  --urls FILE         extra http(s):// or file:// URLs, one per line; '#' starts a comment
  --root DIR          base for the relative file names in the report; default the mocks folder
  --out FILE          JSON report; default ./ui_lint_report.json (the Markdown summary goes next to it)
  --md FILE           Markdown summary path
  --themes LIST       default light,dark         --dirs LIST   default ltr,rtl
  --concurrency N     pages in parallel, default 4
  --quiet             no progress on stderr
  --help              this text
Exit: 0 no error-level finding, 1 at least one error-level finding or run error, 2 usage error or crash.`;

function parseArgs(argv) {
  const o = { mocks: path.resolve('mocks'), prefix: null, rules: path.resolve(__dirname, 'ui_lint_rules.json'), out: path.resolve('ui_lint_report.json'), md: null, themes: ['light', 'dark'], dirs: ['ltr', 'rtl'], files: [], urls: null, concurrency: 4, spec: null, quiet: false, root: null, sets: [] };
  for (let i = 2; i < argv.length; i++) {
    const a = argv[i]; const nx = () => { if (i + 1 >= argv.length) usage('missing value for ' + a); return argv[++i]; };
    if (a === '--mocks') o.mocks = path.resolve(nx()); else if (a === '--rules') o.rules = path.resolve(nx()); else if (a === '--out') o.out = path.resolve(nx());
    else if (a === '--prefix') o.prefix = nx(); else if (a === '--md') o.md = path.resolve(nx()); else if (a === '--themes') o.themes = nx().split(','); else if (a === '--dirs') o.dirs = nx().split(',');
    else if (a === '--filter') o.files.push(nx()); else if (a === '--urls') o.urls = path.resolve(nx()); else if (a === '--concurrency') o.concurrency = Math.max(1, parseInt(nx(), 10) || 1);
    else if (a === '--spec') o.spec = path.resolve(nx()); else if (a === '--quiet') o.quiet = true; else if (a === '--root') o.root = path.resolve(nx());
    else if (a === '--set') { const kv = nx(); const eq = kv.indexOf('='); if (eq < 1) usage('--set needs PATH=JSON'); let v; try { v = JSON.parse(kv.slice(eq + 1)); } catch (e) { v = kv.slice(eq + 1); } o.sets.push([kv.slice(0, eq), v]); }
    else if (a === '--help' || a === '-h') { console.log(HELP); process.exit(0); }
    else usage('unknown option ' + a);
  }
  if (!o.md) o.md = o.out.replace(/\.json$/, '') + '.md';
  return o;
}
function usage(msg) { console.error('ui_lint: ' + msg + '\n\n' + HELP); process.exit(2); }

async function runLint(opts) {
  let chromium;
  try { ({ chromium } = require('playwright')); } catch (e) { throw new Error('playwright not found: set NODE_PATH to the folder that holds it (' + e.message.split('\n')[0] + ')'); }
  const rules = loadRules(opts.rules, opts.spec, opts.prefix, opts.sets);
  const root = opts.root || opts.mocks;
  const targets = [];
  const files = opts.files.length || !opts.urls || fs.existsSync(opts.mocks) ? (fs.existsSync(opts.mocks) && fs.statSync(opts.mocks).isDirectory() ? discover(opts.mocks) : [opts.mocks]) : [];
  for (const f of files) {
    const rel = path.relative(root, f).split(path.sep).join('/');
    if (opts.files.length && !opts.files.some((s) => rel.includes(s))) continue; if (fileIgnored(rules.ignoreFiles, rel)) continue;
    const variants = rules.pageVariants && rules.pageVariants[rel] ? rules.pageVariants[rel] : [''];
    for (const v of variants) targets.push({ file: rel, variant: v, url: pathToFileURL(f).href + v });
  }
  if (opts.urls) for (const line of fs.readFileSync(opts.urls, 'utf8').split('\n').map((x) => x.trim()).filter((x) => x && !x.startsWith('#'))) targets.push({ file: line.split('?')[0], variant: line.includes('?') ? '?' + line.split('?')[1] : '', url: line });
  const browser = await chromium.launch();
  const memo = new Map(); const all = { findings: [], runs: [], errors: [] };
  let idx = 0;
  const worker = async () => { while (idx < targets.length) { const t = targets[idx++]; const r = await lintTarget(browser, t, rules, opts, memo); all.findings.push(...r.findings); all.runs.push(...r.runs); all.errors.push(...r.errors); if (!opts.quiet) process.stderr.write(`linted ${t.file}${t.variant}\n`); } };
  await Promise.all(Array.from({ length: Math.max(1, opts.concurrency) }, worker));
  await browser.close();
  const findings = merge(all.findings);
  const runs = all.runs.sort((a, b) => a.file.localeCompare(b.file) || a.variant.localeCompare(b.variant) || a.mode.localeCompare(b.mode));
  const errors = all.errors.sort((a, b) => (a.file + a.variant + a.mode).localeCompare(b.file + b.variant + b.mode));
  const report = { tool: 'ui_lint', version: 1, config: { rulesFile: path.basename(opts.rules), classPrefix: rules.classPrefix, controlsSpec: rules._controlsSpec || null, themes: opts.themes, dirs: opts.dirs, viewport: rules.viewport }, files: [...new Set(targets.map((t) => t.file))].sort(), runs, errors, summary: summarise(findings), findings };
  return report;
}

module.exports = { runLint, loadRules, applyRules, extractInPage, markdown, summarise, merge, classify, contrast, parseArgs };

if (require.main === module) {
  (async () => {
    const opts = parseArgs(process.argv);
    const report = await runLint(opts);
    fs.mkdirSync(path.dirname(opts.out), { recursive: true });
    fs.writeFileSync(opts.out, JSON.stringify(report, null, 2) + '\n');
    fs.writeFileSync(opts.md, markdown(report) + '\n');
    const s = report.summary;
    console.log(`ui_lint: ${report.files.length} files, ${report.runs.length} runs, ${s.total} findings (error ${s.bySeverity.error}, warn ${s.bySeverity.warn}); ${report.errors.length} run errors`);
    console.log(`report: ${opts.out}\nsummary: ${opts.md}`);
    process.exit(s.bySeverity.error > 0 || report.errors.length > 0 ? 1 : 0);
  })().catch((e) => { console.error(e); process.exit(2); });
}
