# Copyright (c) 2026, COSEC Attendance and contributors
# For license information, please see license.txt
"""
Website-route version of the poll endpoint, for devices that build URLs
as real slash-separated paths (<directory>/poll) rather than calling
/api/method/cosec_attendance.api.push_api.poll directly. See hooks.py's
website_route_rules for how this gets aliased to /cosec-push/poll.
"""
import frappe

from cosec_attendance.api.push_api import poll as _poll_handler

no_cache = 1


def get_context(context):
	response = _poll_handler()
	try:
		frappe.local.response["type"] = "text"
	except Exception:
		pass
	return response
