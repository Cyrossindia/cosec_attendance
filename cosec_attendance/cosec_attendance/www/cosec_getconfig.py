# Copyright (c) 2026, COSEC Attendance and contributors
# For license information, please see license.txt
"""
Website-route version of the getconfig endpoint, for devices that build URLs
as real slash-separated paths (<directory>/getconfig) rather than calling
/api/method/cosec_attendance.api.push_api.getconfig directly. See
_cosec_bridge.py and hooks.py's website_route_rules for context.
"""
import frappe

from cosec_attendance.api.push_api import getconfig as _getconfig_handler
from cosec_attendance.cosec_attendance.www._cosec_bridge import serve

no_cache = 1


def get_context(context):  # route: cosec-push/getconfig (via website_route_rules)
	return serve(_getconfig_handler)
