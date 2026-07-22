# Copyright (c) 2026, COSEC Attendance and contributors
# For license information, please see license.txt
"""
Device online/offline monitoring.

COSEC devices communicate via login -> repeated poll (every poll-interval
seconds), and report themselves offline to the *server's* understanding
only implicitly: if a device stops polling, the server has no way to know
except noticing the polls stopped arriving. The device's own poll-count
field ("consecutive missed polls before marking offline") describes how
*the device* would decide a *server* is unreachable — the same idea
applies in reverse for us to decide a *device* has gone quiet.

This module is called on a schedule (see hooks.py's scheduler_events) and
flips any COSEC Device from Online to Offline if it hasn't been seen
(login or poll) within poll_interval * poll_count * a safety buffer.
"""
import frappe

OFFLINE_SAFETY_BUFFER = 3  # multiply the expected heartbeat window to absorb network jitter


def mark_stale_devices_offline():
	devices = frappe.get_all(
		"COSEC Device",
		filters={"status": "Online"},
		fields=["name", "poll_interval", "poll_count", "last_seen"],
	)
	if not devices:
		return

	now = frappe.utils.now_datetime()
	changed = 0
	for device in devices:
		if not device.last_seen:
			continue
		interval = device.poll_interval or 5
		count = device.poll_count or 3
		threshold_seconds = interval * count * OFFLINE_SAFETY_BUFFER

		last_seen_dt = frappe.utils.get_datetime(device.last_seen)
		elapsed = (now - last_seen_dt).total_seconds()
		if elapsed > threshold_seconds:
			frappe.db.set_value("COSEC Device", device.name, "status", "Offline", update_modified=False)
			changed += 1

	if changed:
		frappe.db.commit()
