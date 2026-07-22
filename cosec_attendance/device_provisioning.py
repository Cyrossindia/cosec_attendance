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
import json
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


def enable_face_recognition(device_doc):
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

	Builds the payload from COSEC Device's structured Face Parameters
	fields, matching the manual's field table exactly.
	"""
	params = {
		"enable-fr": 1,
		"capturing-mode": (device_doc.capturing_mode or "1 - Free Scan").split(" - ")[0],
	}
	if device_doc.enable_free_scan_timeout:
		params["enable-free-scan-timeout"] = 1
		if device_doc.free_scan_timeout:
			params["free-scan-timeout"] = device_doc.free_scan_timeout
	if device_doc.identification_timeout:
		params["identification-timeout"] = device_doc.identification_timeout
	if device_doc.face_matching_score is not None and device_doc.face_matching_score != 0:
		params["face-matching-score"] = device_doc.face_matching_score
	if device_doc.threshold_for_face_detection:
		params["threshold-for-face-detection"] = device_doc.threshold_for_face_detection
	if device_doc.minimum_face_size:
		params["minimum-face-size"] = device_doc.minimum_face_size
	if device_doc.face_anti_spoofing:
		params["face-anti-spoofing"] = 1
		if device_doc.face_anti_spoofing_threshold:
			params["face-anti-spoofing-threshold"] = device_doc.face_anti_spoofing_threshold
	if device_doc.unidentified_face_feedback:
		params["Unidentified-face-feedback"] = 1
	if device_doc.unidentified_face_event:
		params["Unidentified-face-event"] = 1

	config_row = frappe.new_doc("COSEC Config Queue")
	config_row.device = device_doc.name
	config_row.config_id = "12 - Face Parameters (ARGO FACE only)"
	config_row.parameters = frappe.as_json(params)
	config_row.insert(ignore_permissions=True)
	frappe.db.commit()
	return config_row.name


def push_custom_config(device_doc):
	"""Fallback for the 10 config types not yet built as their own
	structured section — reads the raw config_id + JSON fields directly.
	Kept deliberately simple; add a proper structured section (matching
	the pattern used for Face Parameters above) once each type's exact
	field table is available."""
	if not device_doc.advanced_config_id:
		frappe.throw("Select a Configuration Type first.")
	if not device_doc.advanced_config_json:
		frappe.throw("Parameters (JSON) is empty — add at least one parameter to push.")
	try:
		params = json.loads(device_doc.advanced_config_json)
	except (json.JSONDecodeError, TypeError):
		frappe.throw("Parameters (JSON) is not valid JSON.")

	config_row = frappe.new_doc("COSEC Config Queue")
	config_row.device = device_doc.name
	config_row.config_id = device_doc.advanced_config_id
	config_row.parameters = frappe.as_json(params)
	config_row.insert(ignore_permissions=True)
	frappe.db.commit()
	return config_row.name


def push_user_to_device(access_doc):
	employee = frappe.get_doc("COSEC Employee", access_doc.employee)
	if not employee.cosec_user_id:
		frappe.throw(f"{employee.name} has no COSEC User ID set — set that before pushing to a device.")

	if not access_doc.ref_user_id:
		access_doc.ref_user_id = _next_ref_user_id()

	# Build the payload from the structured User Configuration fields,
	# matching the manual's field table exactly (config-id 10).
	params = {
		"ref-user-id": access_doc.ref_user_id,
		"user-id": employee.cosec_user_id,
		"name": (employee.employee_name or "")[:15],
		"user-active": 1 if access_doc.user_active else 0,
		"vip": 1 if access_doc.vip else 0,
		# Inverted polarity per the manual: 0 = Enable, 1 = Disable. The
		# doctype field is shown the intuitive way round; invert here.
		"enable-fr": 0 if access_doc.enable_face_recognition else 1,
	}
	if access_doc.user_group is not None and access_doc.user_group != 0:
		params["user-group"] = access_doc.user_group
	if access_doc.user_pin:
		params["user-pin"] = access_doc.user_pin
	if access_doc.by_pass_finger:
		params["by-pass-finger"] = 1
	if access_doc.by_pass_palm:
		params["by-pass-palm"] = 1
	if access_doc.card_1:
		params["card-1"] = access_doc.card_1
	if access_doc.card_2:
		params["card-2"] = access_doc.card_2
	if access_doc.validity_enable:
		params["validity-enable"] = 1
		if access_doc.validity_date:
			d = frappe.utils.getdate(access_doc.validity_date)
			params["validity-date-dd"] = d.day
			params["validity-date-mm"] = d.month
			params["validity-date-yyyy"] = d.year
	if access_doc.dob_enable:
		params["dob-enable"] = 0  # per manual: 0 = Enable, 1 = Disable (same inverted style as enable-fr)
		if access_doc.dob:
			d = frappe.utils.getdate(access_doc.dob)
			params["dob-dd"] = d.day
			params["dob-mm"] = d.month
			params["dob-yyyy"] = d.year

	# Advanced JSON override: any keys here are merged on top, letting you
	# override a structured value or add a parameter not yet exposed as
	# its own field.
	if access_doc.advanced_parameters_json:
		try:
			override = json.loads(access_doc.advanced_parameters_json)
			params.update(override)
		except (json.JSONDecodeError, TypeError):
			frappe.throw("Advanced Parameters (JSON) is not valid JSON — fix or clear it before pushing.")

	config_row = frappe.new_doc("COSEC Config Queue")
	config_row.device = access_doc.device
	config_row.config_id = "10 - User Configuration"
	config_row.parameters = frappe.as_json(params)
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
