# Copyright (c) 2026, COSEC Attendance and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document


class COSECEmployeeDeviceAccess(Document):
	# --- User Configuration (config-id 10) ---
	@frappe.whitelist()
	def push_user_to_device(self):
		from cosec_attendance.device_provisioning import push_user_to_device

		return push_user_to_device(self)

	# --- User Command (cmd-ids 1-9) ---
	@frappe.whitelist()
	def enroll_credential(self):
		from cosec_attendance.device_provisioning import enroll_credential

		return enroll_credential(self)

	@frappe.whitelist()
	def delete_credential(self):
		from cosec_attendance.device_provisioning import delete_credential

		return delete_credential(self)

	@frappe.whitelist()
	def get_credential(self):
		from cosec_attendance.device_provisioning import get_credential

		return get_credential(self)

	@frappe.whitelist()
	def set_credential(self):
		from cosec_attendance.device_provisioning import set_credential

		return set_credential(self)

	@frappe.whitelist()
	def delete_all_credentials(self):
		from cosec_attendance.device_provisioning import delete_all_credentials

		return delete_all_credentials(self)

	@frappe.whitelist()
	def get_credential_count(self):
		from cosec_attendance.device_provisioning import get_credential_count

		return get_credential_count(self)

	@frappe.whitelist()
	def delete_user(self):
		from cosec_attendance.device_provisioning import delete_user

		return delete_user(self)

	@frappe.whitelist()
	def get_user_photo(self):
		from cosec_attendance.device_provisioning import get_user_photo

		return get_user_photo(self)

	@frappe.whitelist()
	def set_user_photo(self):
		from cosec_attendance.device_provisioning import set_user_photo

		return set_user_photo(self)
