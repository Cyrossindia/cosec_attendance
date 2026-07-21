# Copyright (c) 2026, COSEC Attendance and contributors
# For license information, please see license.txt
"""
Website-route version of the updateconfig endpoint, for devices that build URLs
as real slash-separated paths (<directory>/updateconfig) rather than calling
/api/method/cosec_attendance.api.push_api.updateconfig directly. See hooks.py's
website_route_rules for how this gets aliased to /cosec-push/updateconfig.

Uses a .txt template (cosec_updateconfig.txt, containing just "{{ body }}")
rather than .html: Frappe's page renderer wraps .html templates in its
own base HTML/bootstrap shell regardless of what get_context() sets on
frappe.local.response (confirmed by testing — that override is ignored
for the templated-page path). A .txt template follows the same pattern
Frappe itself uses for robots.txt, and should render without that wrapper.
"""
import frappe

from cosec_attendance.api.push_api import updateconfig as _updateconfig_handler

no_cache = 1


def get_context(context):
	response = _updateconfig_handler()
	context.body = response.get_data(as_text=True)
	return context
