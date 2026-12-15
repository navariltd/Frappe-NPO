// Copyright (c) 2026, Navari Ltd and contributors
// For license information, please see license.txt

frappe.ui.form.on("Frappe NPO Settings", {
	refresh(frm) {
		const is_admin =
			frappe.session.user === "Administrator" || frappe.user.has_role("System Manager");
		if (!is_admin) {
			return;
		}

		for (const fieldname of ["app_logo", "app_favicon"]) {
			const field = frm.get_field(fieldname);
			if (field && !field._npo_branding_upload_wrapped) {
				field._npo_branding_upload_wrapped = true;
				const orig_set_upload_options = field.set_upload_options.bind(field);
				field.set_upload_options = function () {
					orig_set_upload_options();
					this.upload_options.make_attachments_public = 1;
					this.upload_options.allow_web_link = false;
					this.upload_options.allow_toggle_private = false;
					this.upload_options.allow_take_photo = false;
					this.upload_options.restrictions = Object.assign(
						{},
						this.upload_options.restrictions,
						{
							allowed_file_types: ["image/png", "image/jpeg", "image/webp"],
							max_file_size: 2 * 1024 * 1024,
						}
					);
				};
			}
		}

		frm.remove_custom_button(__("Restore Default Branding"));
		frm.add_custom_button(__("Restore Default Branding"), () => {
			frm.set_value("app_title", "");
			frm.set_value("app_logo", "");
			frm.set_value("app_favicon", "");
		});
	},
});
