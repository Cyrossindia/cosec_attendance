# Copyright (c) 2026, COSEC Attendance and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document


class LeaveApplication(Document):
	def validate(self):
		from cosec_attendance.leave_engine import validate_leave_application

		validate_leave_application(self)

	def on_submit(self):
		from cosec_attendance.leave_engine import post_leave_application_ledger_entry

		self.status = "Approved"
		post_leave_application_ledger_entry(self)

	def on_cancel(self):
		from cosec_attendance.leave_engine import reverse_leave_application_ledger_entry

		self.status = "Cancelled"
		reverse_leave_application_ledger_entry(self)

