// run_units.js - workflow script: run spec-file driven agent units in parallel.
//
// Each unit has a spec file <root>/specs/<id>.md (written by `swarmkit.py gen`). The spec starts
// with STEP 0 (wait for dependency marker files) and ends with FINISH (write its own marker), so
// this script needs no phases and no dependency logic. Start many small workflows of at most
// `per_workflow` units each: width = workflows x per-workflow limit (min(16, CPUs-2)).
//
// Args (JSON):
//   name          workflow name for the report (swarmkit.py launch fills it)
//   units         array of unit ids, each with a spec file          (required)
//   root          run workspace folder, specs are <root>/specs/<id>.md   (required; or specs_dir)
//   specs_dir     alternative to root: the folder that holds the spec files
//   opus          unit ids that run on the stronger model (judgement units: synthesis, lead, review, replan)
//   effort        effort for the stronger model: low | medium | high (default medium)
//   per_workflow  optional; when set and exceeded a warning is returned, nothing is dropped
//
// Engine contract: this file is the BODY of an async workflow function (top-level await and
// return, globals args, phase, parallel, agent). It is not a plain Node module: tests/js/run_units.test.js
// runs it through an AsyncFunction wrapper with fake globals.
export const meta = {
  name: 'fbux-units',
  description: 'Run spec-file driven agent units in parallel (each spec waits for its own dependency marker files)',
  phases: [{ title: 'Units' }],
}
const ID_RE = /^[a-z0-9][a-z0-9_-]{0,63}$/
const units = Array.isArray(args.units) ? args.units : []
const specsDir = String(args.specs_dir || (args.root ? String(args.root).replace(/\/+$/, '') + '/specs' : '')).replace(/\/+$/, '')
if (!specsDir) throw new Error('run_units.js: args.root (or args.specs_dir) is required')
if (!units.length) throw new Error('run_units.js: args.units must be a non-empty array of unit ids')
const bad = units.filter(id => typeof id !== 'string' || !ID_RE.test(id))
if (bad.length) throw new Error('run_units.js: invalid unit id(s): ' + bad.map(String).join(', '))
if (new Set(units).size !== units.length) throw new Error('run_units.js: duplicate unit ids in args.units')
const warnings = []
if (args.per_workflow && units.length > args.per_workflow) {
  warnings.push(units.length + ' units exceed per_workflow ' + args.per_workflow + ': the extra units will queue')
}
const OPUS = new Set(args.opus || [])
for (const id of OPUS) if (!units.includes(id)) warnings.push('opus lists ' + id + ' which is not in units')
const effort = args.effort || 'medium'
phase('Units')
const results = await parallel(units.map(id => () => agent(
  `Read ${specsDir}/${id}.md with the Read tool and execute it exactly as written, starting with its STEP 0 (waiting for dependency files) if it has one. The spec contains the full context and the definition of done, including the marker file you must create at the end.`,
  OPUS.has(id) ? {label: id, phase: 'Units', model: 'opus', effort} : {label: id, phase: 'Units'}
)))
return {group: args.name || 'fbux-units', units, done: results.map(r => (r ? String(r).slice(0, 300) : null)), warnings}
