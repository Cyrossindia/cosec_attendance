// Copyright (c) 2026, COSEC Attendance and contributors
// For license information, please see license.txt

frappe.ui.form.on("COSEC Device", {
	refresh(frm) {
		if (frm.is_new()) return;

		function push_button(label, method, freeze_message) {
			frm.add_custom_button(__(label), () => {
				frappe.call({
					method: method,
					doc: frm.doc,
					freeze: true,
					freeze_message: __(freeze_message),
					callback: () => frm.reload_doc(),
				});
			}, __("Push Configuration"));
		}

		if (frm.doc.device_type && frm.doc.device_type.startsWith("8 -")) {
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

		push_button("Date & Time", "push_date_time_config", "Queuing Date & Time config...");
		push_button("Device Basic Config", "push_device_basic_config", "Queuing Device Basic config...");
		push_button("Function Key Config", "push_function_key_config", "Queuing Function Key config...");
		push_button("Enrollment Options", "push_enrollment_options", "Queuing Enrollment Options...");
		push_button("Reader Parameters", "push_reader_parameters", "Queuing Reader Parameters...");
		push_button("Finger Reader Parameters", "push_finger_reader_parameters", "Queuing Finger Reader Parameters...");
		push_button("Palm Reader Parameters", "push_palm_reader_parameters", "Queuing Palm Reader Parameters...");
		push_button("Door Features", "push_door_features", "Queuing Door Features...");
		push_button("System Timers", "push_system_timers", "Queuing System Timers...");
		push_button("FTP Server", "push_ftp_server_config", "Queuing FTP Server config...");

		frm.add_custom_button(__("Push Custom Configuration"), () => {
			frappe.call({
				method: "push_custom_config",
				doc: frm.doc,
				freeze: true,
				freeze_message: __("Queuing custom configuration..."),
				callback: () => frm.reload_doc(),
			});
		}, __("Advanced"));
	},
});
