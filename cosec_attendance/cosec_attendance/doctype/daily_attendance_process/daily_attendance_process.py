# Copyright (c) 2026, COSEC Attendance and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document


class DailyAttendanceProcess(Document):
	@frappe.whitelist()
	def run(self):
		from cosec_attendance.attendance_engine import run_daily_process

		self.status = "Running"
		self.started_on = frappe.utils.now()
		self.save(ignore_permissions=True)
		frappe.db.commit()

		try:
			count, errors = run_daily_process(self.process_date, self.enterprise_group)
			self.employees_processed = count
			self.errors = "\n".join(errors) if errors else ""
			self.status = "Completed" if not errors else "Completed With Errors"
		except Exception:
			self.status = "Failed"
			self.errors = frappe.get_traceback()
		finally:
			self.completed_on = frappe.utils.now()
			self.save(ignore_permissions=True)
			frappe.db.commit()

