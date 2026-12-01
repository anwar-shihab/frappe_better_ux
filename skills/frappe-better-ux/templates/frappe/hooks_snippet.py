# hooks_snippet.py - lines to merge into {{app}}/hooks.py (do not copy the file as it is).
# Every name below is a hook that Frappe reads; verify on your bench version.

# One CSS file with the tokens and components, one JS namespace file, one sidebar-badge file.
app_include_css = [
    "/assets/{{app}}/css/ux_tokens.css",
    "/assets/{{app}}/css/components.css",
]
app_include_js = [
    "/assets/{{app}}/js/sidebar_badges.js",
]

# Own icon sprite (symbols named icon-<name>); only if Lucide has no suitable icon. Frappe 16 only.
# app_include_icons = ["/assets/{{app}}/icons/{{prefix}}.svg"]

# Per-form client script that adds the health banner: keep it next to the doctype, not here (doctype_js),
# when you own the doctype. For a core doctype use doctype_js.
doctype_js = {
    "{{doctype}}": "public/js/form_banner.js",
}

# Custom HTML Blocks are not file-synced: export them as fixtures (filter by prefix) or create them in a patch.
fixtures = [
    {"dt": "Custom HTML Block", "filters": [["name", "like", "{{prefix}} %"]]},
]

# Nightly snapshot job for T2 metrics (a page load never runs T2).
scheduler_events = {
    "daily": ["{{app}}.metrics.snapshot.run_nightly"],
}

# Bump a revision counter when documents change (no computing in the event: one Redis INCR).
doc_events = {
    "{{doctype}}": {
        "on_update": "{{app}}.metrics.cache.bump_rev",
        "on_trash": "{{app}}.metrics.cache.bump_rev",
    },
}

# Cleanup on uninstall: remove custom fields, property setters and your workspaces; keep roles.
# before_uninstall = "{{app}}.uninstall.before_uninstall"
