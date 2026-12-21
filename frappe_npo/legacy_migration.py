import glob
import os

import frappe
from frappe.installer import remove_from_installed_apps
from frappe.model.rename_doc import rename_doc
from frappe.query_builder.functions import IfNull

APP = "frappe_npo"
LEGACY_APPS = ("changemakers", "non_profit")
SHARED_MODULE = "Non Profit"
MODULE_RENAMES = {"Frappe Changemakers": "Beneficiaries"}
DOCTYPE_RENAMES = {"Changemakers User Profile": "Beneficiary User Profile"}
SETTINGS_SOURCES = ("Non Profit Settings", "Changemakers Settings")
SETTINGS_TARGET = "Frappe NPO Settings"
CORE_DOCTYPES = {"Designation": ("Setup", "setup")}
LEGACY_MODULES = ("Non Profit", "Frappe Changemakers", "Beneficiaries")


def legacy_apps_installed():
	installed = frappe.get_installed_apps()
	return [app for app in LEGACY_APPS if app in installed]


def before_install():
	legacy = legacy_apps_installed()
	if not legacy:
		return

	if frappe.db.exists("Module Def", SHARED_MODULE):
		frappe.db.set_value("Module Def", SHARED_MODULE, "app_name", APP)

	return_core_doctypes()
	copy_settings()
	repair_dangling_links()
	# Last: DocType.after_rename commits.
	rename_doctypes()

	in_install = frappe.flags.in_install
	frappe.flags.in_install = False
	try:
		for app in legacy:
			remove_from_installed_apps(app)
	finally:
		frappe.flags.in_install = in_install

	frappe.db.commit()  # nosemgrep: frappe-manual-commit

	# Recreated by install_app.add_module_defs. Raw delete: on_trash deletes Sidebars.
	frappe.db.delete("Module Def", SHARED_MODULE)


def after_install():
	relink_modules()
	for doctype, (_module, folder) in CORE_DOCTYPES.items():
		frappe.reload_doc(folder, "doctype", frappe.scrub(doctype), force=True)
	frappe.db.commit()  # nosemgrep: frappe-manual-commit


def return_core_doctypes():
	for doctype, (module, _folder) in CORE_DOCTYPES.items():
		if frappe.db.exists("DocType", doctype):
			frappe.db.set_value("DocType", doctype, "module", module, update_modified=False)
	if frappe.db.has_column("Designation", "designation_name"):
		Designation = frappe.qb.DocType("Designation")
		(
			frappe.qb.update(Designation)
			.set(Designation.designation_name, Designation.name)
			.where(IfNull(Designation.designation_name, "") == "")
		).run()


def rename_doctypes():
	for old, new in DOCTYPE_RENAMES.items():
		if frappe.db.exists("DocType", old) and not frappe.db.exists("DocType", new):
			# in_patch: skips the developer_mode check and the move of doctype files.
			in_patch = frappe.flags.in_patch
			frappe.flags.in_patch = True
			try:
				rename_doc("DocType", old, new, force=True, ignore_permissions=True)
			finally:
				frappe.flags.in_patch = in_patch


def copy_settings():
	# tabSingles has no `creation` column for frappe.get_all to order by.
	Singles = frappe.qb.DocType("Singles")
	existing = set(
		frappe.qb.from_(Singles)
		.select(Singles.field)
		.where(Singles.doctype == SETTINGS_TARGET)
		.run(pluck=True)
	)
	for source in SETTINGS_SOURCES:
		rows = (
			frappe.qb.from_(Singles)
			.select(Singles.field, Singles.value)
			.where(Singles.doctype == source)
			.run(as_dict=True)
		)
		for row in rows:
			if row.field in existing:
				continue
			value = SETTINGS_TARGET if row.field == "name" else row.value
			(
				frappe.qb.into(Singles)
				.columns(Singles.doctype, Singles.field, Singles.value)
				.insert(SETTINGS_TARGET, row.field, value)
			).run()
			existing.add(row.field)


def customized_doctypes():
	"""DocTypes with a custom/*.json in this app."""
	doctypes = set()
	for path in glob.glob(os.path.join(frappe.get_app_path(APP), "*", "custom", "*.json")):
		doctypes.add(frappe.get_file_json(path)["doctype"])
	return doctypes


def after_migrate():
	"""Runs after orphan cleanup, which can delete a target DocType."""
	for doctype in repair_dangling_links():
		frappe.clear_cache(doctype=doctype)


def repair_dangling_links():
	"""Custom Link fields with a missing target become Data; Tables with a missing child are deleted.
	Returns the DocTypes changed."""
	CustomField = frappe.qb.DocType("Custom Field")
	DocType = frappe.qb.DocType("DocType")
	rows = (
		frappe.qb.from_(CustomField)
		.left_join(DocType)
		.on(DocType.name == CustomField.options)
		.select(
			CustomField.name, CustomField.dt, CustomField.fieldtype, CustomField.options, CustomField.module
		)
		.where(CustomField.fieldtype.isin(["Link", "Table", "Table MultiSelect"]))
		.where(DocType.name.isnull())
	).run(as_dict=True)
	customized = customized_doctypes()
	changed = set()
	for row in rows:
		if row.dt not in customized and row.module not in LEGACY_MODULES:
			continue
		changed.add(row.dt)
		if row.fieldtype == "Link":
			frappe.db.set_value(
				"Custom Field", row.name, {"fieldtype": "Data", "options": None}, update_modified=False
			)
			print(f"Custom Field {row.name}: Link to missing {row.options} -> Data")
		else:
			frappe.db.delete("Custom Field", row.name)
			print(f"Custom Field {row.name}: {row.fieldtype} of missing {row.options} deleted")
	return changed


def module_link_fields():
	tables = set(frappe.db.get_tables(cached=False))
	links = frappe.get_all(
		"DocField",
		filters={"fieldtype": "Link", "options": "Module Def"},
		fields=["parent", "fieldname"],
	) + frappe.get_all(
		"Custom Field",
		filters={"fieldtype": "Link", "options": "Module Def"},
		fields=["dt as parent", "fieldname"],
	)
	seen = set()
	for link in links:
		key = (link.parent, link.fieldname)
		if key in seen or f"tab{link.parent}" not in tables:
			continue
		if frappe.db.get_value("DocType", link.parent, "issingle"):
			continue
		seen.add(key)
		yield key


def relink_modules():
	for old, new in MODULE_RENAMES.items():
		if not frappe.db.exists("Module Def", old):
			continue
		for doctype, fieldname in module_link_fields():
			table = frappe.qb.DocType(doctype)
			frappe.qb.update(table).set(table[fieldname], new).where(table[fieldname] == old).run()
		frappe.db.set_value("Module Def", old, "app_name", APP)
	frappe.clear_cache()
