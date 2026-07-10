from frappe import _


def get_data():
	return [
		{
			"module_name": "COSEC Attendance",
			"category": "Modules",
			"label": _("COSEC Attendance"),
			"color": "#2e7d32",
			"icon": "octicon octicon-clock",
			"type": "module",
			"description": "Matrix COSEC-style Time & Attendance",
		}
	]
