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

# Additional doc_events, scheduler_events, and the Device Push API
# website_route_rules will be added in Phase 3 once those endpoints exist.

# doc_events, scheduler_events, and the Device Push API website_route_rules
# will be added in Phase 3 once the API endpoints exist.
