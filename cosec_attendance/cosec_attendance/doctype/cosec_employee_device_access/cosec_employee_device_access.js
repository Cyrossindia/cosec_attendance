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
			if (group) {
				frm.add_custom_button(__(label), handler, __(group));
			} else {
				frm.add_custom_button(__(label), handler);
			}
		}

		// --- Add User / Update User: ALWAYS available, not gated by
		//     status — any change to the User Configuration fields
		//     (VIP, PIN, cards, validity, etc.) can be re-pushed to the
		//     device at any time by clicking this again. Label switches
		//     from "Add User" to "Update User" once it's been pushed at
		//     least once before. ---
		const already_pushed = !["Not Enrolled"].includes(frm.doc.status);
		call_button(
			already_pushed ? "Update User" : "Add User",
			"push_user_to_device",
			already_pushed ? "Re-pushing updated User Configuration..." : "Queuing User Configuration..."
		);

		// --- Enroll User: also always available (not gated), so it can
		//     be used to (re-)enroll a credential any time. ---
		call_button("Enroll User", "enroll_credential", "Queuing Enroll Credential command...");

		// --- Commands: every other per-user command, grouped together ---
		if (frm.doc.status === "Enrolled") {
			call_button(
				"Delete Credential", "delete_credential",
				"Queuing Delete Credential command...", "Commands",
				"This will queue a Delete Credential command for the device. Continue?"
			);
		}
		call_button("Get Credential", "get_credential", "Queuing Get Credential command...", "Commands");
		call_button("Set Credential", "set_credential", "Queuing Set Credential command...", "Commands");
		call_button(
			"Delete All Credentials", "delete_all_credentials",
			"Queuing Delete All Credentials command...", "Commands",
			"This will queue a command to delete ALL credentials for this employee on this device. Continue?"
		);
		call_button("Get Credential Count", "get_credential_count", "Queuing Get Credential Count command...", "Commands");
		call_button(
			"Delete User", "delete_user",
			"Queuing Delete User command...", "Commands",
			"This will queue a command to remove this employee entirely from the device. Continue?"
		);
		call_button("Get User Photo", "get_user_photo", "Queuing Get User Photo command...", "Commands");
		call_button("Set User Photo", "set_user_photo", "Queuing Set User Photo command...", "Commands");
	},
});
