# Copyright (c) 2026, COSEC Attendance and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document


class COSECDevice(Document):
	# --- Device Configuration (config-ids 1,2,3,4,5,6,8,9,11,12) ---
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
	def enable_face_recognition(self):
		from cosec_attendance.device_provisioning import enable_face_recognition

		return enable_face_recognition(self)

	@frappe.whitelist()
	def push_custom_config(self):
		from cosec_attendance.device_provisioning import push_custom_config

		return push_custom_config(self)

	# --- Device Command (cmd-ids 10-22, all simple fire-and-forget) ---
	@frappe.whitelist()
	def clear_alarm(self):
		from cosec_attendance.device_provisioning import clear_alarm

		return clear_alarm(self)

	@frappe.whitelist()
	def acknowledge_alarm(self):
		from cosec_attendance.device_provisioning import acknowledge_alarm

		return acknowledge_alarm(self)

	@frappe.whitelist()
	def lock_door(self):
		from cosec_attendance.device_provisioning import lock_door

		return lock_door(self)

	@frappe.whitelist()
	def unlock_door(self):
		from cosec_attendance.device_provisioning import unlock_door

		return unlock_door(self)

	@frappe.whitelist()
	def normalize_door(self):
		from cosec_attendance.device_provisioning import normalize_door

		return normalize_door(self)

	@frappe.whitelist()
	def open_door(self):
		from cosec_attendance.device_provisioning import open_door

		return open_door(self)

	@frappe.whitelist()
	def get_current_event_seq_no(self):
		from cosec_attendance.device_provisioning import get_current_event_seq_no

		return get_current_event_seq_no(self)

	@frappe.whitelist()
	def default_device(self):
		from cosec_attendance.device_provisioning import default_device

		return default_device(self)

	@frappe.whitelist()
	def reboot_device(self):
		from cosec_attendance.device_provisioning import reboot_device

		return reboot_device(self)

	@frappe.whitelist()
	def activate_aux_relay(self):
		from cosec_attendance.device_provisioning import activate_aux_relay

		return activate_aux_relay(self)

	@frappe.whitelist()
	def deactivate_aux_relay(self):
		from cosec_attendance.device_provisioning import deactivate_aux_relay

		return deactivate_aux_relay(self)

	@frappe.whitelist()
	def firmware_upgrade(self):
		from cosec_attendance.device_provisioning import firmware_upgrade

		return firmware_upgrade(self)

	@frappe.whitelist()
	def get_user_count(self):
		from cosec_attendance.device_provisioning import get_user_count

		return get_user_count(self)
