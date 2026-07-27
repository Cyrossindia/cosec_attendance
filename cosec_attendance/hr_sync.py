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