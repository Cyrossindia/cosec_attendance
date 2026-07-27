# Copyright (c) 2026, COSEC Attendance and contributors
# For license information, please see license.txt
"""
Real-time punch logging into Frappe HR's core "Employee Checkin" doctype.

TEMPORARY DIAGNOSTIC VERSION: logs exactly which checkpoint causes an
early return, via frappe.log_error (visible in Error Log even though
these aren't real exceptions) -- since a punch is being captured
correctly in COSEC Raw Checkin but "Synced to HR Employee Checkin" stays
unchecked with NO error log at all, something here is returning early
silently and we need to see exactly where.
"""
import frappe


def _hr_checkin_available() -> bool:
	return bool(frappe.db.exists("DocType", "Employee Checkin"))


def sync_checkin_to_hr(cosec_employee_name: str, event_datetime, log_type: str, device_serial: str):
	if not log_type:
		frappe.log_error("COSEC HR sync: stopped -- log_type was falsy", "COSEC HR Sync Diagnostic")
		return
	if not _hr_checkin_available():
		frappe.log_error("COSEC HR sync: stopped -- Employee Checkin doctype not found", "COSEC HR Sync Diagnostic")
		return

	employee = frappe.get_doc("COSEC Employee", cosec_employee_name)
	if not employee.get("sync_attendance_to_hr", 1):
		frappe.log_error(f"COSEC HR sync: stopped -- sync_attendance_to_hr is off for {cosec_employee_name}", "COSEC HR Sync Diagnostic")
		return
	if not employee.erpnext_employee_id:
		frappe.log_error(f"COSEC HR sync: stopped -- erpnext_employee_id blank for {cosec_employee_name}", "COSEC HR Sync Diagnostic")
		return
	if not frappe.db.exists("Employee", employee.erpnext_employee_id):
		frappe.log_error(
			f"COSEC HR sync: stopped -- Employee {employee.erpnext_employee_id!r} (from {cosec_employee_name}) does not exist as a real Employee record",
			"COSEC HR Sync Diagnostic",
		)
		return

	existing = frappe.db.exists(
		"Employee Checkin",
		{
			"employee": employee.erpnext_employee_id,
			"time": event_datetime,
			"log_type": log_type,
		},
	)
	if existing:
		frappe.log_error(
			f"COSEC HR sync: stopped -- an Employee Checkin already exists ({existing}) matching employee={employee.erpnext_employee_id}, time={event_datetime}, log_type={log_type}",
			"COSEC HR Sync Diagnostic",
		)
		return

	try:
		checkin = frappe.new_doc("Employee Checkin")
		checkin.employee = employee.erpnext_employee_id
		checkin.log_type = log_type
		checkin.time = event_datetime
		if checkin.meta.has_field("device_id"):
			checkin.device_id = device_serial
		checkin.insert(ignore_permissions=True)
		frappe.db.commit()
		frappe.log_error(f"COSEC HR sync: SUCCESS -- created {checkin.name}", "COSEC HR Sync Diagnostic")
		return checkin.name
	except Exception:
		frappe.log_error(frappe.get_traceback(), "COSEC HR Sync Diagnostic - INSERT FAILED")
		return
