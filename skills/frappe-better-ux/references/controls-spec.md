# Controls spec

The rules for buttons, pills, rows, banners, steppers and key-value tables in the mock-ups
and in the build. One vocabulary for every screen. Apply it before the first mock, check it
with `scripts/ui_lint.js` (phase gate: zero errors), and tune the numbers in the rules file,
not in the mocks. Numbers are OPINION from one case study (a Frappe v16 compliance app);
they are config defaults. If your design system differs, change the spec, the stylesheet and
the lint rules together.

Starter stylesheet: `templates/frappe/controls.css` (placeholder `{{prefix}}`, see
`templates/placeholders.md`). Lint: `scripts/ui_lint.js`, docs in `docs/ui-lint.md`.
Class names below are shown as `{{prefix}}-btn`; after filling the template they read
`acme-btn`.

## 0. How to adopt it

1. Fill `controls.css` once and keep exactly one copy. Mocks and the app load it by path.
2. Put the `{{prefix}}-btn {{prefix}}-btn--<variant>` markup in the one shared button helper.
   No page writes its own button CSS and nothing outputs Frappe `btn-default`.
3. Set the muted text token to `--ink-gray-6`. Never use `--ink-gray-5` for text.
4. Run `node scripts/ui_lint.js --mocks <dir> --prefix <prefix>` on every mock.

## 1. Tokens

| Token | Value | Why |
|---|---|---|
| `--uc-h` / `--uc-h-sm` | 32px / 28px | md is the default. sm only in compact tables and the sidebar |
| `--uc-px` / `--uc-px-sm` | 12px / 10px | horizontal padding |
| `--uc-fs` / `--uc-fs-sm`, line height | 14px / 13px, 20px | weight 500 |
| `--uc-r` | `var(--radius, 8px)` | not `--radius-md`: that is 10px in v16 |
| `--uc-ico`, `--uc-ico-gap` | 16px, 6px | fixed icon slot |
| `--uc-gap` | 8px | between controls in a group |
| `--uc-min-w` | 64px | text buttons |
| `--uc-primary-bg/fg` | `--btn-primary` / `--surface-base` | neutral ink, flips in dark mode |
| `--uc-secondary-line` | `--outline-gray-3` | outline only |
| `--uc-link` | `--ink-blue-link` | the one accent colour |
| `--uc-muted` | `--ink-gray-6` | about 7.8:1 light and 6.3:1 dark on the v16 surfaces; verify on your bench |
| `--uc-focus` | `2px solid var(--ink-blue-link)`, offset 2px | Frappe's default ring is about 1.6:1 |
| Tones | ok, warn, bad, info, neutral = `--ink-*-8/9` on `--surface-*-2` | status only |

Every `var()` has a literal fallback so the file also works on v15. `color-mix()` is used
only for hover.

## 2. Buttons: five variants, one box model

All variants share height, padding, radius, font, gap and `white-space: nowrap`. Only fill,
border and colour change.

| Variant | Class | Look | Use | Max |
|---|---|---|---|---|
| Primary | `--primary` | filled neutral ink | the next step of the view | 1 enabled per view |
| Secondary | `--secondary` | 1px outline, surface fill, never a grey fill | alternatives, downloads | 2 per view |
| Tertiary | `--tertiary` | accent text, no border, hover tint, same box as the others | row actions, "See all", banner alternative, header Refresh | 1 per row |
| Destructive | `--danger` (filled red), `--danger-tertiary` | red | filled only inside a confirm dialog; tertiary only in menus | 0 on the page surface |
| Icon only | `--icon` | 32 x 32, 16px glyph | kebab, refresh in tight places | needs `aria-label` and `title` with the same text |

States, all variants:

- Hover: primary mixes 14% toward the foreground colour; the others get `--surface-gray-2`.
- Focus-visible: the `--uc-focus` ring, offset 2px. Never remove it.
- Disabled: `aria-disabled="true"` (not `disabled`) so the tooltip still works. Grey fill
  `--surface-gray-2` with `--ink-gray-5` text. A grey fill means disabled and nothing else.
  The reason goes in `title` and in a 13px caption when there is room.
