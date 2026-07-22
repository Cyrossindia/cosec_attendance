// Copyright (c) 2026, COSEC Attendance and contributors
// For license information, please see license.txt

frappe.ui.form.on("COSEC Employee Device Access", {
	refresh(frm) {
		if (frm.is_new()) return;

		function call_button(label, method, freeze_message, group, confirm_message) {
			const action = () => {
				frappe.call({
					method: method,
					doc: frm.doc,
					freeze: true,
					freeze_message: __(freeze_message),
					callback: () => frm.reload_doc(),
				});
			};
			const handler = confirm_message
				? () => frappe.confirm(__(confirm_message), action)
				: action;
			frm.add_custom_button(__(label), handler, __(group));
		}

		// --- User Configuration button group ---
		const already_pushed = !["Not Enrolled"].includes(frm.doc.status);
		call_button(
			already_pushed ? "Update User" : "Add User",
			"push_user_to_device",
			already_pushed ? "Re-pushing updated User Configuration..." : "Queuing User Configuration...",
			"User Configuration"
		);

		// --- User Command button group ---
		call_button("Enroll Credential", "enroll_credential", "Queuing Enroll Credential command...", "User Command");
		call_button(
			"Delete Credential", "delete_credential",
			"Queuing Delete Credential command...", "User Command",
			"This will queue a Delete Credential command for the device. Continue?"
		);
		call_button("Get Credential", "get_credential", "Queuing Get Credential command...", "User Command");
		call_button("Set Credential", "set_credential", "Queuing Set Credential command...", "User Command");
		call_button(
			"Delete All Credentials", "delete_all_credentials",
			"Queuing Delete All Credentials command...", "User Command",
			"This deletes this credential type for EVERY user on the device, not just this employee. Continue?"
		);
		call_button("Get Credential Count", "get_credential_count", "Queuing Get Credential Count command...", "User Command");
		call_button(
			"Delete User", "delete_user",
			"Queuing Delete User command...", "User Command",
			"This will queue a command to remove this employee entirely from the device. Continue?"
		);
		call_button("Get User Photo", "get_user_photo", "Queuing Get User Photo command...", "User Command");
		call_button("Set User Photo", "set_user_photo", "Queuing Set User Photo command...", "User Command");
	},
});
