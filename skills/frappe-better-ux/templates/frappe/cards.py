"""cards.py - whitelisted methods for Custom Number Cards of {{app}}.

Copy to {{app}}/api/cards.py. Point a Number Card (type Custom) at "{{app}}.api.cards.open_items".
The widget accepts a number or {"value", "fullForm", "route", "route_options"}; the route opens when
the card is clicked (verify on your bench: public/js/frappe/widgets/number_card_widget.js).

Rules: one indexed query per card (cost tier T0); permissions are checked by frappe.get_list; never
heavy work here (tier T2 belongs in a nightly snapshot). A card shows "All clear" in the label text of
the widget when the value is 0, so keep the number an integer.
"""
import frappe
from frappe import _
from frappe.utils import nowdate

DOCTYPE = "{{doctype}}"          # the doctype the card counts
OPEN_FILTERS = {"docstatus": 0}  # edit: what "open" means for {{app}}
OVERDUE_FIELD = "due_date"       # edit: a Date field on the doctype


def _count(filters: dict) -> int:
    # get_list applies the user's permissions; get_all would not.
    return len(frappe.get_list(DOCTYPE, filters=filters, pluck="name", limit_page_length=0))


@frappe.whitelist()
def open_items() -> dict:
    """Number of open items; click opens the filtered list."""
    return {
        "value": _count(OPEN_FILTERS),
        "fullForm": _("Open items"),
        "route": ["List", DOCTYPE],
        "route_options": dict(OPEN_FILTERS),
    }


@frappe.whitelist()
def overdue_items() -> dict:
    """Number of open items past their due date."""
    flt = dict(OPEN_FILTERS)
    flt[OVERDUE_FIELD] = ["<", nowdate()]
    return {
        "value": _count(flt),
        "fullForm": _("Overdue items"),
        "route": ["List", DOCTYPE],
        "route_options": flt,
    }
