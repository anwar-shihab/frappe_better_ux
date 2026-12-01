Unit: {{id}}. Product: {{product}} (Frappe app {{app}}, prefix {{prefix}}). Target Frappe v{{target}}, fallback {{fallback}}.

FIRST read {{root}}/CONTEXT.md (the shared index; a NOTICE block at its top overrides older instructions) and the project rules: {{project_rules}}. Project rules win over this brief.

Personas: {{personas}}. Reference app for benchmarking: {{reference_app}}.

Rules for every unit:

- Write only your own outputs: {{outputs}}. Never edit another unit's files, the app source or a bench, and never run git commit, git push or open a pull request. The orchestrator commits once per finished wave.
- Be idempotent: if an output already exists, reuse it and redo only the gaps. Write the marker file last.
- Use fictional data only (domain example.com, invented names). Never put real customer, tax or personal data in a note, mock-up, screenshot or log.
- Claims about Frappe behaviour need a file:line in the bench source, or the letter H for a hypothesis. Never invent a feature.
- Register every screenshot or mock-up as one JSON line appended to {{root}}/status/screenshots.jsonl: {"ts":"<ISO time>","swarm":"<swarm>","path":"<absolute path>","title":"<short title>","state":"real|proposed","version":"v16|v15"}. Proposed designs are labelled "Proposed design, not built".
- Be concrete: name every block, card, chart, icon, label and empty-state text. Keep the note within its word cap.
