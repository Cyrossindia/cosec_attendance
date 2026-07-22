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
	def push_date_time_config(self):
		from cosec_attendance.device_provisioning import push_date_time_config

		return push_date_time_config(self)

	@frappe.whitelist()
	def push_device_basic_config(self):
		from cosec_attendance.device_provisioning import push_device_basic_config

		return push_device_basic_config(self)

	@frappe.whitelist()
	def push_function_key_config(self):
		from cosec_attendance.device_provisioning import push_function_key_config

		return push_function_key_config(self)

	@frappe.whitelist()
	def push_enrollment_options(self):
		from cosec_attendance.device_provisioning import push_enrollment_options

		return push_enrollment_options(self)

	@frappe.whitelist()
	def push_reader_parameters(self):
		from cosec_attendance.device_provisioning import push_reader_parameters

		return push_reader_parameters(self)

	@frappe.whitelist()
	def push_finger_reader_parameters(self):
		from cosec_attendance.device_provisioning import push_finger_reader_parameters

		return push_finger_reader_parameters(self)

	@frappe.whitelist()
	def push_palm_reader_parameters(self):
		from cosec_attendance.device_provisioning import push_palm_reader_parameters

		return push_palm_reader_parameters(self)

	@frappe.whitelist()
	def push_door_features(self):
		from cosec_attendance.device_provisioning import push_door_features

		return push_door_features(self)

	@frappe.whitelist()
	def push_system_timers(self):
		from cosec_attendance.device_provisioning import push_system_timers

		return push_system_timers(self)

	@frappe.whitelist()
	def push_ftp_server_config(self):
		from cosec_attendance.device_provisioning import push_ftp_server_config

		return push_ftp_server_config(self)

	@frappe.whitelist()
	def push_custom_config(self):
		from cosec_attendance.device_provisioning import push_custom_config

		return push_custom_config(self)
