# Copyright (c) 2026, COSEC Attendance and contributors
# For license information, please see license.txt
"""
Website-route version of the getconfig endpoint, for devices that build URLs
as real slash-separated paths (<directory>/getconfig) rather than calling
/api/method/cosec_attendance.api.push_api.getconfig directly. See hooks.py's
website_route_rules for how this gets aliased to /cosec-push/getconfig.

Uses a .txt template (cosec_getconfig.txt, containing just "{{ body }}")
rather than .html: Frappe's page renderer wraps .html templates in its
own base HTML/bootstrap shell regardless of what get_context() sets on
frappe.local.response (confirmed by testing — that override is ignored
for the templated-page path). A .txt template follows the same pattern
Frappe itself uses for robots.txt, and should render without that wrapper.
"""
import frappe

from cosec_attendance.api.push_api import getconfig as _getconfig_handler

no_cache = 1


def get_context(context):
	response = _getconfig_handler()
	context.body = response.get_data(as_text=True)
	return context
