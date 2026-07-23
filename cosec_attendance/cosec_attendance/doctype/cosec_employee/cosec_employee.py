# Copyright (c) 2026, COSEC Attendance and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document


class COSECEmployee(Document):
	def _bulk_result_message(self, succeeded, errors, action_label):
		msg = f"{action_label}: queued for {succeeded} device(s)."
		if errors:
			msg += "<br><br><b>Errors:</b><br>" + "<br>".join(errors)
		frappe.msgprint(msg, title=action_label, indicator="green" if not errors else "orange")

	@frappe.whitelist()
	def push_user_to_all_devices(self):
		from cosec_attendance.device_provisioning import push_user_to_all_devices

		succeeded, errors = push_user_to_all_devices(self)
		self._bulk_result_message(succeeded, errors, "Add/Update User on All Devices")
		return succeeded

	@frappe.whitelist()
	def enroll_credential_all_devices(self):
		from cosec_attendance.device_provisioning import enroll_credential_all_devices

		succeeded, errors = enroll_credential_all_devices(self)
		self._bulk_result_message(succeeded, errors, "Enroll Credential on All Devices")
		return succeeded

	@frappe.whitelist()
	def delete_credential_all_devices(self):
		from cosec_attendance.device_provisioning import delete_credential_all_devices

		succeeded, errors = delete_credential_all_devices(self)
		self._bulk_result_message(succeeded, errors, "Delete Credential on All Devices")
		return succeeded

	@frappe.whitelist()
	def get_credential_all_devices(self):
		from cosec_attendance.device_provisioning import get_credential_all_devices

		succeeded, errors = get_credential_all_devices(self)
		self._bulk_result_message(succeeded, errors, "Get Credential on All Devices")
		return succeeded

	@frappe.whitelist()
	def set_credential_all_devices(self):
		from cosec_attendance.device_provisioning import set_credential_all_devices

		succeeded, errors = set_credential_all_devices(self)
		self._bulk_result_message(succeeded, errors, "Set Credential on All Devices")
		return succeeded

	@frappe.whitelist()
	def delete_all_credentials_all_devices(self):
		from cosec_attendance.device_provisioning import delete_all_credentials_all_devices

		succeeded, errors = delete_all_credentials_all_devices(self)
		self._bulk_result_message(succeeded, errors, "Delete All Credentials on All Devices")
		return succeeded

	@frappe.whitelist()
	def get_credential_count_all_devices(self):
		from cosec_attendance.device_provisioning import get_credential_count_all_devices

		succeeded, errors = get_credential_count_all_devices(self)
		self._bulk_result_message(succeeded, errors, "Get Credential Count on All Devices")
		return succeeded

	@frappe.whitelist()
	def delete_user_all_devices(self):
		from cosec_attendance.device_provisioning import delete_user_all_devices

		succeeded, errors = delete_user_all_devices(self)
		self._bulk_result_message(succeeded, errors, "Delete User on All Devices")
		return succeeded

	@frappe.whitelist()
	def get_user_photo_all_devices(self):
		from cosec_attendance.device_provisioning import get_user_photo_all_devices

		succeeded, errors = get_user_photo_all_devices(self)
		self._bulk_result_message(succeeded, errors, "Get User Photo on All Devices")
		return succeeded

	@frappe.whitelist()
	def set_user_photo_all_devices(self):
		from cosec_attendance.device_provisioning import set_user_photo_all_devices

		succeeded, errors = set_user_photo_all_devices(self)
		self._bulk_result_message(succeeded, errors, "Set User Photo on All Devices")
		return succeeded
