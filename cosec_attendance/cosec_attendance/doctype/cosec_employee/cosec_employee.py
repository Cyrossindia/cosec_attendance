# Copyright (c) 2026, COSEC Attendance and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document


class COSECEmployee(Document):
	@frappe.whitelist()
	def push_user_to_all_devices(self):
		from cosec_attendance.device_provisioning import push_user_to_all_devices

		succeeded, errors = push_user_to_all_devices(self)
		msg = f"Pushed User Configuration to {succeeded} device(s)."
		if errors:
			msg += "<br><br><b>Errors:</b><br>" + "<br>".join(errors)
		frappe.msgprint(msg, title="Push User to Devices", indicator="green" if not errors else "orange")
		return succeeded

	@frappe.whitelist()
	def enroll_credential(self, device, cred_type, count=1):
		from cosec_attendance.device_provisioning import enroll_credential

		return enroll_credential(self, device, cred_type, count)

	@frappe.whitelist()
	def get_credential(self, device, cred_type):
		from cosec_attendance.device_provisioning import get_credential

		return get_credential(self, device, cred_type)

	@frappe.whitelist()
	def set_credential(self, device, cred_type):
		from cosec_attendance.device_provisioning import set_credential

		return set_credential(self, device, cred_type)

	@frappe.whitelist()
	def delete_credential(self, device, cred_type):
		from cosec_attendance.device_provisioning import delete_credential

		return delete_credential(self, device, cred_type)

	@frappe.whitelist()
	def delete_all_credentials(self, cred_type):
		from cosec_attendance.device_provisioning import delete_all_credentials

		queued, errors = delete_all_credentials(self, cred_type)
		msg = f"Queued Delete All Credentials on {queued} device(s)."
		if errors:
			msg += "<br><br><b>Errors:</b><br>" + "<br>".join(errors)
		frappe.msgprint(msg, title="Delete All Credentials", indicator="green" if not errors else "orange")
		return queued

	@frappe.whitelist()
	def get_credential_count(self, device, cred_type):
		from cosec_attendance.device_provisioning import get_credential_count

		return get_credential_count(self, device, cred_type)

	@frappe.whitelist()
	def delete_user(self, devices):
		from cosec_attendance.device_provisioning import delete_user

		if isinstance(devices, str):
			devices = frappe.parse_json(devices)
		queued, errors = delete_user(self, devices)
		msg = f"Queued Delete User on {queued} device(s)."
		if errors:
			msg += "<br><br><b>Errors:</b><br>" + "<br>".join(errors)
		frappe.msgprint(msg, title="Delete User", indicator="green" if not errors else "orange")
		return queued

	@frappe.whitelist()
	def get_user_photo(self, device):
		from cosec_attendance.device_provisioning import get_user_photo

		return get_user_photo(self, device)

	@frappe.whitelist()
	def set_user_photo(self, device):
		from cosec_attendance.device_provisioning import set_user_photo

		return set_user_photo(self, device)
