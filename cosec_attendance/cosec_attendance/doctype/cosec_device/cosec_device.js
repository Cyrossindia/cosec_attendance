// Copyright (c) 2026, COSEC Attendance and contributors
// For license information, please see license.txt

frappe.ui.form.on("COSEC Device", {
	refresh(frm) {
		if (frm.is_new()) return;

		function push_button(label, method, freeze_message, group, confirm_message) {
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

		// --- Device Configuration button group ---
		push_button("Date & Time", "push_date_time_config", "Queuing Date & Time config...", "Device Configuration");
		push_button("Device Basic Config", "push_device_basic_config", "Queuing Device Basic config...", "Device Configuration");
		push_button("Function Key Config", "push_function_key_config", "Queuing Function Key config...", "Device Configuration");
		push_button("Enrollment Options", "push_enrollment_options", "Queuing Enrollment Options...", "Device Configuration");
		push_button("Reader Parameters", "push_reader_parameters", "Queuing Reader Parameters...", "Device Configuration");
		push_button("Finger Reader Parameters", "push_finger_reader_parameters", "Queuing Finger Reader Parameters...", "Device Configuration");
		push_button("Door Features", "push_door_features", "Queuing Door Features...", "Device Configuration");
		push_button("System Timers", "push_system_timers", "Queuing System Timers...", "Device Configuration");
		push_button("FTP Server", "push_ftp_server_config", "Queuing FTP Server config...", "Device Configuration");
		if (frm.doc.device_type && frm.doc.device_type.startsWith("8 -")) {
			push_button("Enable Face Recognition", "enable_face_recognition", "Queuing Face Parameters config...", "Device Configuration");
		}
		push_button("Push Custom Configuration", "push_custom_config", "Queuing custom configuration...", "Device Configuration");

		// --- Device Command button group ---
		push_button("Clear Alarm", "clear_alarm", "Queuing Clear Alarm command...", "Device Command");
		push_button("Acknowledge Alarm", "acknowledge_alarm", "Queuing Acknowledge Alarm command...", "Device Command");
		push_button("Lock Door", "lock_door", "Queuing Lock Door command...", "Device Command");
		push_button("Unlock Door", "unlock_door", "Queuing Unlock Door command...", "Device Command");
		push_button("Normalize Door", "normalize_door", "Queuing Normalize Door command...", "Device Command");
		push_button("Open Door", "open_door", "Queuing Open Door command...", "Device Command");
		push_button("Get Current Event Seq No", "get_current_event_seq_no", "Queuing Get Current Event Seq No command...", "Device Command");
		push_button(
			"Default Device", "default_device",
			"Queuing Default Device command...", "Device Command",
			"This will soft factory-default the device. This cannot be undone. Continue?"
		);
		push_button(
			"Reboot Device", "reboot_device",
			"Queuing Reboot Device command...", "Device Command",
			"This will restart the device. Continue?"
		);
		push_button("Activate Aux Relay", "activate_aux_relay", "Queuing Activate Aux Relay command...", "Device Command");
		push_button("Deactivate Aux Relay", "deactivate_aux_relay", "Queuing Deactivate Aux Relay command...", "Device Command");
		push_button(
			"Firmware Upgrade", "firmware_upgrade",
			"Queuing Firmware Upgrade command...", "Device Command",
			"This will trigger a firmware upgrade from the configured FTP server. Continue?"
		);
		push_button("Get User Count", "get_user_count", "Queuing Get User Count command...", "Device Command");
	},
});
