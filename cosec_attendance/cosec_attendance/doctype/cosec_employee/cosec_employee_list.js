// Copyright (c) 2026, COSEC Attendance and contributors
// For license information, please see license.txt
//
// Bulk multi-employee x multi-device actions from the COSEC Employee list
// view. Reuses the exact same per-employee whitelisted methods the form
// view already calls (push_user_to_all_devices, enroll_credential,
// get_credential, set_credential, delete_credential, delete_all_credentials,
// get_credential_count, delete_user, get_user_photo, set_user_photo) --
// nothing new on the server for those, just looped here across every
// selected employee (and, for per-device actions, every selected device
// too). "Assign Device" is the one genuinely new action (adds a Devices-tab
// row to each selected employee) -- see assign_devices() on COSEC Employee.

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

frappe.listview_settings["COSEC Employee"] = {
	onload(listview) {
		function get_selected_names() {
			const names = listview.get_checked_items(true);
			if (!names.length) {
				frappe.msgprint(__("Select at least one employee first (checkboxes on the left)."));
				return null;
			}
			return names;
		}

		function device_multiselect_field(label = "Device(s)") {
			return {
				fieldname: "devices",
				fieldtype: "MultiSelectList",
				label: label,
				reqd: 1,
				get_data: function (txt) {
					return frappe.db.get_link_options("COSEC Device", txt);
				},
			};
		}

		// Runs `method` with `args` on every doc in `names`, one at a time,
		// via frappe.call({method: "run_doc_method", ...}) so we can call
		// existing whitelisted Document methods without duplicating their
		// logic here. Shows a single summary message at the end.
		function run_bulk(names, method, args, label) {
			let succeeded = 0;
			const errors = [];
			let remaining = names.length;

			frappe.dom.freeze(__("Running {0} on {1} employee(s)...", [label, names.length]));

			names.forEach((name) => {
				frappe.call({
					method: "frappe.client.run_doc_method",
					args: { dt: "COSEC Employee", dn: name, method: method, args: args || {} },
					callback: () => {
						succeeded += 1;
					},
					error: () => {
						errors.push(name);
					},
					always: () => {
						remaining -= 1;
						if (remaining === 0) {
							frappe.dom.unfreeze();
							let msg = `${label}: completed for ${succeeded} of ${names.length} employee(s).`;
							if (errors.length) {
								msg += `<br><br><b>Failed:</b><br>` + errors.join("<br>");
							}
							frappe.msgprint(msg, label);
							listview.refresh();
						}
					},
				});
			});
		}

		listview.page.add_actions_menu_item(__("Assign Device(s)"), () => {
			const names = get_selected_names();
			if (!names) return;
			const d = new frappe.ui.Dialog({
				title: __("Assign Device(s) to Selected Employees"),
				fields: [device_multiselect_field()],
				primary_action_label: __("Assign"),
				primary_action: (values) => {
					d.hide();
					run_bulk(names, "assign_devices", { devices: values.devices }, "Assign Device(s)");
				},
			});
			d.show();
		}, true);

		listview.page.add_actions_menu_item(__("Push to Device (User Configuration)"), () => {
			const names = get_selected_names();
			if (!names) return;
			frappe.confirm(
				__("This pushes each selected employee's User Configuration to ALL of their own assigned devices. Continue?"),
				() => run_bulk(names, "push_user_to_all_devices", {}, "Push to Device")
			);
		}, true);

		listview.page.add_actions_menu_item(__("Enroll Credential"), () => {
			const names = get_selected_names();
			if (!names) return;
			const d = new frappe.ui.Dialog({
				title: __("Enroll Credential (bulk)"),
				fields: [
					device_multiselect_field("Device(s) to enroll on"),
					{ fieldname: "cred_type", fieldtype: "Select", label: "Credential Type", options: ENROLL_CRED_TYPES.map((c) => c.value), reqd: 1 },
					{ fieldname: "count", fieldtype: "Int", label: "Number of Credentials", default: 1 },
				],
				primary_action_label: __("Enroll"),
				primary_action: (values) => {
					d.hide();
					values.devices.forEach((device) => {
						run_bulk(names, "enroll_credential", { device, cred_type: values.cred_type, count: values.count }, `Enroll Credential (${device})`);
					});
				},
			});
			d.show();
		}, true);

		listview.page.add_actions_menu_item(__("Get Credential"), () => {
			const names = get_selected_names();
			if (!names) return;
			const d = new frappe.ui.Dialog({
				title: __("Get Credential (bulk)"),
				fields: [
					device_multiselect_field(),
					{ fieldname: "cred_type", fieldtype: "Select", label: "Credential Type", options: SIMPLE_CRED_TYPES.map((c) => c.value), reqd: 1 },
				],
				primary_action_label: __("Get"),
				primary_action: (values) => {
					d.hide();
					values.devices.forEach((device) => {
						run_bulk(names, "get_credential", { device, cred_type: values.cred_type }, `Get Credential (${device})`);
					});
				},
			});
			d.show();
		}, true);

		listview.page.add_actions_menu_item(__("Set Credential"), () => {
			const names = get_selected_names();
			if (!names) return;
			const d = new frappe.ui.Dialog({
				title: __("Set Credential (bulk)"),
				fields: [
					device_multiselect_field(),
					{ fieldname: "cred_type", fieldtype: "Select", label: "Credential Type", options: SIMPLE_CRED_TYPES.map((c) => c.value), reqd: 1 },
				],
				primary_action_label: __("Send"),
				primary_action: (values) => {
					d.hide();
					values.devices.forEach((device) => {
						run_bulk(names, "set_credential", { device, cred_type: values.cred_type }, `Set Credential (${device})`);
					});
				},
			});
			d.show();
		}, true);

		listview.page.add_actions_menu_item(__("Delete Credential"), () => {
			const names = get_selected_names();
			if (!names) return;
			const d = new frappe.ui.Dialog({
				title: __("Delete Credential (bulk)"),
				fields: [
					device_multiselect_field(),
					{ fieldname: "cred_type", fieldtype: "Select", label: "Credential Type", options: SIMPLE_CRED_TYPES.map((c) => c.value), reqd: 1 },
				],
				primary_action_label: __("Delete"),
				primary_action: (values) => {
					d.hide();
					frappe.confirm(__("This deletes the selected credential type for every selected employee, on every selected device. Continue?"), () => {
						values.devices.forEach((device) => {
							run_bulk(names, "delete_credential", { device, cred_type: values.cred_type }, `Delete Credential (${device})`);
						});
					});
				},
			});
			d.show();
		}, true);

		listview.page.add_actions_menu_item(__("Get User Photo"), () => {
			const names = get_selected_names();
			if (!names) return;
			const d = new frappe.ui.Dialog({
				title: __("Get User Photo (bulk)"),
				fields: [device_multiselect_field()],
				primary_action_label: __("Get"),
				primary_action: (values) => {
					d.hide();
					values.devices.forEach((device) => {
						run_bulk(names, "get_user_photo", { device }, `Get User Photo (${device})`);
					});
				},
			});
			d.show();
		}, true);

		listview.page.add_actions_menu_item(__("Set User Photo"), () => {
			const names = get_selected_names();
			if (!names) return;
			const d = new frappe.ui.Dialog({
				title: __("Set User Photo (bulk)"),
				fields: [device_multiselect_field()],
				primary_action_label: __("Send"),
				primary_action: (values) => {
					d.hide();
					values.devices.forEach((device) => {
						run_bulk(names, "set_user_photo", { device }, `Set User Photo (${device})`);
					});
				},
			});
			d.show();
		}, true);

		listview.page.add_actions_menu_item(__("Delete User"), () => {
			const names = get_selected_names();
			if (!names) return;
			const d = new frappe.ui.Dialog({
				title: __("Delete User (bulk)"),
				fields: [device_multiselect_field("Device(s) to remove from")],
				primary_action_label: __("Delete"),
				primary_action: (values) => {
					d.hide();
					frappe.confirm(__("This removes every selected employee entirely from every selected device. Continue?"), () => {
						run_bulk(names, "delete_user", { devices: values.devices }, "Delete User");
					});
				},
			});
			d.show();
		}, true);
	},
};
