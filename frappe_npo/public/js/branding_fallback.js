(() => {
	const DEFAULT_LOGO = "/assets/frappe_npo/non-profit.png";

	function getActiveCustomLogo() {
		const app = (frappe.boot?.app_data || []).find((row) => row.app_name === "frappe_npo");
		const logo = app?.app_logo_url;
		if (!logo || logo === DEFAULT_LOGO) return null;
		return logo;
	}

	document.addEventListener(
		"error",
		(event) => {
			const img = event.target;
			if (!img || img.tagName !== "IMG") return;
			if (img.dataset.frappeNpoFallbackApplied === "1") return;

			const customLogo = getActiveCustomLogo();
			if (!customLogo) return;

			const srcAttr = img.getAttribute("src") || "";
			if (srcAttr === customLogo || img.src.endsWith(customLogo)) {
				img.dataset.frappeNpoFallbackApplied = "1";
				img.src = DEFAULT_LOGO;
			}
		},
		true
	);
})();
