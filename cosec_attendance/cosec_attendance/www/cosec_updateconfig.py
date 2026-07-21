# Copyright (c) 2026, COSEC Attendance and contributors
# For license information, please see license.txt
"""
Website-route version of the updateconfig endpoint, for devices that build URLs
as real slash-separated paths (<directory>/updateconfig) rather than calling
/api/method/cosec_attendance.api.push_api.updateconfig directly. See
_cosec_bridge.py and hooks.py's website_route_rules for context.
"""
import frappe

from cosec_attendance.api.push_api import updateconfig as _updateconfig_handler
from cosec_attendance.cosec_attendance.www._cosec_bridge import serve

no_cache = 1


def get_context(context):  # route: cosec-push/updateconfig (via website_route_rules)
	return serve(_updateconfig_handler)
