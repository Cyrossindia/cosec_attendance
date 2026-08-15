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


def _sync_employee_to_cosec(erpnext_employee_name, cosec_employee_name):
	"""Shared core: pushes Employee's current field values into one
	specific linked COSEC Employee record, then pushes the updated User
	Configuration out to every device that employee is assigned to. Used
	by both on_update and on_rename -- the only difference between them
	is HOW the linked COSEC Employee record gets found in the first
	place (see callers below)."""
	doc = frappe.get_doc("Employee", erpnext_employee_name)
	first_name = (doc.first_name or doc.employee_name or "")[:15]
	updates = {
		"erpnext_employee_id": doc.name,
		"employee_id": doc.name,
		"employee_name": first_name,  # "COSEC Reference Name" -- first name only, 15-char device display limit
		"full_employee_name": doc.employee_name,  # "HR Employee Name" -- full name, reference only
		"cosec_user_id": doc.name,
	}
	if doc.meta.has_field("attendance_device_id"):
		updates["cosec_ref_user_id"] = doc.attendance_device_id

	# Rename the COSEC Employee record itself FIRST, before setting any
	# field values -- doing it in the other order (values first, then
	# rename) risked the rename process not reliably carrying forward
	# changes just made on the old name. Renaming first, then setting
	# field values on the confirmed-new name, is the safer order.
	if doc.name != cosec_employee_name:
		try:
			frappe.rename_doc("COSEC Employee", cosec_employee_name, doc.name, force=True)
			cosec_employee_name = doc.name
		except Exception:
			frappe.log_error(
				frappe.get_traceback(),
				f"Failed to rename COSEC Employee {cosec_employee_name} to match new Employee ID {doc.name}",
			)

	frappe.db.set_value("COSEC Employee", cosec_employee_name, updates, update_modified=False)
	frappe.db.commit()

	# Push the update out to every assigned device, same as clicking the
	# "Push to Device" button manually.
	from cosec_attendance.device_provisioning import push_user_to_all_devices

	employee_doc = frappe.get_doc("COSEC Employee", cosec_employee_name)
	if not employee_doc.device_assignments:
		return
	try:
		push_user_to_all_devices(employee_doc)
	except Exception:
		frappe.log_error(
			frappe.get_traceback(),
			f"Failed to auto-push updated User Configuration for {cosec_employee_name} after HR Employee update",
		)


def _already_processed_this_request(erpnext_employee_name) -> bool:
	"""Guard against double-execution: renaming an Employee's own ID
	together with editing another field in the same save fires BOTH
	on_rename and on_update for that one action. Running the full sync
	(and especially the device push, which ends with its own .save())
	twice in quick succession within the same request risked a save
	conflict -- track by name so a genuine later update (a different
	request) still works normally, only this same-request double-fire is
	skipped."""
	processed = frappe.flags.setdefault("cosec_employee_update_processed", set())
	if erpnext_employee_name in processed:
		return True
	processed.add(erpnext_employee_name)
	return False


def before_rename(doc, method, old_name, new_name, merge=False):
	"""Sets a short-lived flag the moment a rename is initiated -- before
	Frappe queues/processes it. Confirmed reliable via direct traceback
	evidence (unlike on_rename, which never fired at all for a queued/
	background rename on this Frappe version). on_employee_update
	consumes this flag below, since on_update IS reliably firing --
	piggybacking the rename-sync onto an event we know works, rather
	than depending on on_rename."""
	if merge:
		return
	frappe.cache().set_value(f"cosec_pending_rename:{new_name}", old_name, expires_in_sec=300)


