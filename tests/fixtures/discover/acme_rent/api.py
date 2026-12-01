import frappe


@frappe.whitelist()
def get_rent_due():
    return 0


@frappe.whitelist()
def fix_orphan_schedules():
    return 0


@frappe.whitelist(allow_guest=True)
def ping_public():
    return "pong"


def validate_invoice(doc, method=None):
    pass
