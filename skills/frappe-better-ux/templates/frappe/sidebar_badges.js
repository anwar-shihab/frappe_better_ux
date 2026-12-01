/* sidebar_badges.js - count pills on sidebar rows for {{app}} (Frappe 16 sidebar).
 * Ship as app_include_js. The core Sidebar Item has no badge field, so this file adds pills.
 * Rules: ONE whitelisted call returns all counts, cached 60 s in memory; zero shows no pill;
 * a failed call shows nothing; counts are numbers, text is set with textContent.
 * Server side: return {"<row label>": {"count": n, "tone": "warn|info|bad"}} from BADGE_METHOD.
 * Verify the selector on your bench: public/js/frappe/ui/sidebar/sidebar_item.html (data-id = row label). */
(function () {
	const PREFIX = "{{prefix}}";
	const BADGE_METHOD = "{{app}}.api.badges.get_counts";
	const TTL_MS = 60 * 1000;
	let cache = { at: 0, data: null, pending: null };

	function fetchCounts() {
		const now = Date.now();
		if (cache.data && now - cache.at < TTL_MS) return Promise.resolve(cache.data);
		if (cache.pending) return cache.pending;
		cache.pending = frappe
			.xcall(BADGE_METHOD)
			.then((data) => {
				cache = { at: Date.now(), data: data || {}, pending: null };
				return cache.data;
			})
			.catch(() => {
				cache = { at: Date.now(), data: {}, pending: null }; // failure: show nothing, retry after TTL
				return cache.data;
			});
		return cache.pending;
	}

	function paint(data) {
		document.querySelectorAll(".body-sidebar .sidebar-item-container[data-id]").forEach((row) => {
			const control = row.querySelector(".sidebar-item-control");
			if (!control) return;
			const old = control.querySelector("." + PREFIX + "-pill");
			if (old) old.remove();
			const entry = data[row.getAttribute("data-id")];
			if (!entry || !(entry.count > 0)) return; // zero: no pill
			const pill = document.createElement("span");
			pill.className = PREFIX + "-pill " + PREFIX + "-" + (entry.tone || "info");
			pill.textContent = String(entry.count);
			pill.setAttribute("aria-label", String(entry.count));
			control.appendChild(pill);
		});
	}

	function refresh() {
		if (!frappe.session || frappe.session.user === "Guest") return;
		fetchCounts().then(paint);
	}

	$(document).on("app_ready", refresh);
	if (frappe.router && frappe.router.on) frappe.router.on("change", () => setTimeout(refresh, 300));
})();
