# Design tokens, components, theming, RTL and icons

Rules for building UI that matches the Frappe desk and survives dark mode, right-to-left
languages and a v15 fallback. Facts are V (verified in the compiled v16 desk bundle,
16.61.0) unless marked H.

## 1. Rule zero: use the framework's tokens, alias them once

Build only on CSS variables that exist in the compiled bundle of the **target** version.
Alias them once on a root class, so one edit re-themes every component.

```css
.{{prefix}}-root {
  --u-text:      var(--ink-gray-9, var(--text-color));
  --u-text-2:    var(--ink-gray-7, var(--text-muted));
  --u-muted:     var(--ink-gray-5, var(--text-muted));
  --u-surface:   var(--surface-base, var(--card-bg));
  --u-surface-2: var(--surface-gray-1, var(--subtle-fg));
  --u-surface-3: var(--surface-gray-2, var(--bg-light-gray));
  --u-line:      var(--outline-gray-1, var(--border-color));
  --u-ok-bg:   var(--surface-green-2, var(--bg-green));   --u-ok:   var(--ink-green-8, var(--text-on-green));
  --u-warn-bg: var(--surface-amber-2, var(--bg-orange));  --u-warn: var(--ink-amber-9, #7a4b00);
  --u-bad-bg:  var(--surface-red-2, var(--bg-red));       --u-bad:  var(--ink-red-8, #b42318);
  --u-info-bg: var(--surface-blue-2, var(--bg-blue));     --u-info: var(--ink-blue-8, #175cd3);
  --u-radius: var(--radius-lg, 8px);
  --u-shadow: var(--shadow-xs, none);
  --u-focus:  var(--focus-outline-default, 2px solid currentColor);
}
```

The template `templates/frappe/ux_tokens.css` ships this with a `--{{prefix}}-*` namespace.

## 2. Token table (verify on your bench)

| Role | v16 variable | v15 fallback |
|---|---|---|
| Text strong / mid / muted | `--ink-gray-9`, `--ink-gray-7`, `--ink-gray-5` | `--text-color`, `--text-muted` |
| Surfaces | `--surface-base`, `--surface-gray-1`, `--surface-gray-2` | `--card-bg`, `--subtle-fg`, `--bg-light-gray` |
| Lines | `--outline-gray-1`, `--outline-gray-2` | `--border-color` |
| Tone fills | `--surface-green-2`, `--surface-amber-2`, `--surface-red-2`, `--surface-blue-2` | `--bg-green`, `--bg-orange`, `--bg-red`, `--bg-blue` |
| Tone text | `--ink-green-8`, `--ink-amber-9`, `--ink-red-8`, `--ink-blue-8` | `--text-on-green` etc. |
| Link, accent | `--ink-blue-link`, `--ink-blue-6`, `--primary` | `--primary` |
| Shape | `--radius-lg`, `--radius-md`, `--spacing`, `--shadow-xs` | fixed px |
| Type | `--text-xs`, `--text-sm`, `--text-base`, `--text-2xl`, `--font-weight-medium`, `--font-weight-semibold`, `--font-stack` | inherit |
| Focus | `--focus-outline-default` | outline: 2px solid |

Check on your bench (the bundle file name has a hash):

```bash
CSS=$(ls <bench>/sites/assets/frappe/dist/css/desk.bundle.*.css | head -1)
for t in ink-gray-9 surface-base outline-gray-1 surface-amber-2 radius-lg; do
  printf '%s %s\n' "$t" "$(grep -c -- "--$t:" "$CSS")"; done
```

A count of 0 means the token is missing: pick another or add a fallback.

## 3. Dark mode

- The desk sets `data-theme` on `<html>` (from `data-theme-mode`;
  `public/js/frappe/ui/theme_switcher.js:176-182`). Values: `light`, `dark`, `automatic`
  resolves to one of the two.
- The bundle redefines the tokens under `[data-theme=dark]`. The ink scale **inverts**:
  `--ink-gray-8` is dark in light mode and pale in dark mode. Never hard-code a hex colour
  for text or surface.
- Do not use a light step (`--ink-*-4`) for text. It is pale in light mode.
- A Custom HTML Block inherits the tokens because `desk.bundle.css` is linked in its shadow
  root, and `data-theme` lives on `<html>` outside the root. The `:host` selector works
  for block-level variables (H on every version; test both themes).
- Test: set the theme on a throwaway user, then screenshot (see `capture-states.md`).
  Colour must never be the only signal: add a word or an icon.

## 4. RTL

- Frappe compiles a separate RTL CSS bundle. RTL activates when the **user's language** is
  an RTL language (for example Arabic). Test with a throwaway user whose language is `ar`.
- Write **logical** CSS only: `margin-inline-start`, `padding-inline-end`,
  `inset-inline-start`, `text-align: start`, `border-inline-start`. No `left` or `right`.
- Use `unicode-bidi: isolate` on numbers. Wrap embedded Latin tokens (ids, units, codes)
  in `<bdi>`. A pill "12 d" flips to "d 12" in RTL unless you wrap it.
- Do not use icons whose meaning is direction (arrow-left-to-line). Mirror chevrons with
  `transform: scaleX(-1)` under `[dir=rtl]`, or use a neutral icon.
