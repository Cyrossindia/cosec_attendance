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

# Additional doc_events and the Device Push API website_route_rules are not
# needed — see api/push_api.py's module docstring for the Directory-field
# trick that makes /api/method/... work without custom URL rewriting.

scheduler_events = {
	"cron": {
		# Every 5 minutes: flip any COSEC Device from Online to Offline if it
		# hasn't logged in/polled within its own poll-interval * poll-count
		# window (with a safety buffer). See device_monitor.py for details.
		"*/5 * * * *": ["cosec_attendance.device_monitor.mark_stale_devices_offline"],
	}
}
