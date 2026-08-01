# Copyright (c) 2026, COSEC Attendance and contributors
# For license information, please see license.txt
"""
Scheduled safety net for real punches: periodically scans every genuine
"101 - User Allowed" COSEC Device Event and repairs any that are missing
their corresponding COSEC Raw Checkin / Employee Checkin record.

Why this exists: a real punch's downstream processing (Raw Checkin
creation, then HR sync) happens as a follow-on step after the Device
Event is already safely committed. If that follow-on step ever fails for
any reason (a bug, a signature mismatch between files, a transient
error, hr/hrms briefly unavailable, etc.) -- the Device Event still
exists (nothing is ever lost at that level), but the more specific
Raw Checkin / Employee Checkin records could silently never get created.
This job catches and repairs exactly that gap automatically, on a
schedule, rather than requiring someone to notice and run a manual
backfill script every time.

Safe to run repeatedly and frequently: every event it processes is
checked against COSEC Raw Checkin's own source_device_event link first,
so already-processed events are always skipped, never duplicated.
"""
import frappe


def backfill_missing_raw_checkins():
	device_events = frappe.get_all(
		"COSEC Device Event",
		filters={"evt_id": "101 - User Allowed (Access)", "employee": ["is", "set"], "log_type": ["is", "set"]},
		fields=["name", "device", "seq_no", "employee", "event_datetime", "log_type", "special_function_code"],
		limit_page_length=0,
	)

	repaired = 0
	for ev in device_events:
		if frappe.db.exists("COSEC Raw Checkin", {"source_device_event": ev.name}):
			continue

		try:
			checkin = frappe.new_doc("COSEC Raw Checkin")
			checkin.employee = ev.employee
			checkin.device = ev.device
			checkin.event_datetime = ev.event_datetime
			checkin.log_type = ev.log_type
			checkin.seq_no = ev.seq_no
			checkin.special_function_code = ev.special_function_code
			checkin.source_device_event = ev.name
			checkin.insert(ignore_permissions=True)

			from cosec_attendance.hr_sync import sync_checkin_to_hr
			hr_checkin_name = sync_checkin_to_hr(ev.employee, ev.event_datetime, ev.log_type, ev.device)
			if hr_checkin_name:
				checkin.db_set("synced_to_hr", 1, update_modified=False)

			repaired += 1
		except Exception:
			frappe.log_error(frappe.get_traceback(), f"Failed to backfill Raw Checkin for COSEC Device Event {ev.name}")

	if repaired:
		frappe.db.commit()
		frappe.log_error(
			f"Automatically repaired {repaired} punch event(s) missing their Raw Checkin/Employee Checkin record.",
			"COSEC Raw Checkin Auto-Backfill",
		)