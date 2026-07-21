# Copyright (c) 2026, COSEC Attendance and contributors
# For license information, please see license.txt
"""
Website-route version of the setevent endpoint, for devices that build URLs
as real slash-separated paths (<directory>/setevent) rather than calling
/api/method/cosec_attendance.api.push_api.setevent directly. See hooks.py's
website_route_rules for how this gets aliased to /cosec-push/setevent.
"""
import frappe

from cosec_attendance.api.push_api import setevent as _setevent_handler

no_cache = 1


def get_context(context):
	response = _setevent_handler()
	try:
		frappe.local.response["type"] = "text"
	except Exception:
		pass
	return response
