frappe.ui.form.on("Donation Allocation", {
	refresh(frm) {
		if (!frm.doc.from_date) {
			frm.set_value("from_date", frappe.datetime.get_today());
		}

		if (frm.doc.donation) {
			calculate_unallocated_amount(frm);
		}
	},

	before_save: function (frm) {
		update_total_amount(frm);
	},

	donation_total_paid_amount(frm) {
		calculate_unallocated_amount(frm);
	},

	total_amount(frm) {
		if (
			frm.doc.total_amount &&
			frm.doc.donation_unallocated_amount &&
			flt(frm.doc.total_amount) > flt(frm.doc.donation_unallocated_amount)
		) {
			frappe.msgprint(
				__("Total Allocation Amount cannot be greater than the Unallocated Balance.")
			);
			frm.set_value("total_amount", "");
		}
	},

	donation(frm) {
		calculate_unallocated_amount(frm);
	},
});

frappe.ui.form.on("Disbursement Order Item", {
	qty: function (frm) {
		update_total_amount(frm);
	},

	rate: function (frm) {
		update_total_amount(frm);
	},

	items_remove: function (frm) {
		update_total_amount(frm);
	},
});

function calculate_unallocated_amount(frm) {
	if (!frm.doc.donation || !frm.doc.donation_total_paid_amount) return;

	frappe.call({
		method: "frappe_npo.beneficiaries.doctype.donation_allocation.donation_allocation.get_total_allocated_amount",
		args: {
			donation_name: frm.doc.donation,
			exclude_allocation: frm.doc.name || null,
		},
		callback: (r) => {
			if (r.message !== undefined) {
				const allocated = r.message;
				const unallocated = frm.doc.donation_total_paid_amount - allocated;
				frm.set_value("donation_unallocated_amount", unallocated);
			}
		},
	});
}

function update_total_amount(frm) {
	let total = 0;
	(frm.doc.items || []).forEach((row) => {
		row.amount = flt(row.rate || 0) * flt(row.qty || 0);
		total += flt(row.amount || 0);
	});
	frm.set_value("total_amount", total);
}
