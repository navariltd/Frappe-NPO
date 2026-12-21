# Copyright (c) 2013, Frappe Technologies Pvt. Ltd. and contributors
# For license information, please see license.txt


import frappe
from frappe import _
from frappe.query_builder.functions import Extract, Max
from pypika.enums import DatePart


def execute(filters=None):
	columns = get_columns(filters)
	data = get_data(filters)
	return columns, data


def get_columns(filters):
	return [
		_("Membership Type") + ":Link/Membership Type:100",
		_("Membership ID") + ":Link/Membership:140",
		_("Member ID") + ":Link/Member:140",
		_("Member Name") + ":Data:140",
		_("Email") + ":Data:140",
		_("Expiring On") + ":Date:120",
	]


def get_data(filters):
	filters["month"] = [
		"Jan",
		"Feb",
		"Mar",
		"Apr",
		"May",
		"Jun",
		"Jul",
		"Aug",
		"Sep",
		"Oct",
		"Nov",
		"Dec",
	].index(filters.month) + 1
	year_start_date, year_end_date = frappe.get_cached_value(
		"Fiscal Year", filters.get("fiscal_year"), ["year_start_date", "year_end_date"]
	)

	Member = frappe.qb.DocType("Member")
	Membership = frappe.qb.DocType("Membership")
	max_membership_date = Max(Membership.to_date).as_("max_membership_date")
	latest = (
		frappe.qb.from_(Membership)
		.select(Membership.name, Membership.membership_type, max_membership_date, Membership.member)
		.where(Membership.paid == 1)
		.groupby(Membership.member)
		.orderby(max_membership_date)
	)
	return (
		frappe.qb.from_(Member)
		.inner_join(latest)
		.on(Member.name == latest.member)
		.select(
			latest.membership_type,
			latest.name,
			Member.name,
			Member.member_name,
			Member.email_id,
			latest.max_membership_date,
		)
		.where(Extract(DatePart.month, latest.max_membership_date) == filters.get("month"))
		.where(latest.max_membership_date[year_start_date:year_end_date])
	).run()
