# Copyright (c) 2026, COSEC Attendance and contributors
# For license information, please see license.txt
"""
Website-route version of the updatecmd endpoint, for devices that build URLs
as real slash-separated paths (<directory>/updatecmd) rather than calling
/api/method/cosec_attendance.api.push_api.updatecmd directly. See hooks.py's
website_route_rules for how this gets aliased to /cosec-push/updatecmd.
"""
import frappe

from cosec_attendance.api.push_api import updatecmd as _updatecmd_handler

no_cache = 1


def get_context(context):
	response = _updatecmd_handler()
	try:
		frappe.local.response["type"] = "text"
	except Exception:
		pass
	return response
