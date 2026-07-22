// Copyright (c) 2026, COSEC Attendance and contributors
// For license information, please see license.txt

frappe.ui.form.on("COSEC Device", {
	refresh(frm) {
		if (!frm.is_new() && frm.doc.device_type && frm.doc.device_type.startsWith("8 -")) {
			frm.add_custom_button(__("Enable Face Recognition"), () => {
				frappe.call({
					method: "enable_face_recognition",
					doc: frm.doc,
					freeze: true,
					freeze_message: __("Queuing Face Parameters config..."),
					callback: () => frm.reload_doc(),
				});
			});
		}
		if (!frm.is_new()) {
			frm.add_custom_button(__("Push Custom Configuration"), () => {
				frappe.call({
					method: "push_custom_config",
					doc: frm.doc,
					freeze: true,
					freeze_message: __("Queuing custom configuration..."),
					callback: () => frm.reload_doc(),
				});
			}, __("Advanced"));
		}
	},
});
