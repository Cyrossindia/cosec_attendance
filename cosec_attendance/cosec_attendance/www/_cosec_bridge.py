# Copyright (c) 2026, COSEC Attendance and contributors
# For license information, please see license.txt
"""
Bridges a raw werkzeug Response (as built by api/push_api.py's handlers)
into Frappe's WEBSITE page-serving pipeline (www/*.py + website_route_rules),
as opposed to the /api/method/ pipeline those handlers were originally
written for.

Why this exists: the official Matrix COSEC manual confirms devices build
URLs as <ServerURL>/<DirectoryName>/<APIName> — a real slash-separated path
— which Frappe's /api/method/<dotted.path> convention cannot represent
(no slashes allowed in that segment). Real path-based routing via
website_route_rules is the correct fix; this module is the glue that lets
the existing, already-tested push_api.py handlers serve those routes
without duplicating any logic.

NOTE ON CONFIDENCE: returning a werkzeug Response directly from a website
page's get_context() is expected to short-circuit Frappe's normal Jinja
template rendering the same way it does for whitelisted API methods, since
both paths ultimately funnel through the same underlying WSGI response
handling. This has NOT been independently verified against this exact
Frappe version — verify it the same way login()'s response was verified
earlier (checking response_length in the Frappe Cloud web log against the
expected byte count) immediately after deploying.
"""
import frappe


def serve(handler_fn):
	"""Call the given push_api handler function and return its werkzeug
	Response so Frappe's website pipeline serves it directly."""
	response = handler_fn()
	# Defensive fallback in case a direct Response return isn't honored by
	# the website pipeline on this Frappe version: also populate
	# frappe.local.response, which build_response() reads as a last resort.
	try:
		frappe.local.response["type"] = "text"
	except Exception:
		pass
	return response
