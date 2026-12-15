from __future__ import annotations

import json
import os
from io import BytesIO
from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase
from PIL import Image

from frappe_npo.branding import (
	APP_NAME,
	CACHE_KEY,
	FAVICON_FIELD,
	LOGO_FIELD,
	SETTINGS_DOCTYPE,
	TITLE_FIELD,
	apply_branding_to_boot,
	get_app_branding,
	get_default_branding,
	get_portal_branding,
	json_for_script,
)
from frappe_npo.www.c import get_context as get_c_page_context


def _make_image_bytes(
	fmt: str = "PNG",
	size: tuple[int, int] = (64, 64),
	color: tuple[int, int, int] = (20, 90, 160),
) -> bytes:
	buf = BytesIO()
	img = Image.new("RGBA" if fmt == "PNG" else "RGB", size, color)
	img.save(buf, format=fmt)
	return buf.getvalue()


def _attach_public_file(
	filename: str,
	content: bytes,
	*,
	is_private: int = 0,
	attached_to_doctype: str | None = SETTINGS_DOCTYPE,
	attached_to_name: str | None = SETTINGS_DOCTYPE,
	attached_to_field: str | None = LOGO_FIELD,
):
	return frappe.get_doc(
		{
			"doctype": "File",
			"file_name": filename,
			"is_private": is_private,
			"attached_to_doctype": attached_to_doctype,
			"attached_to_name": attached_to_name,
			"attached_to_field": attached_to_field,
			"content": content,
		}
	).insert(ignore_permissions=True)


def _make_user(email: str, roles: list[str]):
	if frappe.db.exists("User", email):
		user = frappe.get_doc("User", email)
		user.roles = []
		for role in roles:
			user.append("roles", {"role": role})
		user.save(ignore_permissions=True)
		return user
	return frappe.get_doc(
		{
			"doctype": "User",
			"email": email,
			"first_name": "Test",
			"last_name": "Branding",
			"enabled": 1,
			"send_welcome_email": 0,
			"roles": [{"role": role} for role in roles],
		}
	).insert(ignore_permissions=True)


