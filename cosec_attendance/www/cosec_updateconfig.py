# Copyright (c) 2026, COSEC Attendance and contributors
# For license information, please see license.txt
"""
Website-route version of the updateconfig endpoint, for devices that build URLs
as real slash-separated paths (<directory>/updateconfig) rather than calling
/api/method/cosec_attendance.api.push_api.updateconfig directly. See hooks.py's
website_route_rules for how this gets aliased to /cosec-push/updateconfig.
"""
import frappe

from cosec_attendance.api.push_api import updateconfig as _updateconfig_handler

no_cache = 1


def get_context(context):
	response = _updateconfig_handler()
	try:
		frappe.local.response["type"] = "text"
	except Exception:
		pass
	return response
