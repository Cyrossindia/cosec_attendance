# Copyright (c) 2026, COSEC Attendance and contributors
# For license information, please see license.txt
"""
Real-time punch logging into Frappe HR's core "Employee Checkin" doctype.

Optional sync of real-time punches into Frappe HR's "Employee Checkin"
doctype, if the hr/hrms app happens to be installed on this site.

This app remains fully independent of hr -- this module is the ONE place
that ever touches an hr doctype, and it does so defensively: it checks
Employee Checkin actually exists before doing anything, so this app keeps
working correctly on a site where hr/hrms is never installed at all.
"""
import frappe


def _hr_checkin_available() -> bool:
	return bool(frappe.db.exists("DocType", "Employee Checkin"))


def sync_checkin_to_hr(cosec_employee_name: str, event_datetime, log_type: str, device_serial: str):
	"""Creates an Employee Checkin record in HR, if hr/hrms is installed and
	this COSEC Employee is linked to a real core Employee record. Silently
	does nothing otherwise -- this is best-effort enrichment, not a
	required step, and should never block or break punch logging itself.
	"""
	if not log_type:
		return
	if not _hr_checkin_available():
		return

	employee = frappe.get_doc("COSEC Employee", cosec_employee_name)
	if not employee.get("sync_attendance_to_hr", 1):
		return
	if not employee.erpnext_employee_id:
		return
	if not frappe.db.exists("Employee", employee.erpnext_employee_id):
		return

	# Avoid duplicate Employee Checkin rows if this punch was already synced
	# (e.g. a retried setevent call that got past de-dup for some reason).
	existing = frappe.db.exists(
		"Employee Checkin",
		{
			"employee": employee.erpnext_employee_id,
			"time": event_datetime,
			"log_type": log_type,
		},
	)
	if existing:
		return

	checkin = frappe.new_doc("Employee Checkin")
	checkin.employee = employee.erpnext_employee_id
	checkin.log_type = log_type
	checkin.time = event_datetime
	if checkin.meta.has_field("device_id"):
		checkin.device_id = device_serial
	checkin.insert(ignore_permissions=True)
	frappe.db.commit()
	return checkin.name


def on_employee_update(doc, method=None, *args, **kwargs):
	"""Real-time propagation: whenever a core Employee record is saved
	(including the very first save, i.e. when it's newly created --
	on_update fires for both), push its First Name / Full Name / ID /
	Attendance Device ID out to the linked COSEC Employee record --
	creating one automatically if none exists yet. Registered via
	doc_events in hooks.py (Employee belongs to hr/hrms, not this app, so
	this is how we react to it without touching hr's own code at all).

	After updating an EXISTING linked COSEC Employee, this also pushes the
	updated User Configuration out to every device that employee is
	assigned to (the same action as clicking "Push to Device" on the form)
	-- so an HR-side name/ID change reaches the physical device
	automatically, with no manual re-push needed. Skipped for a
	newly-auto-created COSEC Employee, since it can't have any devices
	assigned yet at the moment of creation.

	NOTE: "COSEC Ref User ID" is fetched from Employee's own
	attendance_device_id field (standard ERPNext/HRMS field, labelled
	"Attendance Device ID (Biometric/RF tag ID)" in the UI) -- if your
	Employee doctype doesn't have this exact fieldname (e.g. a heavily
	customized HR setup), this silently does nothing for that one field
	rather than erroring.
	"""
	# Guard against double-execution: renaming an Employee's own ID
	# together with editing another field in the same save can cause
	# Frappe to fire BOTH on_rename and on_update for that one action.
	# Running the full sync (and especially the device push, which ends
	# with its own .save()) twice in quick succession within the same
	# request risked a save conflict -- track by current name (post-rename)
	# so a genuine second update later in a different request still works
	# normally, only this same-request double-fire is skipped.
	processed = frappe.flags.setdefault("cosec_employee_update_processed", set())
	if doc.name in processed:
		return
	processed.add(doc.name)

	first_name = (doc.first_name or doc.employee_name or "")[:15]
	updates = {
		"employee_name": first_name,  # "COSEC Reference Name" -- first name only, 15-char device display limit
		"full_employee_name": doc.employee_name,  # "HR Employee Name" -- full name, reference only
		"cosec_user_id": doc.name,
	}
	if doc.meta.has_field("attendance_device_id"):
		updates["cosec_ref_user_id"] = doc.attendance_device_id

	linked_names = frappe.get_all("COSEC Employee", filters={"erpnext_employee_id": doc.name}, pluck="name")

	if linked_names:
		for cosec_employee_name in linked_names:
			frappe.db.set_value("COSEC Employee", cosec_employee_name, updates, update_modified=False)
		frappe.db.commit()

		# Push the update out to every assigned device, same as clicking
		# the "Push to Device" button manually.
		from cosec_attendance.device_provisioning import push_user_to_all_devices

		for cosec_employee_name in linked_names:
			employee_doc = frappe.get_doc("COSEC Employee", cosec_employee_name)
			if not employee_doc.device_assignments:
				continue
			try:
				push_user_to_all_devices(employee_doc)
			except Exception:
				frappe.log_error(
					frappe.get_traceback(),
					f"Failed to auto-push updated User Configuration for {cosec_employee_name} after HR Employee update",
				)
	else:
		# No COSEC Employee linked to this Employee yet -- create one
		# automatically, rather than requiring it to be added by hand
		# every time a new employee joins. No devices to push to yet.
		new_doc = frappe.new_doc("COSEC Employee")
		new_doc.employee_id = doc.name  # autoname source (field:employee_id)
		new_doc.erpnext_employee_id = doc.name
		for fieldname, value in updates.items():
			new_doc.set(fieldname, value)
		new_doc.insert(ignore_permissions=True)
		frappe.db.commit()