class TestFrappeNPOBranding(IntegrationTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		doc = frappe.get_single(SETTINGS_DOCTYPE)
		doc.set(TITLE_FIELD, "")
		doc.set(LOGO_FIELD, "")
		doc.set(FAVICON_FIELD, "")
		doc.save(ignore_permissions=True)
		frappe.cache.delete_value(CACHE_KEY)

	def test_b01_b02_defaults_and_independent_override_clear(self):
		default_title, default_logo = get_default_branding()
		self.assertEqual(default_title, "Frappe NPO")
		self.assertEqual(default_logo, "/assets/frappe_npo/non-profit.png")
		self.assertEqual(
			get_app_branding(),
			{"app_name": APP_NAME, "title": default_title, "logo": default_logo, "favicon": ""},
		)

		file_doc = _attach_public_file("frappe_npo-logo.png", _make_image_bytes("PNG", color=(15, 30, 45)))
		doc = frappe.get_single(SETTINGS_DOCTYPE)
		doc.set(TITLE_FIELD, "  Custom Brand  ")
		doc.set(LOGO_FIELD, file_doc.file_url)
		doc.save()

		b = get_app_branding()
		self.assertEqual(b["title"], "Custom Brand")
		self.assertTrue(b["logo"].startswith(f"{file_doc.file_url}?v="))

		doc.set(TITLE_FIELD, "")
		doc.save()
		b = get_app_branding()
		self.assertEqual(b["title"], default_title)
		self.assertTrue(b["logo"].startswith(f"{file_doc.file_url}?v="))

		doc.set(LOGO_FIELD, "")
		doc.save()
		self.assertEqual(
			get_app_branding(),
			{"app_name": APP_NAME, "title": default_title, "logo": default_logo, "favicon": ""},
		)

	def test_b03_b19_role_enforcement(self):
		_make_user("sysmgr_frappe_npo@example.com", ["System Manager"])
		_make_user("nonadmin_frappe_npo@example.com", ["Non Profit Manager"])

		frappe.set_user("sysmgr_frappe_npo@example.com")
		doc = frappe.get_single(SETTINGS_DOCTYPE)
		doc.set(TITLE_FIELD, "Admin Brand")
		doc.save()
		self.assertEqual(get_app_branding()["title"], "Admin Brand")

		frappe.set_user("nonadmin_frappe_npo@example.com")
		doc = frappe.get_single(SETTINGS_DOCTYPE)
		doc.razorpay_webhook_secret = "secret-webhook"
		doc.save()
		b = get_app_branding()
		self.assertEqual(set(b.keys()), {"app_name", "title", "logo", "favicon"})
		self.assertNotIn("secret-webhook", str(b))
		doc.set(TITLE_FIELD, "Evil")
		doc.save()
		self.assertEqual(get_app_branding()["title"], "Admin Brand")
		doc.flags.ignore_permlevel_for_fields = [TITLE_FIELD]
		doc.set(TITLE_FIELD, "Evil")
		with self.assertRaises(frappe.PermissionError):
			doc.save()

	def test_b05_b06_b07_b18_validation_and_disk_fallback(self):
		_default_title, default_logo = get_default_branding()
		for bad_title in ("A" * 81, "Bad\nTitle", "<script>alert(1)</script>"):
			bad_doc = frappe.get_single(SETTINGS_DOCTYPE)
			bad_doc.set(TITLE_FIELD, bad_title)
			with self.assertRaises(frappe.ValidationError):
				bad_doc.save()

		for bad_url in (
			"https://evil.example.com/a.png",
			"data:image/png;base64,AA==",
			"/private/files/a.png",
		):
			bad_doc = frappe.get_single(SETTINGS_DOCTYPE)
			bad_doc.set(LOGO_FIELD, bad_url)
			with self.assertRaises(frappe.ValidationError):
				bad_doc.save()

		priv = _attach_public_file(
			"frappe_npo-priv.png", _make_image_bytes("PNG", color=(50, 60, 70)), is_private=1
		)
		bad_doc = frappe.get_single(SETTINGS_DOCTYPE)
		bad_doc.set(LOGO_FIELD, priv.file_url)
		with self.assertRaises(frappe.ValidationError):
			bad_doc.save()
		self.assertEqual(frappe.db.get_value("File", priv.name, "is_private"), 1)

		svg = _attach_public_file("frappe_npo-spoof.png", b"<svg xmlns='http://www.w3.org/2000/svg'></svg>")
		bad_doc = frappe.get_single(SETTINGS_DOCTYPE)
		bad_doc.set(LOGO_FIELD, svg.file_url)
		with self.assertRaises(frappe.ValidationError):
			bad_doc.save()

		temp = _attach_public_file("frappe_npo-temp.webp", _make_image_bytes("WEBP", color=(80, 90, 100)))
		ok_doc = frappe.get_single(SETTINGS_DOCTYPE)
		ok_doc.set(TITLE_FIELD, "Live Title")
		ok_doc.set(LOGO_FIELD, temp.file_url)
		ok_doc.save()
		self.assertTrue(get_app_branding()["logo"].startswith(temp.file_url))

		disk_path = frappe.get_site_path("public", "files", os.path.basename(temp.file_url))
		os.remove(disk_path)
		fallback = get_app_branding()
		self.assertEqual(fallback["title"], "Live Title")
		self.assertEqual(fallback["logo"], default_logo)

	def test_b08_b09_boot_overlay_isolated_from_sibling_apps(self):
		default_title, default_logo = get_default_branding()
		doc = frappe.get_single(SETTINGS_DOCTYPE)
		doc.set(TITLE_FIELD, "Branded App")
		doc.save()

		sibling = {
			"app_name": "erpnext",
			"app_title": "ERPNext",
			"app_logo_url": "/assets/erpnext/images/erpnext-logo.svg",
			"on_apps_screen": True,
			"dock": [],
		}
		bootinfo = frappe._dict(
			app_data=[
				dict(sibling),
				{
					"app_name": APP_NAME,
					"app_title": default_title,
					"app_logo_url": default_logo,
					"on_apps_screen": True,
					"dock": [],
				},
			],
			desktop_icons=[
				{
					"name": "Frappe NPO",
					"label": "Frappe NPO",
					"icon_type": "Link",
					"app": APP_NAME,
					"standard": 1,
					"logo_url": default_logo,
				}
			],
		)
		with patch("frappe.get_installed_apps", return_value=["frappe", "erpnext", APP_NAME]):
			apply_branding_to_boot(bootinfo)

		self.assertEqual(bootinfo.app_data[0], sibling)
		self.assertEqual(bootinfo.app_data[1]["app_title"], "Branded App")
		self.assertEqual(bootinfo.desktop_icons[0]["label"], "Branded App")

	def test_b10_favicon_override_and_clear_independent_of_logo(self):
		_default_title, default_logo = get_default_branding()
		fav_doc = _attach_public_file(
			"frappe_npo-fav-a.png",
			_make_image_bytes("PNG", (64, 64), color=(30, 60, 90)),
			attached_to_field=FAVICON_FIELD,
		)

		doc = frappe.get_single(SETTINGS_DOCTYPE)
		doc.set(FAVICON_FIELD, fav_doc.file_url)
		doc.save()

		branding = get_app_branding()
		self.assertEqual(branding["logo"], default_logo)
		self.assertTrue(branding["favicon"].startswith(f"{fav_doc.file_url}?v="))

		doc.reload()
		doc.set(FAVICON_FIELD, "")
		doc.save()
		self.assertEqual(get_app_branding()["favicon"], "")

	def test_b11_portal_branding_fallback_chain(self):
		default_title, default_logo = get_default_branding()
		self.assertEqual(
			get_portal_branding(),
			{"title": default_title, "logo": default_logo, "favicon": default_logo},
		)

		logo_doc = _attach_public_file(
			"frappe_npo-brand-logo.png", _make_image_bytes("PNG", color=(15, 25, 35))
		)
		doc = frappe.get_single(SETTINGS_DOCTYPE)
		doc.set(TITLE_FIELD, "Navari NPO")
		doc.set(LOGO_FIELD, logo_doc.file_url)
		doc.save()

		portal_with_logo = get_portal_branding()
		self.assertEqual(portal_with_logo["title"], "Navari NPO")
		self.assertTrue(portal_with_logo["logo"].startswith(f"{logo_doc.file_url}?v="))
		self.assertEqual(portal_with_logo["favicon"], portal_with_logo["logo"])

		fav_doc = _attach_public_file(
			"frappe_npo-brand-fav.png",
			_make_image_bytes("PNG", (64, 64), color=(45, 55, 65)),
			attached_to_field=FAVICON_FIELD,
		)
		doc.reload()
		doc.set(FAVICON_FIELD, fav_doc.file_url)
		doc.save()

		portal_with_fav = get_portal_branding()
		self.assertEqual(portal_with_fav["title"], "Navari NPO")
		self.assertEqual(portal_with_fav["logo"], portal_with_logo["logo"])
		self.assertTrue(portal_with_fav["favicon"].startswith(f"{fav_doc.file_url}?v="))

	def test_b12_non_system_manager_cannot_change_favicon(self):
		_make_user("nonadmin_favicon_npo@example.com", ["Non Profit Manager"])
		fav_doc = _attach_public_file(
			"frappe_npo-acct-fav.png",
			_make_image_bytes("PNG", (64, 64), color=(75, 85, 95)),
			attached_to_field=FAVICON_FIELD,
		)

		frappe.set_user("nonadmin_favicon_npo@example.com")
		doc = frappe.get_single(SETTINGS_DOCTYPE)
		doc.flags.ignore_permlevel_for_fields = [FAVICON_FIELD]
		doc.set(FAVICON_FIELD, fav_doc.file_url)
		with self.assertRaises(frappe.PermissionError):
			doc.save()

	def test_b13_favicon_validation_rejects_svg_and_foreign_files(self):
		svg_fav = _attach_public_file(
			"frappe_npo-spoof-fav.png",
			b"<svg xmlns='http://www.w3.org/2000/svg'></svg>",
			attached_to_field=FAVICON_FIELD,
		)
		doc = frappe.get_single(SETTINGS_DOCTYPE)
		doc.set(FAVICON_FIELD, svg_fav.file_url)
		with self.assertRaises(frappe.ValidationError) as ctx_svg:
			doc.save()
		self.assertIn("Favicon", str(ctx_svg.exception))

		foreign_fav = _attach_public_file(
			"frappe_npo-foreign-fav.png",
			_make_image_bytes("PNG", (64, 64), color=(95, 105, 115)),
			attached_to_doctype="User",
			attached_to_name="Administrator",
			attached_to_field=None,
		)
		doc = frappe.get_single(SETTINGS_DOCTYPE)
		doc.set(FAVICON_FIELD, foreign_fav.file_url)
		with self.assertRaises(frappe.ValidationError) as ctx_foreign:
			doc.save()
		self.assertIn("Favicon", str(ctx_foreign.exception))

	def test_b14_json_for_script_and_portal_page_context(self):
		payload = {"title": "A&B</script>"}
		encoded = json_for_script(payload)
		self.assertNotIn("<", encoded)
		self.assertNotIn(">", encoded)
		self.assertNotIn("&", encoded)
		self.assertEqual(json.loads(encoded), payload)

		doc = frappe.get_single(SETTINGS_DOCTYPE)
		doc.set(TITLE_FIELD, "Tom & Jerry's")
		doc.save()

		with (
			patch("frappe.sessions.get_csrf_token", return_value="test-csrf"),
			patch("frappe.db.commit"),
		):
			ctx = get_c_page_context(frappe._dict())
		self.assertIn("&amp;", ctx.app_title)
		self.assertEqual(json.loads(ctx.branding_json), get_portal_branding())
