// Copyright (c) 2026, COSEC Attendance and contributors
// For license information, please see license.txt

frappe.ui.form.on("COSEC Employee Device Access", {
	refresh(frm) {
		if (frm.is_new()) return;

		if (["Not Enrolled", "User Push Queued"].includes(frm.doc.status)) {
			frm.add_custom_button(__("Push User to Device"), () => {
				frappe.call({
					method: "push_user_to_device",
					doc: frm.doc,
					freeze: true,
					freeze_message: __("Queuing User Configuration..."),
					callback: () => frm.reload_doc(),
				});
			});
		}

		if (["User Pushed", "Enroll Queued"].includes(frm.doc.status)) {
			frm.add_custom_button(__("Enroll Credential"), () => {
				frappe.call({
					method: "enroll_credential",
					doc: frm.doc,
					freeze: true,
					freeze_message: __("Queuing Enroll Credential command..."),
					callback: () => frm.reload_doc(),
				});
			});
		}

		if (frm.doc.status === "Enrolled") {
			frm.add_custom_button(__("Delete Credential"), () => {
				frappe.confirm(
					__("This will queue a Delete Credential command for the device. Continue?"),
					() => {
						frappe.call({
							method: "delete_credential",
							doc: frm.doc,
							freeze: true,
							freeze_message: __("Queuing Delete Credential command..."),
							callback: () => frm.reload_doc(),
						});
					}
				);
			});
		}
	},
});