- Time axes stay left-to-right in a mirrored page. That is acceptable for numeric axes.
- Short labels survive Arabic text length better. Test with a 30 percent longer string.
- Arabic strings you write are drafts. Mark them "for review" until a native speaker signs
  off.

## 5. Components

v16 ships a component library at `public/js/frappe/ui/components/`:
alert, avatar, badge, bottom_sheet, breadcrumbs, button, combobox, context_menu, divider,
dropdown, empty_state, hover_card, menu, panel_header, popover, progress,
segmented_button, skeleton, stat_card, stepper, tab_buttons, tabs, toast, tooltip.

| Fact | Evidence | Consequence |
|---|---|---|
| `frappe.ui.alert({title, description, theme, icon, primary_action, dismissible})` | `alert.js:9-15` | Good for banners on v16. Theme `amber` maps to `yellow`. |
| `frappe.ui.stat_card({label, value, delta, caption, dot, ...})` | `stat_card.js:14-18` | `value: null` shows an em dash and "No data". `0` is a reading. |
| `es-stat-card` CSS lives in its own file (`public/css/espresso/components/stat_card.css`), not in the main desk bundle (H: check the bundle that loads it) | `stat_card.js:49` | Verify the card is styled on a workspace. If not, ship your own tile. |
| `es-empty*` classes have no CSS in `desk.bundle` (H) | grep | Build your own empty state. |
| `segmented_button` is a **split button** (main button plus a menu), not a toggle group | `segmented_button.js:5-7` | For a 7 / 10 / 30 day switch build a radiogroup yourself. |
| The library does not exist on v15 | `ls public/js/frappe/ui/components` fails on 15.107 | Build an own `.{{prefix}}-*` layer that works on both. |

### The own layer (13 components that worked)

Hero, stat tile, deadline card, status pill, check row, step tracker, callout, empty state,
key-value list, mini chart, timeline, segmented radiogroup, skeleton. Common rules:

- Root class `.{{prefix}}-root`. Text is set with `textContent`, never `innerHTML`.
- Tones: `ok`, `warn`, `bad`, `info`. A tone always comes with a word or icon.
- Logical properties only. Focus ring from `--focus-outline-default`.
- Buttons reuse Frappe `btn btn-sm btn-primary` and `btn-default`.
- Zero shows "All clear". Null shows an em dash and "No data yet".
- Respect `prefers-reduced-motion`. Shimmer reverses in RTL.
- `aria-busy` on a loading container, `role=img` plus `aria-label` on an SVG chart, a real
  `<ol>` with `aria-current="step"` for steps, real links for fixes.
- Deadline colour by days left: more than 14 is ok, 7 to 14 is warn, under 7 is bad, filed is
  grey. All numbers are OPINION. Make them configurable.

Delivery: workspace uses a Custom HTML Block (CSS pasted in the `style` field; see
`workspaces-and-blocks.md`). Forms use an `app_include_css` bundle plus a mount into an HTML
field or `frm.dashboard`. Keep one source, build the copies, test equality.

## 6. Icons

| Item | Fact |
|---|---|
| Render | `frappe.utils.icon(name, size)` writes `<use href="#icon-NAME">` (`public/js/frappe/utils/utils.js`) |
| Lucide | about 1860 symbols in `public/icons/lucide/icons.svg`, id `icon-<name>`, stroke, `currentColor` |
| Espresso | `es-` prefix, about 275 symbols in `public/icons/espresso/icons.svg` |
| Own sprite | `app_include_icons = ["/assets/<app>/icons/<app>.svg"]` (`hooks.py:56` shows the key); `<symbol id="icon-<name>">` |
| v15 | no Lucide. `timeless` and `espresso` sprites only. Use names present in both, or ship your own. |
| Emoji | Do not use. SVG only. |

Generator rule: the script that writes a Sidebar, Dock or workspace icon **fails** when the
name is not in the sprite. Names useful across many business apps (all verified as Lucide
names on 16.61): `house`, `receipt`, `file-text`, `file-check`, `calculator`, `percent`,
`scale`, `banknote`, `badge-check`, `shield-check`, `circle-check`, `triangle-alert`,
`clock`, `history`, `list-checks`, `settings`, `key-round`, `plug`, `globe`, `send`,
`upload`, `download`, `flask-conical`, `bell`, `chart-column`, `chart-line`, `chart-pie`,
`layout-dashboard`, `wand-sparkles`, `rocket`, `book-open-check`, `folder-check`, `lock`,
`eye`, `building-2`, `users`.

## 7. Typography, spacing, shape

- One accent per card. Muted captions. Surfaces over boxes: do not put a border around
  everything (Frappe `ui-design` skill).
- One primary (solid) button per page. All others are outline or ghost.
- Fixed lanes: a 20 px icon lane and a trailing action lane keep rows aligned.
- Formats are fixed up front: money, dates, periods, durations. See `copy-and-voice.md`.

## 8. Mock-up method

To prototype without editing the app:

1. Load the real compiled desk CSS from the running bench (find the hash in `/app` source).
2. Build static HTML with your own components. Support `?theme=dark&dir=rtl`.
3. For a sidebar or workspace, inject the HTML into the live desk page with Playwright
   `page.evaluate`, in a throwaway context.
4. Screenshot 1440 x 900 in light, dark and RTL. Register each as `state: proposed`.

Known mock defects: fonts blocked over `file://` (use the bench font URL or accept a
fallback), RTL pill order, label truncation in RTL.
