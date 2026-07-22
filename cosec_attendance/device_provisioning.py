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


def _queue_config(device_doc, config_id_label, params):
	"""Shared helper: create a COSEC Config Queue row for the given device
	with the given config-id label and parameters dict."""
	config_row = frappe.new_doc("COSEC Config Queue")
	config_row.device = device_doc.name
	config_row.config_id = config_id_label
	config_row.parameters = frappe.as_json(params)
	config_row.insert(ignore_permissions=True)
	frappe.db.commit()
	return config_row.name


def push_date_time_config(device_doc):
	now = frappe.utils.now_datetime()
	if device_doc.dt_sync_with_server:
		d, t = now.date(), now.time()
	else:
		d = frappe.utils.getdate(device_doc.dt_date) if device_doc.dt_date else now.date()
		t = frappe.utils.get_time(device_doc.dt_time) if device_doc.dt_time else now.time()
	params = {
		"date-dd": d.day, "date-mm": d.month, "date-yyyy": d.year,
		"time-hh": t.hour, "time-mm": t.minute, "time-ss": t.second,
	}
	if device_doc.dt_timezone_index is not None and device_doc.dt_timezone_index != 0:
		params["timezone-index"] = device_doc.dt_timezone_index
	if device_doc.dt_dst_enable:
		params["dst-enable"] = 1
	return _queue_config(device_doc, "1 - Date & Time", params)


def push_device_basic_config(device_doc):
	params = {}
	if device_doc.device_name:
		params["device-name"] = device_doc.device_name[:20]
	if device_doc.basic_lcd_brightness is not None and device_doc.basic_lcd_brightness != 0:
		params["lcd-brightness"] = device_doc.basic_lcd_brightness
	if device_doc.basic_volume is not None and device_doc.basic_volume != 0:
		params["volume"] = device_doc.basic_volume
	if device_doc.basic_language is not None and device_doc.basic_language != 0:
		params["language"] = device_doc.basic_language
	return _queue_config(device_doc, "2 - Device Basic Config", params)


def push_function_key_config(device_doc):
	params = {}
	for i in (1, 2, 3, 4):
		val = device_doc.get(f"fkey_{i}")
		if val is not None and val != 0:
			params[f"fkey-{i}"] = val
	return _queue_config(device_doc, "3 - Function Key Config", params)


def push_enrollment_options(device_doc):
	params = {
		"enroll-mode": (device_doc.enroll_mode or "1 - User").split(" - ")[0],
		"verify-enroll": 1 if device_doc.verify_enroll else 0,
		"duplicate-check": 1 if device_doc.duplicate_check else 0,
	}
	return _queue_config(device_doc, "4 - Enrollment Options", params)


def push_reader_parameters(device_doc):
	params = {}
	if device_doc.reader1_type:
		params["reader1"] = device_doc.reader1_type.split(" - ")[0]
	if device_doc.door_access_mode:
		params["door-access-mode"] = device_doc.door_access_mode.split(" - ")[0]
	if device_doc.entry_exit_mode:
		params["entry-exit-mode"] = device_doc.entry_exit_mode.split(" - ")[0]
	return _queue_config(device_doc, "5 - Reader Parameters", params)


def push_finger_reader_parameters(device_doc):
	params = {}
	if device_doc.finger_security:
		params["security"] = device_doc.finger_security.split(" - ")[0]
	if device_doc.finger_lighting_cond:
		params["lighting-cond"] = device_doc.finger_lighting_cond.split(" - ")[0]
	if device_doc.finger_sensitivity is not None and device_doc.finger_sensitivity != 0:
		params["sensitivity"] = device_doc.finger_sensitivity
	if device_doc.finger_fast_mode is not None and device_doc.finger_fast_mode != 0:
		params["fast-mode"] = device_doc.finger_fast_mode
	if device_doc.finger_image_quality is not None and device_doc.finger_image_quality != 0:
		params["image-quality"] = device_doc.finger_image_quality
	return _queue_config(device_doc, "6 - Finger Reader Parameters", params)


def push_palm_reader_parameters(device_doc):
	params = {}
	if device_doc.palm_security is not None and device_doc.palm_security != 0:
		params["security"] = device_doc.palm_security
	if device_doc.palm_matching_timeout:
		params["palm-matching-timeout"] = device_doc.palm_matching_timeout
	if device_doc.palm_temp_quality:
		params["palm-temp-quality"] = device_doc.palm_temp_quality.split(" - ")[0]
	return _queue_config(device_doc, "7 - Palm Reader Parameters", params)


def push_door_features(device_doc):
	params = {
		"allow-exit-when-locked": 1 if device_doc.allow_exit_when_locked else 0,
		"auto-relock": 1 if device_doc.auto_relock else 0,
		"asc-active": 1 if device_doc.asc_active else 0,
		"buzzer-mute": 1 if device_doc.buzzer_mute else 0,
		"door-sense-active": 1 if device_doc.door_sense_active else 0,
		"supervised": 1 if device_doc.supervised else 0,
		"exit-switch": 1 if device_doc.exit_switch else 0,
		"aux-output-enable": 1 if device_doc.aux_output_enable else 0,
		"greeting-msg-enable": 1 if device_doc.greeting_msg_enable else 0,
	}
	if device_doc.door_sense_active and device_doc.door_sense:
		params["door-sense"] = device_doc.door_sense.split(" - ")[0]
	if device_doc.duplicate_access_time_interval:
		params["duplicate-access-time-interval"] = device_doc.duplicate_access_time_interval
	if device_doc.greeting_msg_enable:
		for row in (device_doc.greeting_messages or []):
			slot = row.slot
			if not slot:
				continue
			if row.message:
				params[f"greeting-msg{slot}"] = row.message[:21]
			params[f"greeting-start-time-hh{slot}"] = row.start_hh or 0
			params[f"greeting-start-time-mm{slot}"] = row.start_mm or 0
			params[f"greeting-end-time-hh{slot}"] = row.end_hh or 0
			params[f"greeting-end-time-mm{slot}"] = row.end_mm or 0
	return _queue_config(device_doc, "8 - Door Features", params)


