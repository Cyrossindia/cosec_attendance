# Copyright (c) 2026, COSEC Attendance and contributors
# For license information, please see license.txt
"""
Device Status Dashboard — every COSEC Device, its Status, Last Seen, how
long it's been (in plain language), and a simple health indicator, so you
can see every device's state in one screen instead of opening each record.

"Health" here just reflects whether last_seen is inside or outside the
device's own expected poll window (poll_interval * poll_count) — the same
threshold device_monitor.py's scheduled job uses to decide Offline. A
device can show Online but Stale for a few minutes between missing its
window and the next scheduled offline-check run (every 5 min); that gap
is expected, not a bug.
"""
import frappe
from frappe.utils import get_datetime, now_datetime


def execute(filters=None):
	columns = [
		{"label": "Serial No", "fieldname": "serial_no", "fieldtype": "Link", "options": "COSEC Device", "width": 160},
		{"label": "Device Name", "fieldname": "device_name", "fieldtype": "Data", "width": 160},
		{"label": "Device Type", "fieldname": "device_type", "fieldtype": "Data", "width": 160},
		{"label": "Status", "fieldname": "status", "fieldtype": "Data", "width": 90},
		{"label": "Last Seen", "fieldname": "last_seen", "fieldtype": "Datetime", "width": 160},
		{"label": "Time Since Last Seen", "fieldname": "since_last_seen", "fieldtype": "Data", "width": 150},
		{"label": "Health", "fieldname": "health", "fieldtype": "HTML", "width": 100},
	]

	rows = []
	now = now_datetime()
	devices = frappe.get_all(
		"COSEC Device",
		fields=["name as serial_no", "device_name", "device_type", "status", "last_seen", "poll_interval", "poll_count"],
	)

	for device in devices:
		if device.last_seen:
			elapsed_seconds = (now - get_datetime(device.last_seen)).total_seconds()
			since_last_seen = frappe.utils.pretty_date(get_datetime(device.last_seen))
		else:
			elapsed_seconds = None
			since_last_seen = "Never contacted"

		interval = device.poll_interval or 5
		count = device.poll_count or 3
		expected_window = interval * count

		if elapsed_seconds is None:
			health = '<span style="color:#8d99a6">— No data —</span>'
		elif device.status == "Offline":
			health = '<span style="color:#dc2626">● Offline</span>'
		elif elapsed_seconds > expected_window:
			health = '<span style="color:#d97706">● Stale (missed expected poll)</span>'
		else:
			health = '<span style="color:#059669">● Healthy</span>'

		rows.append({
			"serial_no": device.serial_no,
			"device_name": device.device_name,
			"device_type": device.device_type,
			"status": device.status,
			"last_seen": device.last_seen,
			"since_last_seen": since_last_seen,
			"health": health,
		})

	# Worst-health-first: Offline, then Stale, then Healthy/No data
	health_order = {"Offline": 0, "Stale": 1}
	rows.sort(key=lambda r: 0 if r["status"] == "Offline" else (1 if "Stale" in r["health"] else 2))

	return columns, rows
