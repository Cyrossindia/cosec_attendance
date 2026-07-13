# Copyright (c) 2026, COSEC Attendance and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document


class MonthlyAttendanceProcess(Document):
	@frappe.whitelist()
	def run(self):
		from cosec_attendance.attendance_engine import run_monthly_process

		self.status = "Running"
		self.save(ignore_permissions=True)
		frappe.db.commit()

		try:
			count, errors = run_monthly_process(self.period_start, self.period_end, self.enterprise_group)
			self.employees_processed = count
			self.errors = "\n".join(errors) if errors else ""
			self.status = "Completed" if not errors else "Completed With Errors"
			if not errors:
				self.is_locked = 1
		except Exception:
			self.status = "Failed"
			self.errors = frappe.get_traceback()
		finally:
			self.save(ignore_permissions=True)
			frappe.db.commit()

