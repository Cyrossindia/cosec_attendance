// Copyright (c) 2026, COSEC Attendance and contributors
// For license information, please see license.txt

const ENROLL_CRED_TYPES = [
	{ label: "Read-Only Card", value: "1 - Read-Only Card" },
	{ label: "Smart Card", value: "2 - Smart Card" },
	{ label: "Finger", value: "3 - Finger" },
	{ label: "Face", value: "6 - Face" },
];
const SIMPLE_CRED_TYPES = [
	{ label: "Card", value: "1 - Card" },
	{ label: "Finger", value: "2 - Finger" },
	{ label: "Face", value: "4 - Face" },
];

function get_assigned_devices(frm) {
	return (frm.doc.device_assignments || []).map((r) => r.device).filter(Boolean);
}

function device_select_field(frm, fieldname = "device", label = "Device") {
	return {
		fieldname: fieldname,
		fieldtype: "Select",
		label: label,
		options: get_assigned_devices(frm),
		reqd: 1,
	};
}

frappe.ui.form.on("COSEC Employee", {
	refresh(frm) {
		if (frm.is_new()) return;

		const devices = get_assigned_devices(frm);

		// --- User Configuration: bulk push, no dialog (pure API action) ---
		frm.add_custom_button(__("Push to Device"), () => {
			frappe.call({
				method: "push_user_to_all_devices",
				doc: frm.doc,
				freeze: true,
				freeze_message: __("Pushing User Configuration to all assigned devices..."),
				callback: () => frm.reload_doc(),
			});
		});

		if (!devices.length) {
			frm.dashboard.set_headline(__("Add at least one device under the Devices tab before using the Commands below."));
			return;
		}

		// --- Enroll Credential ---
		frm.add_custom_button(__("Enroll Credential"), () => {
			const d = new frappe.ui.Dialog({
				title: __("Enroll Credential"),
				fields: [
					device_select_field(frm),
					{ fieldname: "cred_type", fieldtype: "Select", label: "Credential Type", options: ENROLL_CRED_TYPES.map((c) => c.value), reqd: 1 },
					{ fieldname: "count", fieldtype: "Int", label: "Number of Credentials", default: 1 },
				],
				primary_action_label: __("Enroll"),
				primary_action: (values) => {
					frappe.call({
						method: "enroll_credential",
						doc: frm.doc,
						args: values,
						freeze: true,
						freeze_message: __("Queuing Enroll Credential command..."),
						callback: () => {
							d.hide();
							frm.reload_doc();
						},
					});
				},
			});
			d.show();
		}, __("Commands"));

		// --- Get Credential ---
		frm.add_custom_button(__("Get Credential"), () => {
			const d = new frappe.ui.Dialog({
				title: __("Get Credential"),
				fields: [
					device_select_field(frm),
					{ fieldname: "cred_type", fieldtype: "Select", label: "Credential Type", options: SIMPLE_CRED_TYPES.map((c) => c.value), reqd: 1 },
				],
				primary_action_label: __("Get"),
				primary_action: (values) => {
					frappe.call({
						method: "get_credential",
						doc: frm.doc,
						args: values,
						freeze: true,
						freeze_message: __("Queuing Get Credential command..."),
						callback: () => {
							d.hide();
							frm.reload_doc();
						},
					});
				},
			});
			d.show();
		}, __("Commands"));

		// --- Set Credential ---
		frm.add_custom_button(__("Set Credential"), () => {
			const d = new frappe.ui.Dialog({
				title: __("Set Credential"),
				fields: [
					device_select_field(frm),
					{ fieldname: "cred_type", fieldtype: "Select", label: "Credential Type", options: SIMPLE_CRED_TYPES.map((c) => c.value), reqd: 1 },
				],
				primary_action_label: __("Send"),
				primary_action: (values) => {
					frappe.call({
						method: "set_credential",
						doc: frm.doc,
						args: values,
						freeze: true,
						freeze_message: __("Queuing Set Credential command..."),
						callback: () => {
							d.hide();
							frm.reload_doc();
						},
					});
				},
			});
			d.show();
		}, __("Commands"));

		// --- Delete Credential ---
		frm.add_custom_button(__("Delete Credential"), () => {
			const d = new frappe.ui.Dialog({
				title: __("Delete Credential"),
				fields: [
					device_select_field(frm),
					{ fieldname: "cred_type", fieldtype: "Select", label: "Credential Type", options: SIMPLE_CRED_TYPES.map((c) => c.value), reqd: 1 },
				],
				primary_action_label: __("Delete"),
				primary_action: (values) => {
					frappe.confirm(__("This will queue a Delete Credential command for the selected device. Continue?"), () => {
						frappe.call({
							method: "delete_credential",
							doc: frm.doc,
							args: values,
							freeze: true,
							freeze_message: __("Queuing Delete Credential command..."),
							callback: () => {
								d.hide();
								frm.reload_doc();
							},
						});
					});
				},
			});
			d.show();
		}, __("Commands"));

		// --- Delete All Credentials (device-wide, applies to every
		//     assigned device automatically -- no device picker) ---
		frm.add_custom_button(__("Delete All Credentials"), () => {
			const d = new frappe.ui.Dialog({
				title: __("Delete All Credentials"),
				fields: [
					{ fieldname: "cred_type", fieldtype: "Select", label: "Credential Type", options: SIMPLE_CRED_TYPES.map((c) => c.value), reqd: 1 },
					{ fieldname: "note", fieldtype: "HTML", options: `<p class="text-muted">${__("This deletes this credential type for EVERY user on EVERY device this employee is assigned to, not just this employee.")}</p>` },
				],
				primary_action_label: __("Delete All"),
				primary_action: (values) => {
					frappe.confirm(__("Are you sure? This affects every user on every assigned device."), () => {
						frappe.call({
							method: "delete_all_credentials",
							doc: frm.doc,
							args: values,
							freeze: true,
							freeze_message: __("Queuing Delete All Credentials..."),
							callback: () => {
								d.hide();
								frm.reload_doc();
							},
						});
					});
				},
			});
			d.show();
		}, __("Commands"));

		// --- Get Credential Count ---
		frm.add_custom_button(__("Get Credential Count"), () => {
			const d = new frappe.ui.Dialog({
				title: __("Get Credential Count"),
				fields: [
					device_select_field(frm),
					{ fieldname: "cred_type", fieldtype: "Select", label: "Credential Type", options: SIMPLE_CRED_TYPES.map((c) => c.value), reqd: 1 },
				],
				primary_action_label: __("Get Count"),
				primary_action: (values) => {
					frappe.call({
						method: "get_credential_count",
						doc: frm.doc,
						args: values,
						freeze: true,
						freeze_message: __("Queuing Get Credential Count command..."),
						callback: () => {
							d.hide();
							frappe.msgprint(__("Queued — the count will appear in the response once the device replies. Check COSEC Command Queue."));
						},
					});
				},
			});
			d.show();
		}, __("Commands"));

		// --- Delete User (multi-select: pick one device, several, or all) ---
		frm.add_custom_button(__("Delete User"), () => {
			const d = new frappe.ui.Dialog({
				title: __("Delete User"),
				fields: [
					{
						fieldname: "devices", fieldtype: "MultiSelectList", label: "Device(s)",
						get_data: () => devices.map((dv) => ({ value: dv, description: dv })),
						reqd: 1,
					},
				],
				primary_action_label: __("Delete"),
				primary_action: (values) => {
					frappe.confirm(__("This will remove this employee entirely from the selected device(s). Continue?"), () => {
						frappe.call({
							method: "delete_user",
							doc: frm.doc,
							args: { devices: values.devices },
							freeze: true,
							freeze_message: __("Queuing Delete User..."),
							callback: () => {
								d.hide();
								frm.reload_doc();
							},
						});
					});
				},
			});
			d.show();
		}, __("Commands"));

		// --- Get User Photo ---
		frm.add_custom_button(__("Get User Photo"), () => {
			const d = new frappe.ui.Dialog({
				title: __("Get User Photo"),
				fields: [device_select_field(frm)],
				primary_action_label: __("Get"),
				primary_action: (values) => {
					frappe.call({
						method: "get_user_photo",
						doc: frm.doc,
						args: values,
						freeze: true,
						freeze_message: __("Queuing Get User Photo command..."),
						callback: () => {
							d.hide();
							frm.reload_doc();
						},
					});
				},
			});
			d.show();
		}, __("Commands"));

		// --- Set User Photo ---
		frm.add_custom_button(__("Set User Photo"), () => {
			if (!frm.doc.set_user_photo_data) {
				frappe.msgprint(__("No photo stored yet — upload one in the Photo tab first, or use Get User Photo."));
				return;
			}
			const d = new frappe.ui.Dialog({
				title: __("Set User Photo"),
				fields: [device_select_field(frm)],
				primary_action_label: __("Send"),
				primary_action: (values) => {
					frappe.call({
						method: "set_user_photo",
						doc: frm.doc,
						args: values,
						freeze: true,
						freeze_message: __("Queuing Set User Photo command..."),
						callback: () => {
							d.hide();
							frm.reload_doc();
						},
					});
				},
			});
			d.show();
		}, __("Commands"));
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
					frm.save().then(() => {
						frappe.show_alert({ message: __("Photo converted to base64 and saved."), indicator: "green" });
					});
				};
				reader.readAsDataURL(blob);
			})
			.catch(() => {
				frappe.msgprint(__(
					"Could not auto-convert the uploaded file to base64 (this can happen depending on browser/file access restrictions). " +
					"You can paste base64 data directly into 'Photo Data' below instead, or try re-attaching the file."
				));
			});
	},
});
