/* One source of JS for every Custom HTML Block (runs with `root_element` set to the shadow root).
 * Server side: {{app}}.api.health.get_panel() returns {"verdict": "21 of 27 checks pass", "ready": true,
 * "issues": [{"id", "severity", "message", "fix_label", "fix_route"}]}.
 * Text is set with textContent. Failure shows an empty panel, never an error dialog. */
(function () {
	const P = "{{prefix}}";
	const root = root_element;
	const list = root.querySelector('[data-slot="list"]');
	const verdict = root.querySelector('[data-slot="verdict"]');
	const tone = { blocker: "bad", warn: "warn", info: "info" };

	function row(issue) {
		const el = document.createElement("div");
		el.className = P + "-block__row";
		const pill = document.createElement("span");
		pill.className = P + "-pill " + P + "-" + (tone[issue.severity] || "info");
		pill.textContent = issue.severity;
		const link = document.createElement("a");
		link.textContent = issue.message;
		link.href = "#";
		link.addEventListener("click", (e) => {
			e.preventDefault();
			if (issue.fix_route) frappe.set_route(issue.fix_route);
		});
		el.append(pill, link);
		return el;
	}

	frappe
		.xcall("{{app}}.api.health.get_panel")
		.then((res) => {
			verdict.textContent = res.verdict;
			verdict.className = P + "-pill " + P + "-" + (res.ready ? "ok" : "bad");
			list.replaceChildren();
			if (!res.issues.length) {
				const ok = document.createElement("div");
				ok.textContent = __("All clear");
				list.appendChild(ok);
			}
			res.issues.forEach((i) => list.appendChild(row(i)));
		})
		.catch(() => {
			verdict.textContent = "";
		});
})();
