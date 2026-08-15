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
	{"doctype": "Role", "filters": [["name", "in", ["COSEC Attendance Manager", "COSEC Attendance User"]]]},
]
# NOTE: Workspace fixture was REMOVED here -- it caused the workspace
# ("BIOROSS") to be deleted on deploy with no successful recreation,
# and no way to recover it without a backup. Workspace's nested
# content/links structure is a known, documented fragility point for
# Frappe's fixture sync. Rebuild the workspace manually in Desk on each
# site instead of relying on this mechanism.

# NOTE: the dotted /api/method/... path still works for devices that
# happen to call it directly (see api/push_api.py's module docstring), but
# real COSEC devices build URLs as <ServerURL>/<DirectoryName>/<APIName> —
# a genuine slash-separated path, confirmed against the official Matrix
# manual — which /api/method/'s dotted-only convention cannot represent.
#
# website_route_rules + www/ page controllers were tried first and did NOT
# work: Frappe's TemplatePageRenderer always wraps get_context()'s output
# in its base HTML/Jinja template regardless of any frappe.local.response
# override (confirmed by direct testing). The actual correct mechanism,
# confirmed against Frappe's own documentation, is a custom page_renderer —
# see custom_page_renderer.py. It runs BEFORE any template rendering and
# returns our push_api.py handlers' responses completely untouched.
#
# Device configuration: set Directory Name to exactly "cosec-push" (no
# leading/trailing slash) — the device appends /login, /poll, etc. itself.
page_renderer = ["cosec_attendance.custom_page_renderer.COSECPushRenderer"]

# NOTE: scheduler_events was previously declared TWICE in this file --
# the second assignment silently overwrote the first (harmless here,
# since the second one already had both jobs, but confusing). Merged
# into one block below.
scheduler_events = {
	"cron": {
		# Every 5 minutes: flip any COSEC Device from Online to Offline if it
		# hasn't logged in/polled within its own poll-interval * poll-count
		# window (with a safety buffer). See device_monitor.py for details.
		"*/5 * * * *": ["cosec_attendance.device_monitor.mark_stale_devices_offline"],
		# Every 15 minutes: catch and repair any real punch event missing
		# its Raw Checkin / Employee Checkin record. See
		# backfill_checkins.py for details.
		"*/15 * * * *": ["cosec_attendance.backfill_checkins.backfill_missing_raw_checkins"],
		"* * * * *": ["cosec_attendance.reconcile_employee_sync.reconcile_employee_sync"],
	}
}

# NOTE: on_rename was MISSING here -- Employee ID renames use a genuinely
# different Frappe event than on_update, with a different signature
# (old_name/new_name, not a generic "method" string). Without this line,
# on_employee_rename() in hr_sync.py was never actually being called at
# all, which is why an ID rename wasn't pushing to devices.
doc_events = {
	"Employee": {
		"on_update": "cosec_attendance.hr_sync.on_employee_update",
		"on_rename": "cosec_attendance.hr_sync.on_employee_rename",
		"before_rename": "cosec_attendance.hr_sync.before_rename",
	},
}