def on_employee_update(doc, method=None):
	"""Real-time propagation: whenever a core Employee record is saved
	(including the very first save, i.e. when it's newly created --
	on_update fires for both), push its First Name / Full Name / ID /
	Attendance Device ID out to the linked COSEC Employee record --
	creating one automatically if none exists yet. Registered via
	doc_events in hooks.py (Employee belongs to hr/hrms, not this app, so
	this is how we react to it without touching hr's own code at all).

	Also consumes the "pending rename" flag set by before_rename, if
	present -- see before_rename's docstring for why this piggybacks
	rename-handling onto on_update instead of relying on on_rename.

	NOTE: "COSEC Ref User ID" is fetched from Employee's own
	attendance_device_id field (standard ERPNext/HRMS field, labelled
	"Attendance Device ID (Biometric/RF tag ID)" in the UI) -- if your
	Employee doctype doesn't have this exact fieldname (e.g. a heavily
	customized HR setup), this silently does nothing for that one field
	rather than erroring.
	"""
	if _already_processed_this_request(doc.name):
		return

	old_name = frappe.cache().get_value(f"cosec_pending_rename:{doc.name}")
	if old_name:
		frappe.cache().delete_value(f"cosec_pending_rename:{doc.name}")

	linked_names = frappe.get_all("COSEC Employee", filters={"erpnext_employee_id": doc.name}, pluck="name")
	if not linked_names and old_name:
		# Rename just happened and the Link-field cascade to COSEC
		# Employee.erpnext_employee_id may not have completed yet --
		# fall back to searching under the OLD name.
		linked_names = frappe.get_all("COSEC Employee", filters={"erpnext_employee_id": old_name}, pluck="name")

	if linked_names:
		for cosec_employee_name in linked_names:
			_sync_employee_to_cosec(doc.name, cosec_employee_name)
	else:
		# No COSEC Employee linked to this Employee yet -- create one
		# automatically, rather than requiring it to be added by hand
		# every time a new employee joins. No devices to push to yet.
		first_name = (doc.first_name or doc.employee_name or "")[:15]
		new_doc = frappe.new_doc("COSEC Employee")
		new_doc.employee_id = doc.name  # autoname source (field:employee_id)
		new_doc.erpnext_employee_id = doc.name
		new_doc.employee_name = first_name
		new_doc.full_employee_name = doc.employee_name
		new_doc.cosec_user_id = doc.name
		if doc.meta.has_field("attendance_device_id"):
			new_doc.cosec_ref_user_id = doc.attendance_device_id
		new_doc.insert(ignore_permissions=True)
		frappe.db.commit()


def on_employee_rename(doc, old_name, new_name, merge=False):
	"""Handles the specific case of an Employee's own ID being renamed --
	a genuinely different Frappe event from on_update, with a different
	signature (old_name/new_name, not a generic "method" string).

	IMPORTANT: looks up the linked COSEC Employee using the OLD name,
	not the new one. Frappe's rename cascades Link-field updates across
	other doctypes (including COSEC Employee.erpnext_employee_id) as
	part of the same rename operation, but the exact timing relative to
	this hook isn't guaranteed -- searching by old_name first is reliable
	regardless of whether that cascade has already completed by the time
	this runs. Falls back to searching by new_name only if nothing is
	found under the old name (defensive, shouldn't normally be needed).
	"""
	frappe.log_error(
		f"on_employee_rename FIRED: old_name={old_name!r}, new_name={new_name!r}, merge={merge}",
		"COSEC Rename Diagnostic",
	)

	if merge:
		return  # a merge is a different operation entirely; don't auto-sync/push for it

	if _already_processed_this_request(new_name):
		return

	linked_names = frappe.get_all("COSEC Employee", filters={"erpnext_employee_id": old_name}, pluck="name")
	if not linked_names:
		linked_names = frappe.get_all("COSEC Employee", filters={"erpnext_employee_id": new_name}, pluck="name")

	frappe.log_error(
		f"on_employee_rename lookup result: linked_names={linked_names!r}",
		"COSEC Rename Diagnostic",
	)

	for cosec_employee_name in linked_names:
		_sync_employee_to_cosec(new_name, cosec_employee_name)