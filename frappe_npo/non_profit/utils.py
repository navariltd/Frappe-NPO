import frappe


def get_company():
	company = frappe.defaults.get_defaults().company
	if company:
		return company
	else:
		company = frappe.get_list("Company", limit=1)
		if company:
			return company[0].name
	return None


def before_tests():
	"""Use the company from ERPNext's test data instead of running the setup wizard."""
	# Importing erpnext.tests.utils runs BootStrapTestData, which creates _Test Company.
	import erpnext.tests.utils

	company = "_Test Company"
	frappe.db.set_single_value("Global Defaults", "default_company", company)
	frappe.db.set_default("company", company)
	frappe.db.set_single_value("Frappe NPO Settings", {"company": company, "donation_company": company})
	frappe.db.commit()  # nosemgrep: frappe-manual-commit
