# Copyright (c) 2026, COSEC Attendance and contributors
# For license information, please see license.txt
"""
Website-route version of the getconfig endpoint, for devices that build URLs
as real slash-separated paths (<directory>/getconfig) rather than calling
/api/method/cosec_attendance.api.push_api.getconfig directly. See hooks.py's
website_route_rules for how this gets aliased to /cosec-push/getconfig.

IMPORTANT: get_context() must return a plain dict, NOT the werkzeug
Response object our push_api handlers build — Frappe's page-rendering
pipeline treats get_context()'s return value as template context and
tries to use it as a mapping, which crashes (500) if given a Response
object directly. Instead we push the raw bytes through
frappe.local.response using type="binary" (confirmed against Frappe's
actual source for as_binary() in frappe/utils/response.py), which returns
them completely raw without any Jinja rendering.
"""
import frappe

from cosec_attendance.api.push_api import getconfig as _getconfig_handler

no_cache = 1


def get_context(context):
	response = _getconfig_handler()
	frappe.local.response["type"] = "binary"
	frappe.local.response["filename"] = "getconfig"
	frappe.local.response["filecontent"] = response.get_data()
	return {}
