/* form_banner.js - health banner on the {{doctype}} form of {{app}}.
 * Server side: {{app}}.api.health.get_form_issues(doctype, name) returns
 *   [{"id", "severity": "blocker|warn|info", "message", "fix_label", "fix_route"}] sorted worst first.
 * Rules: show the top issue plus "and N more"; one fix button; the banner advises and never blocks save;
 * clear only a banner this script set; no call for new unsaved documents. On Frappe 15 only
 * frm.set_intro exists. frappe.ui.alert is Frappe 16 only (verify on your bench). */
frappe.ui.form.on("{{doctype}}", {
	refresh(frm) {
		if (frm.is_new()) return;
		frappe
			.xcall("{{app}}.api.health.get_form_issues", { doctype: frm.doctype, name: frm.doc.name })
			.then((issues) => {
				if (frm.__fbux_banner_set) {
					frm.set_intro("");
					frm.__fbux_banner_set = false;
				}
				if (!issues || !issues.length) return;
				const top = issues[0];
				const more = issues.length > 1 ? " " + __("and {0} more", [issues.length - 1]) : "";
				const color = top.severity === "blocker" ? "red" : top.severity === "warn" ? "orange" : "blue";
				frm.set_intro(frappe.utils.escape_html(top.message) + more, color);
				frm.__fbux_banner_set = true;
				if (top.fix_label && top.fix_route) {
					frm.add_custom_button(top.fix_label, () => frappe.set_route(top.fix_route), __("Fix"));
				}
			})
			.catch(() => {}); // failure: show nothing
	},
});
