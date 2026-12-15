from html import escape

import frappe

from frappe_npo.branding import get_portal_branding, json_for_script

no_cache = 1


def get_context(context):
	csrf_token = frappe.sessions.get_csrf_token()
	frappe.db.commit()
	branding = get_portal_branding()
	context.csrf_token = csrf_token
	context.app_title = escape(branding["title"], quote=True)
	context.app_favicon = escape(branding["favicon"], quote=True)
	context.branding_json = json_for_script(branding)
	return context
