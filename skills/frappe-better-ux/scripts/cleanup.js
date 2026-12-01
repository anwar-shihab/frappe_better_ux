#!/usr/bin/env node
'use strict';
/**
 * cleanup.js - delete the throwaway documents a capture run created.
 *
 * Input: created.<lane>.jsonl lines {doctype, name, owner}. A document is deleted
 * only when ALL hold: name or title starts with the throwaway prefix ("ZZ <prefix> Tmp"),
 * owner equals the login user, docstatus is 0 (draft). Order is reversed (children first).
 * Everything else is reported as "kept" with the reason. --dry-run deletes nothing.
 * Exit 0 ok, 1 when a delete failed, 2 usage or config error.
 */
const fs = require('fs');
const lib = require('./pwlib');

const HELP = `usage: node cleanup.js --resolved R.json --version v16 --created FILE [--dry-run] [--prefix PFX]
  --created FILE    created.<lane>.jsonl (one JSON object per line)
  --prefix PFX      throwaway prefix to require (default "ZZ <config prefix> Tmp")
  --base-url, --user, --root   as in capture.js
  --dry-run         report what would be deleted`;

function die(m, c = 2) { process.stderr.write(m + '\n'); process.exit(c); }

/** Pure decision, unit tested. doc = {name,title,owner,docstatus}. */
function decide(doc, { prefix, user }) {
  if (!doc) return { delete: false, reason: 'not found' };
  const p = String(prefix).toUpperCase();
  const named = [doc.name, doc.title].some((v) => v && String(v).toUpperCase().startsWith(p));
  if (!named) return { delete: false, reason: 'name lacks throwaway prefix' };
  if (doc.owner !== user) return { delete: false, reason: `owner is ${doc.owner}` };
  if (Number(doc.docstatus || 0) !== 0) return { delete: false, reason: `docstatus ${doc.docstatus} is not draft` };
  return { delete: true, reason: '' };
}

async function main() {
  const args = lib.parseArgs(process.argv.slice(2), { bool: ['help', 'dry-run'] });
  if (args.help) { console.log(HELP); return 0; }
  if (!args.created) return die('missing --created\n\n' + HELP);
  if (!fs.existsSync(args.created)) { process.stdout.write(lib.stableLine({ deleted: 0, kept: 0, failed: 0, note: 'no created file' }) + '\n'); return 0; }
  const version = args.version || 'v16';
  const resolved = args.resolved ? JSON.parse(fs.readFileSync(args.resolved, 'utf8')) : {};
  const cfg = lib.normalizeConfig(resolved, version, { baseUrl: args['base-url'], root: args.root, user: args.user });
  if (!cfg.base) return die('no base URL: use --resolved or --base-url');
  const prefix = args.prefix || lib.throwawayPrefix(cfg.prefix);
  const rows = fs.readFileSync(args.created, 'utf8').split('\n').filter(Boolean).map((l) => JSON.parse(l)).reverse();
  const out = { deleted: 0, kept: 0, failed: 0, would_delete: 0, items: [] };
  const sess = new lib.Session(cfg);
  try {
    await sess.start();
    for (const r of rows) {
      const url = `/api/resource/${encodeURIComponent(r.doctype)}/${encodeURIComponent(r.name)}`;
      const got = await sess.api('GET', url);
      const doc = got.status === 200 && got.body && got.body.data ? got.body.data : null;
      const d = decide(doc, { prefix, user: cfg.user });
      const item = { doctype: r.doctype, name: r.name };
      if (!d.delete) { out.kept++; item.result = 'kept'; item.reason = d.reason; }
      else if (args['dry-run']) { out.would_delete++; item.result = 'would_delete'; }
      else {
        const del = await sess.api('DELETE', url);
        if (del.status < 300) { out.deleted++; item.result = 'deleted'; } else { out.failed++; item.result = 'failed'; item.reason = `HTTP ${del.status}`; }
      }
      out.items.push(item);
    }
  } finally { await sess.close(); }
  process.stdout.write(lib.stableLine(out) + '\n');
  return out.failed ? 1 : 0;
}

if (require.main === module) {
  main().then((c) => process.exit(c)).catch((e) => {
    if (e && e.code === 'NO_PLAYWRIGHT') die(e.message, 2);
    die('FATAL ' + (e && e.stack ? e.stack : e), 1);
  });
}
module.exports = { decide };
