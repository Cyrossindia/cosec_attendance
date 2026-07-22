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

		// --- Push Config: its own separate, top-level action ---
		if (["Not Enrolled", "User Push Queued"].includes(frm.doc.status)) {
			call_button("Push User to Device", "push_user_to_device", "Queuing User Configuration...");
		}

		// --- Enroll: its own separate, top-level action ---
		if (["User Pushed", "Enroll Queued"].includes(frm.doc.status)) {
			call_button("Enroll Credential", "enroll_credential", "Queuing Enroll Credential command...");
		}

		// --- Commands: every other per-user command, grouped together,
		//     available any time (not gated by the provisioning status,
		//     since these are ad-hoc actions rather than steps in the
		//     linear push -> enroll flow) ---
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
