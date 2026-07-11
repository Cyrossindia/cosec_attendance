# Copyright (c) 2026, COSEC Attendance and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document


class AttendanceCorrection(Document):
	def on_submit(self):
		from cosec_attendance.attendance_engine import apply_correction

		apply_correction(self)

	def on_cancel(self):
		frappe.throw("Attendance Corrections cannot be cancelled once submitted. Create a new correction to reverse the change if needed.")