def push_system_timers(device_doc):
	params = {}
	field_map = {
		"alarm_ack_timer": "alarm-ack-timer",
		"idwt": "idwt",
		"multi_access_wait_timer": "multi-access-wait-timer",
		"palm_enroll_timeout": "palm-enroll-time-out",
		"pulse_time": "pulse-time",
		"auto_relock_timer": "auto-relock-timer",
	}
	for fieldname, api_key in field_map.items():
		val = device_doc.get(fieldname)
		if val:
			params[api_key] = val
	return _queue_config(device_doc, "9 - System Timers", params)


def push_ftp_server_config(device_doc):
	params = {
		# Inverted polarity per the manual: 0 = Enable auto upgrade.
		"auto-upgd": 0 if device_doc.ftp_auto_upgrade else 1,
	}
	if device_doc.ftp_url:
		params["ftp-url"] = device_doc.ftp_url[:253]
	if device_doc.ftp_username:
		params["ftp-user-name"] = device_doc.ftp_username[:40]
	if device_doc.ftp_password:
		params["ftp-pass"] = device_doc.get_password("ftp_password")[:40]
	if device_doc.ftp_upgrade_on:
		params["upgd-on"] = device_doc.ftp_upgrade_on.split(" - ")[0]
	return _queue_config(device_doc, "11 - FTP Server", params)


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

	# Only reset status back to "User Push Queued" the first time -- if
	# this employee is already Enrolled (or further along), re-pushing an
	# updated config (e.g. after changing a field) shouldn't blow away
	# that state and hide the Enrolled-only actions like Delete Credential.
	if access_doc.status == "Not Enrolled":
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


def _queue_user_command(access_doc, cmd_id_label, extra_params=None):
	"""Shared helper for the ad-hoc per-user commands below (Get/Set
	Credential, Delete All Credentials, Get Credential Count, Delete User,
	Get/Set User Photo). Unlike push_user_to_device/enroll_credential/
	delete_credential, these are standalone actions available any time
	regardless of the row's provisioning status — they don't change
	access_doc.status, since they're not steps in the linear
	push -> enroll flow."""
	employee = frappe.get_doc("COSEC Employee", access_doc.employee)
	params = {"user-id": employee.cosec_user_id}
	if extra_params:
		params.update(extra_params)

	command_row = frappe.new_doc("COSEC Command Queue")
	command_row.device = access_doc.device
	command_row.cmd_id = cmd_id_label
	command_row.parameters = frappe.as_json(params)
	command_row.insert(ignore_permissions=True)

	access_doc.last_command_queue = command_row.name
	access_doc.save(ignore_permissions=True)
	frappe.db.commit()
	return command_row.name


def get_credential(access_doc):
	cred_type_number = access_doc.cred_type.split(" - ")[0]
	return _queue_user_command(access_doc, "3 - Get Credential", {"cred-type": int(cred_type_number)})


def set_credential(access_doc):
	if not access_doc.set_credential_data:
		frappe.throw("Fill in 'Credential Template Data (base64)' before using Set Credential.")
	cred_type_number = access_doc.cred_type.split(" - ")[0]
	return _queue_user_command(access_doc, "4 - Set Credential", {
		"cred-type": int(cred_type_number),
		"finger-no": access_doc.finger_no or 1,
		"data-1": access_doc.set_credential_data,
	})


def delete_all_credentials(access_doc):
	"""Removes every credential (finger/palm/card/face) for this employee
	on this device -- functionally equivalent to un-enrolling entirely, so
	reset status back to 'Not Enrolled' the same way delete_user does,
	rather than relying on a queue-status confirmation that some devices
	never send."""
	result = _queue_user_command(access_doc, "5 - Delete All Credentials")
	access_doc.status = "Not Enrolled"
	access_doc.save(ignore_permissions=True)
	frappe.db.commit()
	return result


def get_credential_count(access_doc):
	return _queue_user_command(access_doc, "6 - Get Credential Count")


def delete_user(access_doc):
	"""Removes the employee entirely from the device. Reset status back to
	'Not Enrolled' -- without this, the employee's Employee Device Access
	record would keep showing a stale 'Enrolled' (or similar) status even
	though the user genuinely no longer exists on the device, and the
	Add/Update User button would misleadingly keep saying 'Update User'
	instead of correctly reverting to 'Add User'."""
	result = _queue_user_command(access_doc, "7 - Delete User")
	access_doc.status = "Not Enrolled"
	access_doc.save(ignore_permissions=True)
	frappe.db.commit()
	return result


def get_user_photo(access_doc):
	return _queue_user_command(access_doc, "8 - Get User Photo")


def set_user_photo(access_doc):
	if not access_doc.set_user_photo_data:
		frappe.throw("Fill in 'User Photo Data (base64)' before using Set User Photo.")
	return _queue_user_command(access_doc, "9 - Set User Photo", {"data-1": access_doc.set_user_photo_data})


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
