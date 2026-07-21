app_name = "cosec_attendance"
app_title = "COSEC Attendance"
app_publisher = "You"
app_description = "Independent Matrix COSEC-style Time & Attendance module for Frappe"
app_email = "you@example.com"
app_license = "mit"

# Do NOT declare a dependency on "hr" — this app is fully independent.
required_apps = []

# Roles shipped with the app (see fixtures/role.json)
fixtures = [
	{"doctype": "Role", "filters": [["name", "in", ["COSEC Attendance Manager", "COSEC Attendance User"]]]}
]

# NOTE: the dotted /api/method/... path still works for devices that
# happen to call it directly (see api/push_api.py's module docstring), but
# real COSEC devices build URLs as <ServerURL>/<DirectoryName>/<APIName> —
# a genuine slash-separated path, confirmed against the official Matrix
# manual — which /api/method/'s dotted-only convention cannot represent.
# The website_route_rules below provide the real fix for that case.

# Real slash-based routes for devices that build URLs as
# <ServerURL>/<DirectoryName>/<APIName> (confirmed via the official Matrix
# COSEC manual) rather than calling /api/method/... directly. Configure the
# device's Directory Name as exactly "cosec-push" (no leading/trailing
# slash) — the device will append /login, /poll, etc. itself.
#
# Route names are prefixed cosec_ to avoid colliding with Frappe's own
# reserved routes (e.g. plain "/login" is Frappe's built-in user-login page).
website_route_rules = [
	{"from_route": "/cosec-push/login", "to_route": "cosec_login"},
	{"from_route": "/cosec-push/poll", "to_route": "cosec_poll"},
	{"from_route": "/cosec-push/getcmd", "to_route": "cosec_getcmd"},
	{"from_route": "/cosec-push/updatecmd", "to_route": "cosec_updatecmd"},
	{"from_route": "/cosec-push/getconfig", "to_route": "cosec_getconfig"},
	{"from_route": "/cosec-push/updateconfig", "to_route": "cosec_updateconfig"},
	{"from_route": "/cosec-push/setevent", "to_route": "cosec_setevent"},
]

scheduler_events = {
	"cron": {
		# Every 5 minutes: flip any COSEC Device from Online to Offline if it
		# hasn't logged in/polled within its own poll-interval * poll-count
		# window (with a safety buffer). See device_monitor.py for details.
		"*/5 * * * *": ["cosec_attendance.device_monitor.mark_stale_devices_offline"],
	}
}
