// Copyright (c) 2026, COSEC Attendance and contributors
// For license information, please see license.txt

frappe.ui.form.on("COSEC Employee", {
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

		// Determine label: "Add" if every assigned device is still
		// "Not Enrolled", otherwise "Update" (at least one device has
		// progressed further, so this is a re-push rather than a first push).
		const rows = frm.doc.device_assignments || [];
		const any_pushed = rows.some((r) => r.status && r.status !== "Not Enrolled");

		// --- Top-level: Add/Update User + Enroll, on ALL assigned devices ---
		call_button(
			any_pushed ? "Update User on All Devices" : "Add User on All Devices",
			"push_user_to_all_devices",
			"Pushing User Configuration to all assigned devices..."
		);
		call_button("Enroll Credential on All Devices", "enroll_credential_all_devices", "Queuing Enroll Credential on all assigned devices...");

		// --- Commands group: remaining actions, applied to every assigned device at once ---
		call_button(
			"Delete Credential on All Devices", "delete_credential_all_devices",
			"Queuing Delete Credential on all assigned devices...", "Commands",
			"This will queue a Delete Credential command on every device this employee is assigned to. Continue?"
		);
		call_button("Get Credential on All Devices", "get_credential_all_devices", "Queuing Get Credential on all assigned devices...", "Commands");
		call_button("Set Credential on All Devices", "set_credential_all_devices", "Queuing Set Credential on all assigned devices...", "Commands");
		call_button(
			"Delete All Credentials on All Devices", "delete_all_credentials_all_devices",
			"Queuing Delete All Credentials on all assigned devices...", "Commands",
			"This deletes this credential type for EVERY user on EVERY device this employee is assigned to, not just this employee. Continue?"
		);
		call_button("Get Credential Count on All Devices", "get_credential_count_all_devices", "Queuing Get Credential Count on all assigned devices...", "Commands");
		call_button(
			"Delete User on All Devices", "delete_user_all_devices",
			"Queuing Delete User on all assigned devices...", "Commands",
			"This will remove this employee entirely from every assigned device. Continue?"
		);
		call_button("Get User Photo on All Devices", "get_user_photo_all_devices", "Queuing Get User Photo on all assigned devices...", "Commands");
		call_button("Set User Photo on All Devices", "set_user_photo_all_devices", "Queuing Set User Photo on all assigned devices...", "Commands");
	},

	photo_upload(frm) {
		if (!frm.doc.photo_upload) return;

		const ext = frm.doc.photo_upload.split(".").pop().toLowerCase();
		const format_map = { jpeg: "0 - jpeg", jpg: "1 - jpg", png: "2 - png", bmp: "3 - bmp" };
		if (format_map[ext]) {
			frm.set_value("photo_format", format_map[ext]);
		}

		fetch(frm.doc.photo_upload)
			.then((r) => r.blob())
			.then((blob) => {
				const reader = new FileReader();
				reader.onloadend = () => {
					const base64 = reader.result.split(",")[1];
					frm.set_value("set_user_photo_data", base64);
					frappe.show_alert({ message: __("Photo converted to base64."), indicator: "green" });
				};
				reader.readAsDataURL(blob);
			})
			.catch(() => {
				frappe.msgprint(__("Could not read the uploaded file. Please try attaching it again."));
			});
	},
});