- Loading: `aria-busy="true"`. The label goes transparent so the width does not change; a
  14px spinner sits in the centre; the button ignores clicks.
- Pressed: `--surface-gray-3` on secondary, tertiary and icon.

Labels: verb first, sentence case, at most 3 words in banners and rows, 4 in headers. An icon
only when it adds meaning (refresh, download). In one group all text buttons have an icon
or none do. Never a text "More" with a `...` glyph.

### No-wrap rules

- A control label never wraps and never uses `text-overflow`.
- Tight space, in this order: (a) shorten the label; (b) move secondaries into the kebab;
  (c) in a `{{prefix}}-fit` container narrower than 340px, stack the buttons at full width with
  the strong action first.
- Numbers and short labels (amounts, dates, quarter names) carry `white-space: nowrap`.

## 3. Header actions: order and RTL

Use `{{prefix}}-actions`: a flex row, `gap: 8px`, `flex-wrap: nowrap`.

From the start edge to the end edge: `[tertiary ...] [secondary] [kebab] [primary]`. The
primary sits at the inline end: rightmost in LTR, leftmost in RTL. Because the order is
logical (flex plus logical properties), RTL mirrors with no extra CSS. Directional icons
(back arrow, chevrons) get `{{prefix}}-ico--dir` and flip; checks, crosses and kebabs do not.

- The overflow is an icon-only kebab, 32px like its neighbours, directly before the primary,
  `aria-label="More actions"`. The menu holds rare actions and destructive actions (red text).
- Header and body share one container width. The width must not change between steps or
  states, or the header actions move (defect L1).
- A page has exactly one enabled primary. A blocking banner may take the primary; the header
  primary is then `aria-disabled` with the reason.

## 4. Banners and callouts

- `{{prefix}}-banner[data-tone]`: one 16px icon, a 14/20 semibold title, 14/20 text, and an
  actions row under the text.
- At most 2 actions: one strong, one tertiary. The strong action is secondary by default. It
  becomes primary only when the banner blocks the next step of the view.
- Put the two side by side only if both fit on one line; otherwise stack them (rule 2c).
  Never two buttons of the same style: that is "no hierarchy" (lint rule R19).
- The tertiary inside a banner takes the banner's tone ink and is underlined. Blue on a dark
  blue or dark red tint fails contrast.
- `role="alert"` for warn and bad, `role="status"` otherwise. Only info and ok can be closed.
- Banners are for blockers. Never use a modal for a nag.

## 5. List rows and the row action lane

- `{{prefix}}-lrow` is a CSS grid with fixed lanes: icon 20px, text `1fr`, optional meta
  112px (numbers, end-aligned, tabular), action 144px (end-aligned), menu 32px. Reserve every
  lane on every row, even when empty.
- Fixed row heights: md 56px (title 14/20 plus detail 13/18, one line each with an ellipsis,
  full text in `title`); sm 40px (title only). All rows in a list have the same height,
  with or without an action.
- The row action is a tertiary button in the action lane: the same box as other buttons, so
  it lines up with any button in the header or section above. One action per row. A row
  without an action leaves the lane empty.
- The kebab menu (snooze, dismiss, why) is in the menu lane, hidden until hover,
  `:focus-within` or `aria-expanded`, and always visible on touch (`hover: none`).
- State icons: one family, all 16px, in the 20px lane. done = check-circle (green), todo =
  empty circle (`--ink-gray-5`, passes 3:1 as a graphic), blocked = x-circle (red), warn =
  triangle (amber), info = i-circle (blue). No "!" discs, no dots.
- Done rows keep normal contrast: title `--ink-gray-9`, detail `--uc-muted`, a green check.
  No strike-through and no grey-out.
- Tables: the action column is 144px, end-aligned, with a visually hidden header. Numeric
  cells are `text-align: end`, tabular, `nowrap`, `unicode-bidi: isolate`. The currency or unit goes in
  the column header, not in each cell.

## 6. Badges, pills and counts

