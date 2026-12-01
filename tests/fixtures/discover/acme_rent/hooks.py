app_name = "acme_rent"
app_title = "Acme Rent"
app_publisher = "Example Publisher"
app_email = "dev@example.com"
app_description = "Fictional rent roll app"
required_apps = ["erpnext"]
doctype_js = {"Sales Invoice": "public/js/sales_invoice.js"}
doc_events = {"Sales Invoice": {"validate": "acme_rent.api.validate_invoice", "on_submit": ["acme_rent.api.post_rent", "acme_rent.api.notify"]}}
after_install = "acme_rent.setup.install.after_install"
fixtures = [{"dt": "Custom Field", "filters": [["module", "=", "Acme Rent"]]}]
