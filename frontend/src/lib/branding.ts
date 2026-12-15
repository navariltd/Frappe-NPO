export const DEFAULT_APP_TITLE = "Frappe NPO"
export const DEFAULT_APP_LOGO = "/assets/frappe_npo/non-profit.png"
const MAX_TITLE_LENGTH = 80

export type AppBranding = {
	title: string
	logo: string
	favicon: string
}

let cachedBranding: AppBranding | null = null

function isSafeLocalUrl(value: unknown): value is string {
	return typeof value === "string" && value.startsWith("/") && !value.startsWith("//")
}

function normalizeTitle(value: unknown): string {
	if (typeof value !== "string") {
		return DEFAULT_APP_TITLE
	}
	const trimmed = value.trim()
	if (!trimmed || trimmed.length > MAX_TITLE_LENGTH) {
		return DEFAULT_APP_TITLE
	}
	return trimmed
}

export function readAppBranding(
	doc: Document | undefined = typeof document === "undefined" ? undefined : document
): AppBranding {
	const defaults: AppBranding = {
		title: DEFAULT_APP_TITLE,
		logo: DEFAULT_APP_LOGO,
		favicon: DEFAULT_APP_LOGO,
	}

	const el = doc?.getElementById("frappe-npo-branding")
	const raw = el?.textContent?.trim()
	if (!raw) {
		return defaults
	}

	try {
		const parsed: unknown = JSON.parse(raw)
		if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) {
			return defaults
		}
		const record = parsed as Record<string, unknown>
		const title = normalizeTitle(record.title)
		const logo = isSafeLocalUrl(record.logo) ? record.logo : DEFAULT_APP_LOGO
		const favicon = isSafeLocalUrl(record.favicon) ? record.favicon : logo
		return { title, logo, favicon }
	} catch {
		return defaults
	}
}

export function getAppBranding(): AppBranding {
	if (!cachedBranding) {
		cachedBranding = readAppBranding()
	}
	return cachedBranding
}

export function applyDocumentBranding(
	branding: AppBranding,
	doc: Document | undefined = typeof document === "undefined" ? undefined : document
): void {
	if (!doc) {
		return
	}
	doc.title = branding.title

	const iconLinks = doc.querySelectorAll<HTMLLinkElement>(
		'link[rel="icon"], link[rel="apple-touch-icon"]'
	)
	iconLinks.forEach((link) => {
		link.setAttribute("href", branding.favicon)
		if (link.getAttribute("rel") === "icon") {
			link.removeAttribute("type")
		}
	})
}
