# Placeholders

Human guide to the double-brace placeholders in `templates/`. The machine-readable list is
`placeholders.json` (every placeholder, its group, a description and an example). A
placeholder that is not in that file is an error. Fill by plain text substitution; see
`templates/README.md` for the rules and a minimal filler.

## `{{prefix}}` in the Frappe stylesheets

`{{prefix}}` is the short CSS and JS prefix of the app you redesign: lower case letters and
digits, for example `acme`. It is set once in `fbux.yaml` and appears in `fbux.resolved.json`.
The starter stylesheets use it as the class prefix:

| Template | Classes it defines (after filling `acme`) |
|---|---|
| `frappe/controls.css` | `acme-btn`, `acme-btn--primary` ..., `acme-actions`, `acme-fit`, `acme-count`, `acme-status`, `acme-progress`, `acme-list`, `acme-lrow`, `acme-banner`, `acme-stepper`, `acme-kvt`, `acme-seg`, `acme-link` |
| `frappe/components.css`, `frappe/ux_tokens.css` | the token aliases and components of the foundation document |

Rules:

- Fill the file once, keep one copy in the app (`<app>/public/css/`), and load it by path.
- Pass the same prefix to the lint: `node scripts/ui_lint.js --mocks <dir> --prefix acme`.
  The lint replaces `{prefix}` (single braces) in its selector lists with it.
- A prefix must not clash with a Frappe class (`btn`, `badge`, `frappe`). A short app name is
  enough.

## Other groups

| Group | Meaning | Examples |
|---|---|---|
| `config` | comes from `fbux.resolved.json` | `app`, `prefix` |
| `run` | belongs to one unit or lane | `category`, `category_label` |
| `script` | produced by a script | `bench_table` |
| `doc` | written by the author or an agent | `adr_title` |
| `frappe` | per module values for the starter files | `module`, `doctype`, `report`, `dock_icon` |