| Element | Class | Rule |
|---|---|---|
| Count pill | `{{prefix}}-count` | neutral only, 18px high, 12/16, tabular. For actionable counts in the sidebar and in section titles. One exception: an alert (red) count for blockers, max 1 visible. No amber or blue counts |
| Status pill | `{{prefix}}-status[data-tone]` | 20px high, a 6px dot plus a word, sentence case ("Health run", not "Health Run"), never clickable. Tones: ok, warn, bad, info, neutral. Colour is never the only signal |
| Progress | `{{prefix}}-progress` | 4px track, ink fill. Always neutral. Urgency goes in a status pill next to it, never in the bar or the number |
| Days and units | text | format with `Intl.NumberFormat(locale, {style: 'unit', unit: 'day', unitDisplay: 'long'})` on pages and `narrow` in the sidebar; wrap in `<bdi>`; never a hard-coded "13 d" |

Colour carries one meaning per screen set. If amber means "due soon" on one page it never
means "optional" on another.

## 7. Stepper and key-value tables

Stepper (`{{prefix}}-stepper`, an `ol` with `aria-current="step"`): equal segments, each with a
2px top bar, a 20px mark and a 14px label.

- done: green bar, check mark on `--surface-green-2`.
- current: ink bar; the mark uses `--ink-gray-9` with `--surface-base` text. Both flip
  together, so the mark stays visible in dark mode.
- upcoming: `--surface-gray-3` bar, outlined number.
- Step labels are fixed words, used in every mock and string. Below 560px only the current
  label shows.

Key-value table (`{{prefix}}-kvt`, a `dl`):

- `dt` is regular 14px `--uc-muted`; `dd` is 14px ink, end-aligned, tabular, `nowrap`,
  bidi-isolated.
- The total row is semibold with a stronger top border.
- The unit appears once, as a caption above the table.
- Row height 40px (sm 32px). Labels may wrap to 2 lines; values never wrap.

## 8. Contrast, hit area, size, focus

- Text at least 4.5:1; large text and graphics at least 3:1. `--ink-gray-5` is about 4.2:1 in
  both themes, so it is not allowed for text.
- Minimum text size 13px for helper text, captions and footnotes. 12px only for count pills,
  status pills and short uppercase stat labels. Never 11px for content.
- Minimum hit area 32 x 32. sm controls get the extra space from `::before { inset: -2px }`.
  A text link inside a sentence is fine; a bare link standing alone as an action is not.
- One link style: `--ink-blue-link`, weight 500, underline on hover and focus. The only
  arrows are a leading "Back" (it flips in RTL) and a trailing arrow for external links.
- The focus ring is visible on every interactive element, in light and dark.

## 9. Dark mode and RTL

- Every colour is a Frappe variable that flips under `[data-theme=dark]`. Do not hard-code
  `#000`, `#111` or `#fff` (except the text on a filled danger button).
- Logical properties only. Numbers and unit words are isolated with `<bdi>` or
  `unicode-bidi: isolate`.
- Inside a Custom HTML Block (a shadow root) selectors such as `[data-theme=dark] .x` and
  `[dir=rtl] .x` never match. Put tokens on `:host`/document level and use `:dir(rtl)`
  inside the block. See `pitfalls.md`.

## 10. Root causes we hit

Fix these and most defect classes disappear. Each is a check you can run on your own mocks.

| # | Root cause | Fix |
|---|---|---|
| RC1 | The shared button helper output Frappe `btn btn-sm btn-default`. `btn-default` is `--btn-default-bg: var(--surface-gray-2)`, so every secondary was a grey fill and looked disabled | The helper outputs `{{prefix}}-btn {{prefix}}-btn--<variant>` and never `btn-default`. Secondary is outline |
| RC2 | Four different button definitions (28px, about 38px, about 40px, 36/40px; radius 6, 8, 10), one per swarm | One stylesheet, one box model. Delete every other `-btn` rule |
| RC3 | Seven copies of one stylesheet plus two forks. A fix in one copy never reached the others | Keep one file; mocks load it by path. A test compares checksums if a copy must exist |
| RC4 | The muted token pointed at `--ink-gray-5`, about 4.17:1 on white and on the dark surface. Every caption, crumb, row detail and footnote failed 4.5:1 | Muted is `--ink-gray-6`. Lint rule R9 checks every text node |
| RC5 | Radius token mix-up: in v16 `--radius-md` is 10px and `--radius-lg` 12px, but mocks expected 6px, so buttons came out 6, 8 or 10px | Use `var(--radius, 8px)` or a fixed value; lint rule R21 allows one radius |
| RC6 | Done rows were set to the muted colour, so completed work looked disabled | Done rows keep normal contrast; only the icon changes |
| RC7 | No fixed row height and no action lane: a row with a detail line was taller, and the action floated with its label width | Fixed heights and a grid with reserved lanes (section 5) |
| RC8 | The focus ring was Frappe's default (about 1.6:1) and no mock showed a focus state | `--uc-focus` ring, checked by really focusing each control (rule R14) |

