# Forms and guided flows

What you can change on a form, what you cannot, and how to give users a guided experience
without replacing the form. Facts are V (verified, Frappe 16.61.0) unless marked H. Paths
are relative to `frappe/frappe/`.

## 1. The key finding: there is no wizard display type

A DocType has `quick_entry`, `form_builder`, `default_view`, `hide_toolbar` and `row_format`
(`core/doctype/doctype/doctype.json`). It has no option that turns a form into a wizard. Do
not search for one. Build a guided flow from parts, and never remove the real form.

| Need | Build with | Notes |
|---|---|---|
| Multi-step setup | A desk Page that uses `frappe.ui.Stepper` | The form stays reachable under "Advanced". |
| One short decision | `frappe.ui.Dialog` | Keep to 3 fields. |
| Setup checklist | Module Onboarding block on the workspace | Steps tick themselves from real data. |
| First-time hints | Form Tour | Tours a form, list, page or workspace. |
| Per-document status | Form dashboard or banner | See section 3. |
| Public intake | Web Form | Out of scope for the desk. |
| Single settings record | Single doctype + Tab Breaks + `toggle_display` | Hide advanced tabs by default. |

## 2. The guided-flow pattern (what worked)

1. A **readiness checklist** on Home: Module Onboarding block. Each required step is a real
   check (a record exists, a setting has a value), not a manual tick.
2. One **guided page** with a stepper. Each step edits the same record the form edits. The
   page saves through the normal API, so validators still run.
3. The form keeps an **Advanced** section for everything the guide does not cover.
4. A compact read-only summary on the form: "Registered as ..." with a link back to the guide.
5. Progress is stored on the record (or derived from it), so a user can leave and return.
6. Every step deep-links: `/app/<page-name>?step=2`.

Never: replace the form, hide a field the law or the integration needs, or trap the user in
the guide.

### Stepper API (v16)

`frappe.ui.Stepper` (`public/js/frappe/ui/components/stepper.js:31`):

```javascript
const stepper = new frappe.ui.Stepper({
  steps: [{label: __("Company")}, {label: __("Tax setup")}, {label: __("Review")}],
  current: 0,
  is_locked: (i) => i > highest_done + 1,
  is_completed: (i) => done.has(i),
  on_step_click: (i) => stepper.set_current(i),
});
$(page.body).append(stepper.$el);
```

Methods include `set_current(index)`, next and previous. The factory form
`frappe.ui.stepper(opts)` returns the element (`stepper.js:209`). On v15 the class does not
exist: draw a `<ol>` with your own CSS (see `design-tokens-and-theming.md`) or use plain
tabs.

### Module Onboarding

Doctypes: `Module Onboarding` and `Onboarding Step`. Step actions
(`desk/doctype/onboarding_step/onboarding_step.json:67`):

| Action | Completes by itself? |
|---|---|
| Create Entry | yes: a record exists (submitted, if the doctype is submittable) |
| Update Settings | yes: a Single doctype field equals `value_to_validate` (`%` means any value) |
| Complete Onboarding | yes: when the required steps of the linked onboarding are done |
| Show Form Tour, View Report, Go to Page, View Docs | no: opening it is the step, the user ticks it |

Source: `desk/doctype/onboarding_step/onboarding_step.py:58-95` (`is_work_done`). Creating a
`User` never counts. Prefer Create Entry and Update Settings for required steps, because
they tick from real data.

Ship both under `<module>/module_onboarding/<name>/` and `<module>/onboarding_step/<name>/`.
They sync on migrate. Set `allow_roles`. Connect the onboarding to the workspace with the
`module_onboarding` field and an `onboarding` block. Order the steps by what the user must do
first. A section that finishes at 100% should collapse itself in the Sidebar.

## 3. Banners, intros and form dashboard

| API | Use | Evidence | Trap |
|---|---|---|---|
| `frm.set_intro(text, color)` | One message above the fields | `public/js/frappe/form/form.js:1786` | One slot. Last call wins. |
| `frm.dashboard.add_comment(text, color, permanent)` | Same slot, auto-clears after 10 s unless `permanent` | `form/dashboard.js:675-690` | Set `permanent` for setup warnings. |
| `frm.dashboard.set_headline(html, color, permanent)` | Headline strip | `form/dashboard.js:667` | Clear only a headline your script set. |
| `frappe.ui.alert({...})` | Rich banner: title, description, theme, primary action, dismiss (v16) | `public/js/frappe/ui/components/alert.js:9-15,98` | Actions need the element form, not `.html`. |
| `frm.dashboard.add_section / add_progress / add_indicator` | Status strip, heatmap | `form/dashboard.js:91,104,571` | |
| `frm.add_custom_button(label, fn, group)` | Fix action | core API | Show only for permitted roles; save a dirty form first. |

Rules:

- Show the worst issue plus "and 2 more" on v15, where there is one slot.
- Never call `clear_headline` unconditionally: you will erase another app's message.
- One primary action per banner, with a verb: "Add a category".
- An HTML field is **not** shadowed: Frappe classes work, your app CSS works. A Custom HTML
  Block cannot go in a form.
- Put doctype JS next to the doctype, or load it with `doctype_js` in `hooks.py` for a core
  doctype. Do not do both for the same doctype.

## 4. Form Tour

`Form Tour` records (`desk/doctype/form_tour`) sync on migrate. Fields include
`reference_doctype`, `steps`, `save_on_complete`, `view_name`, `page_route`. The runtime is
driver.js (`public/js/frappe/form/form_tour.js`). Use a tour for a field that users misread
(for example "why is this hidden?"), not as a replacement for good labels. Keep to 5 steps.

## 5. Dialogs and confirmations

- A confirmation names the consequence: "This will update 120 invoices. You can undo it
  from the Activity list."
- Use a progress indicator for work over 2 seconds. Offer Cancel.
- Offer Undo or Snooze for anything a health banner raises.
- Never open a modal on page load for a reminder. Use a banner strip.

## 6. Buttons and permissions

- Add a button only when the user's role may use it and the feature is on.
- If a button depends on saved data, save a dirty form first (`frm.save().then(...)`).
- Hidden is better than disabled with no reason. If you must disable, say why in the tooltip.

## 7. Depends-on expressions

A broken `depends_on` can break the whole form. Use only `eval:` expressions over `doc.*`.
For flags that vary per company, read a value from `frappe.boot` or `onload`, not from a
helper that may not exist. The capture harness greps rendered pages for
`Invalid depends` (see `capture-states.md`). Never hide a field site-wide from a Custom
Field utility when a per-company flag decides visibility (H, reported, not reproduced).

## 8. Custom field hygiene

`create_custom_fields(..., update=True)` merges properties. A key you removed from your spec
(for example an old `depends_on`) stays in the database
(`custom/doctype/custom_field/custom_field.py:325`, H on the exact effect). When you change a
field, ship a patch that resets it, and a test that compares the live properties with the
spec.

## 9. Generic or app-specific

Generic: all of the above. App-specific: the fields, steps and role names. The guided page
is built per app, because the steps are the app's own domain.
