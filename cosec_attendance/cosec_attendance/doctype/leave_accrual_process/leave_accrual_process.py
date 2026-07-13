# Copyright (c) 2026, COSEC Attendance and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document


class LeaveAccrualProcess(Document):
	@frappe.whitelist()
	def run(self):
		from cosec_attendance.leave_engine import run_accrual_process

		self.status = "Running"
		self.save(ignore_permissions=True)
		frappe.db.commit()

		try:
			count, errors = run_accrual_process(self.as_of_date, self.enterprise_group)
			self.employees_processed = count
			self.errors = "\n".join(errors) if errors else ""
			self.status = "Completed" if not errors else "Completed With Errors"
		except Exception:
			self.status = "Failed"
			self.errors = frappe.get_traceback()
		finally:
			self.save(ignore_permissions=True)
			frappe.db.commit()

