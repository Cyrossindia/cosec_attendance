# Copyright (c) 2026, COSEC Attendance and contributors
# For license information, please see license.txt
"""
Turns a COSEC Employee Device Access row into the right Config/Command
Queue entries, so nobody has to hand-write the JSON parameters.

v1 scope: one credential slot per access row. Enrolling multiple fingers
for the same employee/device means creating multiple Employee Device
Access rows (one per finger-no) — a "bulk enroll N fingers" convenience
button is a reasonable follow-up but not built yet.
"""
import random

import frappe


def _next_ref_user_id():
	"""8-digit numeric ref-user-id, unique across all COSEC Employee Device
	Access rows. Simple random-with-retry approach; fine at this app's scale."""
	for _ in range(20):
		candidate = f"{random.randint(0, 99999999):08d}"
		if not frappe.db.exists("COSEC Employee Device Access", {"ref_user_id": candidate}):
			return candidate
	frappe.throw("Could not generate a unique ref-user-id after 20 attempts.")


def enable_face_recognition(device_doc, capturing_mode=1):
	"""Queues config-id 12 (Face Parameters) — a DEVICE-level setting, not
	per-employee, that turns the face-recognition subsystem on at all.
	This is separate from (and in addition to) config-id 10's per-user
	enable-fr field: per the manual, "By default it is inactive" at the
	device level regardless of any per-user setting, so without this the
	device's FR subsystem may never activate even for correctly-configured
	active users.

	NOTE the polarity here is the OPPOSITE of config-id 10's enable-fr:
	  config-id 10 (per-user):   0 = Enable, 1 = Disable
	  config-id 12 (per-device): 0 = Disable, 1 = Enable
	"""
	config_row = frappe.new_doc("COSEC Config Queue")
	config_row.device = device_doc.name
	config_row.config_id = "12 - Face Parameters (ARGO FACE only)"
	config_row.parameters = frappe.as_json({
		"enable-fr": 1,
		"capturing-mode": capturing_mode,
	})
	config_row.insert(ignore_permissions=True)
	frappe.db.commit()
	return config_row.name


def push_user_to_device(access_doc):
	employee = frappe.get_doc("COSEC Employee", access_doc.employee)
	if not employee.cosec_user_id:
		frappe.throw(f"{employee.name} has no COSEC User ID set — set that before pushing to a device.")

	if not access_doc.ref_user_id:
		access_doc.ref_user_id = _next_ref_user_id()

	config_row = frappe.new_doc("COSEC Config Queue")
	config_row.device = access_doc.device
	config_row.config_id = "10 - User Configuration"
	config_row.parameters = frappe.as_json({
		"ref-user-id": access_doc.ref_user_id,
		"user-id": employee.cosec_user_id,
		"name": (employee.employee_name or "")[:15],
		# Per the manual: user-active isn't flagged mandatory, but a user
		# is very likely inactive-by-default without it -- explicit is safer.
		"user-active": 1,
		# IMPORTANT inverted polarity per the manual: 0 = Enable, 1 = Disable.
		# Needed for an ARGO FACE (or any face-recognition-capable) device;
		# without this, face recognition may stay disabled for the user
		# even if the record itself is created.
		"enable-fr": 0,
	})
	config_row.insert(ignore_permissions=True)

	access_doc.status = "User Push Queued"
	access_doc.last_config_queue = config_row.name
	access_doc.save(ignore_permissions=True)
	frappe.db.commit()
	return config_row.name


def enroll_credential(access_doc):
	employee = frappe.get_doc("COSEC Employee", access_doc.employee)

	command_row = frappe.new_doc("COSEC Command Queue")
	command_row.device = access_doc.device
	command_row.cmd_id = "1 - Enroll Credential"
	cred_type_number = access_doc.cred_type.split(" - ")[0]
	command_row.parameters = frappe.as_json({
		"cred-type": int(cred_type_number),
		"user-id": employee.cosec_user_id,
		"finger-no": access_doc.finger_no or 1,
	})
	command_row.insert(ignore_permissions=True)

	access_doc.status = "Enroll Queued"
	access_doc.last_command_queue = command_row.name
	access_doc.save(ignore_permissions=True)
	frappe.db.commit()
	return command_row.name


def delete_credential(access_doc):
	employee = frappe.get_doc("COSEC Employee", access_doc.employee)

	command_row = frappe.new_doc("COSEC Command Queue")
	command_row.device = access_doc.device
	command_row.cmd_id = "2 - Delete Credential"
	cred_type_number = access_doc.cred_type.split(" - ")[0]
	command_row.parameters = frappe.as_json({
		"cred-type": int(cred_type_number),
		"user-id": employee.cosec_user_id,
	})
	command_row.insert(ignore_permissions=True)

	access_doc.status = "Delete Queued"
	access_doc.last_command_queue = command_row.name
	access_doc.save(ignore_permissions=True)
	frappe.db.commit()
	return command_row.name


def sync_status_from_queue_updates():
	"""Flips an Employee Device Access row's status forward once its queued
	entry has genuinely reached the device.

	Originally this only checked for status "Done" (i.e. a confirmed
	updatecmd/updateconfig response). But we've confirmed some devices
	(e.g. this project's real ARGO FACE test unit) never make that
	separate confirmation call at all -- they only ever call login/
	dispatch repeatedly, which delivers the payload inline and marks the
	queue entry "Sent", with no way to know for certain the device acted
	on it. For those devices, "Sent" is the practical best-available
	signal, so it's treated as sufficient here too. If a device DOES send
	a real confirmation, "Done" still applies and is equally accepted.
	"""
	for access_name in frappe.get_all("COSEC Employee Device Access", filters={"status": "User Push Queued"}, pluck="name"):
		access = frappe.get_doc("COSEC Employee Device Access", access_name)
		if access.last_config_queue and frappe.db.get_value("COSEC Config Queue", access.last_config_queue, "status") in ("Sent", "Done"):
			access.status = "User Pushed"
			access.save(ignore_permissions=True)

	for access_name in frappe.get_all("COSEC Employee Device Access", filters={"status": "Enroll Queued"}, pluck="name"):
		access = frappe.get_doc("COSEC Employee Device Access", access_name)
		if access.last_command_queue and frappe.db.get_value("COSEC Command Queue", access.last_command_queue, "status") in ("Sent", "Done"):
			access.status = "Enrolled"
			access.save(ignore_permissions=True)

	for access_name in frappe.get_all("COSEC Employee Device Access", filters={"status": "Delete Queued"}, pluck="name"):
		access = frappe.get_doc("COSEC Employee Device Access", access_name)
		if access.last_command_queue and frappe.db.get_value("COSEC Command Queue", access.last_command_queue, "status") in ("Sent", "Done"):
			access.status = "Not Enrolled"
			access.save(ignore_permissions=True)

	frappe.db.commit()
