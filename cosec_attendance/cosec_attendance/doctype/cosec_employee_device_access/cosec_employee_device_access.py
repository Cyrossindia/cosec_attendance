# Copyright (c) 2026, COSEC Attendance and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document


class COSECEmployeeDeviceAccess(Document):
	@frappe.whitelist()
	def push_user_to_device(self):
		from cosec_attendance.device_provisioning import push_user_to_device

		return push_user_to_device(self)

	@frappe.whitelist()
	def enroll_credential(self):
		from cosec_attendance.device_provisioning import enroll_credential

		return enroll_credential(self)

	@frappe.whitelist()
	def delete_credential(self):
		from cosec_attendance.device_provisioning import delete_credential

		return delete_credential(self)

