// Copyright (c) 2026, COSEC Attendance and contributors
// For license information, please see license.txt

frappe.ui.form.on("Leave Accrual Process", {
	refresh(frm) {
		if (!frm.is_new() && frm.doc.status !== "Running") {
			frm.add_custom_button(__("Run Now"), () => {
				frappe.call({
					method: "run",
					doc: frm.doc,
					freeze: true,
					freeze_message: __("Posting leave accrual..."),
					callback: () => frm.reload_doc(),
				});
			});
		}
	},
});
