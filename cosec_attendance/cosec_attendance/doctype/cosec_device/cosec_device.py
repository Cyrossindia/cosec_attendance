# Copyright (c) 2026, COSEC Attendance and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document


class COSECDevice(Document):
	@frappe.whitelist()
	def enable_face_recognition(self):
		from cosec_attendance.device_provisioning import enable_face_recognition

		return enable_face_recognition(self)

	@frappe.whitelist()
	def push_custom_config(self):
		from cosec_attendance.device_provisioning import push_custom_config

		return push_custom_config(self)
