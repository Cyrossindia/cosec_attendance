// Copyright (c) 2026, COSEC Attendance and contributors
// For license information, please see license.txt
//
// Bulk multi-employee x multi-device actions from the COSEC Employee list
// view, grouped under their own "Device Command" dropdown (kept separate
// from Frappe's built-in "Actions" menu). Reuses the exact same
// per-employee whitelisted methods the form view already calls --
// nothing new on the server for those, just looped here across every
// selected employee (and, for per-device actions, every selected device
// too). "Assign Device" is the one genuinely new action (adds a
// Devices-tab row to each selected employee) -- see assign_devices() on
// COSEC Employee.
//
// Enroll Credential is deliberately NOT included here -- physically
// enrolling a credential can only happen for one person at one device at
// a time, so a bulk "enroll everyone selected" action isn't practical or
// meaningful; use the per-employee Enroll Credential button on the form
// view instead.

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

		// Runs `method` with `args` on every doc in `names`, GENUINELY one
		// at a time (sequential recursion, waiting for each call to finish
		// before starting the next) -- firing them all in parallel (the
		// previous version's actual behavior, despite what its own comment
		// claimed) caused a real database deadlock when multiple employees
		// were being assigned overlapping devices simultaneously.
		function run_bulk(names, method, args, label, on_all_complete) {
			let succeeded = 0;
			const errors = [];

			frappe.dom.freeze(__("Running {0} on {1} employee(s)...", [label, names.length]));

			function run_next(index) {
				if (index >= names.length) {
					frappe.dom.unfreeze();
					let msg = `${label}: completed for ${succeeded} of ${names.length} employee(s).`;
					if (errors.length) {
						msg += `<br><br><b>Failed:</b><br>` + errors.join("<br>");
					}
					frappe.msgprint(msg, label);
					listview.refresh();
					if (on_all_complete) on_all_complete();
					return;
				}

				const name = names[index];
				frappe.call({
					method: method,
					doc: { doctype: "COSEC Employee", name: name },
					args: args || {},
					callback: () => {
						succeeded += 1;
					},
					error: () => {
						errors.push(name);
					},
					always: () => {
						run_next(index + 1);
					},
				});
			}

			run_next(0);
		}

		// Runs `run_bulk` once per device, strictly one device at a time
		// (waiting for ALL employees on one device to finish before moving
		// to the next device) -- avoids firing multiple devices' worth of
		// bulk operations concurrently, which caused a real database
		// deadlock when devices/employees overlapped.
		function run_bulk_for_each_device(devices, names, method, args_for_device, label_for_device) {
			function run_device(index) {
				if (index >= devices.length) return;
				const device = devices[index];
				run_bulk(names, method, args_for_device(device), label_for_device(device), () => {
					run_device(index + 1);
				});
			}
			run_device(0);
		}

		// All buttons below use add_inner_button(label, action, group) --
		// the same mechanism the form view's "Commands" group uses -- which
		// creates its own standalone dropdown, kept separate from Frappe's
		// built-in checkbox-triggered "Actions" menu.
		const GROUP = "Device Command";

		listview.page.add_inner_button(__("Assign Device(s)"), () => {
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
		}, GROUP);

		listview.page.add_inner_button(__("Push to Device (User Configuration)"), () => {
			const names = get_selected_names();
			if (!names) return;
			frappe.confirm(
				__("This pushes each selected employee's User Configuration to ALL of their own assigned devices. Continue?"),
				() => run_bulk(names, "push_user_to_all_devices", {}, "Push to Device")
			);
		}, GROUP);

		listview.page.add_inner_button(__("Get Credential"), () => {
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
					run_bulk_for_each_device(
						values.devices, names, "get_credential",
						(device) => ({ device, cred_type: values.cred_type }),
						(device) => `Get Credential (${device})`
					);
				},
			});
			d.show();
		}, GROUP);

		listview.page.add_inner_button(__("Set Credential"), () => {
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
					run_bulk_for_each_device(
						values.devices, names, "set_credential",
						(device) => ({ device, cred_type: values.cred_type }),
						(device) => `Set Credential (${device})`
					);
				},
			});
			d.show();
		}, GROUP);

		listview.page.add_inner_button(__("Delete Credential"), () => {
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
						run_bulk_for_each_device(
							values.devices, names, "delete_credential",
							(device) => ({ device, cred_type: values.cred_type }),
							(device) => `Delete Credential (${device})`
						);
					});
				},
			});
			d.show();
		}, GROUP);

		listview.page.add_inner_button(__("Get User Photo"), () => {
			const names = get_selected_names();
			if (!names) return;
			const d = new frappe.ui.Dialog({
				title: __("Get User Photo (bulk)"),
				fields: [device_multiselect_field()],
				primary_action_label: __("Get"),
				primary_action: (values) => {
					d.hide();
					run_bulk_for_each_device(
						values.devices, names, "get_user_photo",
						(device) => ({ device }),
						(device) => `Get User Photo (${device})`
					);
				},
			});
			d.show();
		}, GROUP);

		listview.page.add_inner_button(__("Set User Photo"), () => {
			const names = get_selected_names();
			if (!names) return;
			const d = new frappe.ui.Dialog({
				title: __("Set User Photo (bulk)"),
				fields: [device_multiselect_field()],
				primary_action_label: __("Send"),
				primary_action: (values) => {
					d.hide();
					run_bulk_for_each_device(
						values.devices, names, "set_user_photo",
						(device) => ({ device }),
						(device) => `Set User Photo (${device})`
					);
				},
			});
			d.show();
		}, GROUP);

		listview.page.add_inner_button(__("Delete User"), () => {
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
		}, GROUP);
	},
};