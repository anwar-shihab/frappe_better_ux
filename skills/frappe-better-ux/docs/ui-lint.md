# UI lint

`scripts/ui_lint.js` checks HTML mock-ups (and live URLs) for the control, badge, row,
contrast and RTL defects that the controls system forbids. It opens every page in a real
browser, in light and dark and in LTR and RTL at 1440 x 900, measures computed styles and
geometry, and applies rules from `scripts/ui_lint_rules.json`. It takes no screenshots and
does not guess from class names, except through the selector lists in the rules file.

The gate: run it on every mock before review and fix until there are zero errors (phase 5).

## Run

```bash
node scripts/ui_lint.js --mocks <root>/mocks --prefix acme --out <root>/reports/ui_lint.json
node scripts/ui_lint.js --mocks <root>/mocks/home.html --set R1.heights=[28,32]
node scripts/ui_lint.js --help
```

Needs Node 18 or newer and Playwright with a Chromium build, found through `NODE_PATH`.
Exit codes: 0 no error-level finding, 1 at least one error-level finding or a run error, 2 usage
error or crash. The JSON report and the Markdown summary next to it have no timestamps and are
sorted, so two runs on unchanged input are byte-identical.

Options: `--mocks`, `--prefix`, `--rules`, `--set`, `--spec`, `--filter`, `--urls`, `--root`,
`--out`, `--md`, `--themes`, `--dirs`, `--concurrency`, `--quiet`. `--help` lists them.

## Rules

Every severity and threshold is data in the rules file. Variants are derived from computed
style, never from a class name: a visible fill with at least 4.5:1 against its surroundings is
primary, a red fill is destructive, a lower-contrast fill is secondary, a border only is outline,
coloured text only is a link, plain text is ghost.

| Id | Checks | Default |
|---|---|---|
| R1 | Button height is in the allowed set (28 or 32) | error |
| R2 | A label does not wrap and fits its button | error |
| R3 | At most one primary per region, one per page | error, page warn |
| R4 | Adjacent sibling buttons share height, font, radius, padding, weight | error |
| R5 | Variant is allowed and its fill, text and border are design tokens | error |
| R6 | Icons are 16px; icon-only buttons have `aria-label`; no mixing of icon and no-icon | error, mixed warn |
| R7 | Badges use an allowed tone, pill shape, height and font | error |
| R8 | Rows of one list share a height, an action lane and a leading-icon size | error, icon warn |
| R9 | Contrast of effective colours: 4.5 text, 3.0 large text, 3.0 outline borders | error |
| R10 | Hit area 32 x 32 (warn), under 24 (error); bare text links used as actions | warn |
| R11 | Font size at least 12px, 11px for badges and captions | error |
| R12 | Horizontal page overflow, clipped text, content outside the viewport | error, clip warn |
| R13 | RTL: every control mirrors its LTR position | warn |
| R14 | Focus-visible changes outline, shadow, border or fill (the element is really focused) | error |
| R15 | A disabled control differs from its enabled twin | error |
| R16 | A row or banner action is a bare link instead of a button | warn |
| R17 | Rows or text dimmed below opacity 0.7 | warn |
| R18 | Progress fills use semantic token colours, at most 2 colours per page | warn |
| R19 | Buttons in a banner, dialog footer or callout all share one style | warn |
| R20 | Left and right padding of a button differ by more than 1px | error |
| R21 | Corner radius is in the allowed set (8) | error |

## Tuning it for your design system

Three ways, lowest to highest precedence:

1. `--rules my_rules.json`: a full copy of `scripts/ui_lint_rules.json` with your values.
2. `--spec <file>`: any Markdown file with a fenced block tagged `json ui-lint`; the block is
   deep-merged over the rules (see `references/controls-spec.md`, section 12).
3. `--set PATH=JSON`, repeatable, for example `--set R21.radius=[6]`.

Selector lists (`selectors.control`, `region`, `badge`, `row`, ...) and the token lists
(`R5.variants`, `R7.styles`) are the other things to adapt. The token `{prefix}` in a string is
replaced by `--prefix`. `pageVariants` maps a file to URL query strings that reach other states
of one page, for example `["", "?step=3"]`.

An element opts out with `data-lint-ignore` or `data-lint="skip"`. Use it for mock toolbars (a
theme switch, a direction switch), not to hide a real defect.

## Known limits

- Fonts that fail to load from a bench fall back to a system font; widths can differ by a few
  pixels from the real desk, so R2 is a lower bound.
- Gradient and image backgrounds are not contrast-checked. Hover and pressed states are not
  checked.
- Colour meaning is only checked as tokens and colour count (R18), not as semantics.

## Tests

`tests/js/ui_lint.test.js` runs the lint on fixtures in `tests/fixtures/ui_lint/`: a clean page,
a tiny page with a wrapping button, two primaries and low-contrast text, and a page that trips
every rule. The browser tests skip themselves when Playwright or Chromium is missing.
