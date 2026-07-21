# Copyright (c) 2026, COSEC Attendance and contributors
# For license information, please see license.txt
"""
Custom Frappe page renderer for the device Push API's slash-based routes.

Why this exists: COSEC devices build URLs as
<ServerURL>/<DirectoryName>/<APIName> (confirmed against the official
Matrix manual) — a genuine slash-separated path, incompatible with
Frappe's /api/method/<dotted.path> convention. The obvious next approach,
website_route_rules + www/ page controllers, turned out NOT to work for
this: Frappe's TemplatePageRenderer always wraps get_context()'s output in
its base HTML/Jinja template regardless of any frappe.local.response
overrides (confirmed by direct testing — every attempt at bypassing it
from within get_context() was silently ignored).

The actual correct mechanism, confirmed against Frappe's own official
documentation (frappeframework.com/docs/v14/user/en/python-api/
routing-and-rendering): a custom `page_renderer` (registered via hooks.py)
is checked BEFORE any page/template rendering happens at all. Its
`render()` method's return value is used directly as the HTTP response,
with zero Jinja involvement — exactly what's needed to return our
push_api.py handlers' raw werkzeug Response objects untouched.

Device configuration: point the device's Directory Name at exactly
"cosec-push" (no leading/trailing slash) — it will append /login, /poll,
etc. itself, matching the ENDPOINT_PATHS map below.
"""
from frappe.website.page_renderers.base_renderer import BaseRenderer

ENDPOINT_PATHS = {
	# REVERTED from dispatch() back to plain login(): the device may have
	# been rejecting our combined response because it includes extra
	# fields (cmd-avlbl, cnfg-avlbl, config payload) beyond the 5 fields a
	# real login response is supposed to contain (poll-interval,
	# poll-duration, poll-count, status, format). If its parser does strict
	# validation, extra fields could cause it to treat every response as
	# invalid and simply keep retrying login -- exactly matching what
	# we've observed. Testing whether a clean, spec-exact login response
	# lets the device finally advance to Poll on its own, now that
	# poll/getcmd/getconfig/updatecmd/updateconfig/setevent are all
	# correctly routed via this same page_renderer mechanism.
	"cosec-push/login": "login",
	"cosec-push/poll": "poll",
	"cosec-push/getcmd": "getcmd",
	"cosec-push/updatecmd": "updatecmd",
	"cosec-push/getconfig": "getconfig",
	"cosec-push/updateconfig": "updateconfig",
	"cosec-push/setevent": "setevent",
}


class COSECPushRenderer(BaseRenderer):
	def can_render(self):
		return self.path in ENDPOINT_PATHS

	def render(self):
		from cosec_attendance.api import push_api

		handler_name = ENDPOINT_PATHS[self.path]
		handler = getattr(push_api, handler_name)
		return handler()