## 11. Defect-class checklist

Run it on every mock before its screenshot. The lint checks the measurable ones (rule ids in
brackets); the rest are a squint test.

| ID | Defect class | Lint |
|---|---|---|
| B1 | A secondary button is grey-filled (looks like disabled) | R5 |
| B2 | Header actions differ in height, radius, fill or icon; "More" is a text button | R1, R4, R20, R21 |
| B3 | Not exactly one primary per view | R3 |
| B4 | Banner buttons have no hierarchy, or wrap onto two lines | R2, R19 |
| B5 | A disabled primary still looks enabled | R15 |
| B6 | Links in more than one visual language | R16 |
| B7 | Row actions are bare text links with a hit area under 32px | R10, R16 |
| B8 | Row actions are not in one end-aligned lane | R8 |
| B9 | Rows of one list use different action styles | R8, R4 |
| R1 | Row heights differ inside one list | R8 |
| R2 | Done rows greyed out until they look disabled | R17 |
| R3 | Status icons from different families or sizes | R6, R8 |
| P1 | Sidebar badges mix tone and meaning | R7 |
| P2 | Day units inconsistent; bidi breaks "12 d" | squint test in RTL |
| P3 | Status pills inconsistent (Title Case, no dot, look clickable) | R7 |
| C1 | Colour with no meaning (amber number with a black bar) | R18 |
| T1 | Helper text under 4.5:1 | R9 |
| T2 | Text under 13px for content | R11 |
| K1 | Key-value hierarchy inverted; unit repeated or missing | squint test |
| N1 | Numbers and short labels wrap | R2, R12 |
| S1 | Stepper: current mark invisible in dark mode; different labels per screen | R9 |
| L1 | The layout lane moves between steps | R12, squint test |
| L2 | Overlays collide (tweak panel over content, popover cut off) | R12 |
| D1 | Dark mode: mixed white and grey fills on a tinted surface | R5, R9 |
| F1 | Focus ring missing or faint | R14 |
| H1 | Hit area under 32px | R10 |

Squint checklist (same order as the table of the lint, 1 minute per mock):

1. Exactly one filled dark button in view.
2. No grey-filled button unless it is disabled.
3. Trace vertical lines through 3 rows: icon, text and action lanes line up with the section header.
4. No label wraps (check at 340px).
5. All rows in a list have one height.
6. Sidebar: neutral counts only, plus at most one red count.
7. No content text under 13px except pills; no `--ink-gray-5` text.
8. Repeat 1 to 7 in dark mode and in RTL.

## 12. Tuning the lint

The allowed sets live in `scripts/ui_lint_rules.json` (heights 28/32, radius 8, icon 16px,
text contrast 4.5, UI border 3.0, hit area 32, font minimum 12 and 11 for captions). Change
them for your design system in one of three ways, lowest to highest precedence:

```bash
node scripts/ui_lint.js --mocks mocks --prefix acme --rules my_rules.json
node scripts/ui_lint.js --mocks mocks --prefix acme --spec references/controls-spec.md
node scripts/ui_lint.js --mocks mocks --prefix acme --set R1.heights=[28,32] --set R21.radius=[6]
```

A fenced block tagged `json ui-lint` in the file passed with `--spec` is deep-merged over the
rules. Example (not active unless you pass this file with `--spec`):

```json ui-lint
{ "R1": { "heights": [28, 32] }, "R6": { "iconSizes": [16] }, "R21": { "radius": [8] } }
```

Mark an element that must stay as it is (a mock toolbar, a theme switch) with
`data-lint-ignore`.
