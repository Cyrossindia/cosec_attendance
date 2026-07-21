# Copyright (c) 2026, COSEC Attendance and contributors
# For license information, please see license.txt
"""
Website-route version of the login endpoint, for devices that build URLs
as real slash-separated paths (<directory>/login) rather than calling
/api/method/cosec_attendance.api.push_api.login directly. See hooks.py's
website_route_rules for how this gets aliased to /cosec-push/login.
"""
import frappe

from cosec_attendance.api.push_api import login as _login_handler

no_cache = 1


def get_context(context):
	response = _login_handler()
	try:
		frappe.local.response["type"] = "text"
	except Exception:
		pass
	return response
