# Copyright (c) 2026, COSEC Attendance and contributors
# For license information, please see license.txt
"""
Turns a COSEC Employee's User Configuration / command fields into the
right Config/Command Queue entries, so nobody has to hand-write the JSON
parameters. Merged into COSEC Employee directly (per COSEC's own native
design): the employee holds the shared config (VIP, PIN, cards, Enroll
settings, etc.), while the "Devices" child table (COSEC Employee Device
Assignment) holds the list of devices this employee is assigned to, each
with its own per-device status/ref-user-id/credential-type.

Every action below has a per-device function (takes employee_doc plus one
assignment_row) and an "_all_devices" bulk wrapper that loops over every
row in employee_doc.device_assignments -- this is what lets one click push
an employee's enrollment out to every device they're assigned to in one
go, instead of doing it one device at a time.
"""
import json
import random

import frappe


def _next_ref_user_id():
	"""8-digit numeric ref-user-id, unique across all COSEC Employee Device
	Assignment rows. Simple random-with-retry approach; fine at this app's scale."""
	for _ in range(20):
		candidate = f"{random.randint(0, 99999999):08d}"
		if not frappe.db.exists("COSEC Employee Device Assignment", {"ref_user_id": candidate}):
			return candidate
	frappe.throw("Could not generate a unique ref-user-id after 20 attempts.")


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
		params = {
			"year": now.year, "month": now.month, "date": now.day,
			"hour": now.hour, "minute": now.minute, "second": now.second,
		}
	else:
		params = {}
		for fieldname, key in (("dt_year", "year"), ("dt_month", "month"), ("dt_day", "date"),
		                        ("dt_hour", "hour"), ("dt_minute", "minute"), ("dt_second", "second")):
			val = device_doc.get(fieldname)
			if val:
				params[key] = val

	def _select_num(fieldname):
		val = device_doc.get(fieldname)
		return val.split(" - ")[0] if val else None

	for fieldname, key in (("dt_time_format", "time-format"),):
		val = _select_num(fieldname)
		if val is not None:
			params[key] = val
	if device_doc.dt_time_zone:
		params["time-zone"] = device_doc.dt_time_zone
	for fieldname, key in (("dt_update_mode", "update-mode"), ("dt_ntp_server_type", "ntp-server-type"), ("dt_ntp_server", "ntp-server")):
		val = _select_num(fieldname)
		if val is not None:
			params[key] = val
	if device_doc.dt_user_defined_ntp:
		params["user-defined-ntp"] = device_doc.dt_user_defined_ntp[:40]

	dst_val = _select_num("dt_dst_enable")
	if dst_val is not None:
		params["dst-enable"] = dst_val
	if dst_val and dst_val != "0":
		for fieldname, key in (("fwd_month", "fwd-month"), ("fwd_week", "fwd-week"), ("fwd_day", "fwd-day"),
		                        ("rev_month", "rev-month"), ("rev_week", "rev-week"), ("rev_day", "rev-day")):
			val = _select_num(fieldname)
			if val is not None:
				params[key] = val
		for fieldname, key in (("fwd_date", "fwd-date"), ("fwd_time_hh", "fwd-time-hh"), ("fwd_time_mm", "fwd-time-mm"),
		                        ("rev_date", "rev-date"), ("rev_time_hh", "rev-time-hh"), ("rev_time_mm", "rev-time-mm"),
		                        ("dst_duration_hh", "duration-hh"), ("dst_duration_mm", "duration-mm")):
			val = device_doc.get(fieldname)
			if val:
				params[key] = val

	return _queue_config(device_doc, "1 - Date & Time", params)


def push_device_basic_config(device_doc):
	def _select_num(fieldname):
		val = device_doc.get(fieldname)
		return val.split(" - ")[0] if val else None

	params = {}
	if device_doc.device_name:
		params["name"] = device_doc.device_name[:30]
	app_val = _select_num("basic_app")
	if app_val is not None:
		params["app"] = app_val
	if device_doc.basic_asc_code:
		params["asc-code"] = device_doc.basic_asc_code
	if device_doc.basic_max_fingers:
		params["max-fingers"] = device_doc.basic_max_fingers
	if device_doc.basic_max_palms:
		params["max-palms"] = device_doc.basic_max_palms
	if device_doc.basic_max_faces:
		params["max-faces"] = device_doc.basic_max_faces
	params["generate-invalid-user-events"] = 1 if device_doc.basic_generate_invalid_user_events else 0
	params["generate-exit-switch-events"] = 1 if device_doc.basic_generate_exit_switch_events else 0
	params["mifare-custom-key-enable"] = 1 if device_doc.basic_mifare_custom_key_enable else 0
	if device_doc.basic_mifare_custom_key:
		params["mifare-custom-key"] = device_doc.basic_mifare_custom_key
	params["hid-iclass-custom-key-enable"] = 1 if device_doc.basic_hid_iclass_custom_key_enable else 0
	if device_doc.basic_hid_iclass_custom_key:
		params["hid-iclass-custom-key"] = device_doc.basic_hid_iclass_custom_key
	params["card-custom-key-auto-update"] = 1 if device_doc.basic_card_custom_key_auto_update else 0
	finger_format_val = _select_num("basic_finger_format")
	if finger_format_val is not None:
		params["finger-format"] = finger_format_val
	params["manual-door-mode-selection"] = 1 if device_doc.basic_manual_door_mode_selection else 0
	return _queue_config(device_doc, "2 - Device Basic Config", params)


def push_function_key_config(device_doc):
	params = {}
	for fieldname, key in (("fkey_f1", "F1"), ("fkey_f2", "F2"), ("fkey_f3", "F3"), ("fkey_f4", "F4")):
		val = device_doc.get(fieldname)
		if val:
			params[key] = val.split(" - ")[0]
	return _queue_config(device_doc, "3 - Function Key Config", params)


def push_enrollment_options(device_doc):
	def _select_num(fieldname):
		val = device_doc.get(fieldname)
		return val.split(" - ")[0] if val else None

	params = {"enroll-on-device": 1 if device_doc.enroll_on_device else 0}
	for fieldname, key in (("enroll_using", "enroll-using"), ("temp_per_finger", "temp-per-finger"), ("enroll_mode", "enroll-mode")):
		val = _select_num(fieldname)
		if val is not None:
			params[key] = val
	for fieldname, key in (("enroll_finger_count", "enroll-finger-count"), ("enroll_palm_count", "enroll-palm-count"),
	                        ("enroll_card_count", "enroll-card-count")):
		val = device_doc.get(fieldname)
		if val:
			params[key] = val
	params["enroll-mode-adaptive"] = 1 if device_doc.enroll_mode_adaptive else 0
	return _queue_config(device_doc, "4 - Enrollment Options", params)


def push_reader_parameters(device_doc):
	def _select_num(fieldname):
		val = device_doc.get(fieldname)
		return val.split(" - ")[0] if val else None

	params = {}
	for fieldname, key in (("reader1", "reader1"), ("reader2", "reader2"), ("reader3", "reader3"),
	                        ("door_access_mode", "door-access-mode"), ("door_entry_exit_mode", "door-entry-exit-mode"),
	                        ("reader_access_mode", "reader-access-mode"), ("reader_entry_exit_mode", "reader-entry-exit-mode")):
		val = _select_num(fieldname)
		if val is not None:
			params[key] = val
	if device_doc.tag_re_detect_delay:
		params["tag-re-detect-delay"] = device_doc.tag_re_detect_delay
	return _queue_config(device_doc, "5 - Reader Parameters", params)


def push_finger_reader_parameters(device_doc):
	def _select_num(fieldname):
		val = device_doc.get(fieldname)
		return val.split(" - ")[0] if val else None

	params = {}
	for fieldname, key in (("finger_security", "security"), ("finger_lighting_cond", "lighting-cond"),
	                        ("finger_sensitivity", "sensitivity"), ("finger_fast_mode", "fast-mode"),
	                        ("finger_image_quality", "image-quality")):
		val = _select_num(fieldname)
		if val is not None:
			params[key] = val
	return _queue_config(device_doc, "6 - Finger Reader Parameters", params)


def push_door_features(device_doc):
	def _select_num(fieldname):
		val = device_doc.get(fieldname)
		return val.split(" - ")[0] if val else None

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
	if device_doc.door_sense_active:
		val = _select_num("door_sense")
		if val is not None:
			params["door-sense"] = val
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
		"alarm_ack_timer": "alarm-ack-timer", "idwt": "idwt",
		"multi_access_wait_timer": "multi-access-wait-timer",
		"palm_enroll_timeout": "palm-enroll-time-out", "pulse_time": "pulse-time",
		"auto_relock_timer": "auto-relock-timer",
	}
	for fieldname, api_key in field_map.items():
		val = device_doc.get(fieldname)
		if val:
			params[api_key] = val
	return _queue_config(device_doc, "9 - System Timers", params)


def push_ftp_server_config(device_doc):
	def _select_num(fieldname):
		val = device_doc.get(fieldname)
		return val.split(" - ")[0] if val else None

	params = {"auto-upgd": 0 if device_doc.ftp_auto_upgrade else 1}
	if device_doc.ftp_url:
		params["ftp-url"] = device_doc.ftp_url[:253]
	if device_doc.ftp_username:
		params["ftp-user-name"] = device_doc.ftp_username[:40]
	if device_doc.ftp_password:
		params["ftp-pass"] = device_doc.get_password("ftp_password")[:40]
	val = _select_num("ftp_upgrade_on")
	if val is not None:
		params["upgd-on"] = val
	return _queue_config(device_doc, "11 - FTP Server", params)


def enable_face_recognition(device_doc):
	"""Queues config-id 12 (Face Parameters) — a DEVICE-level setting, not
	per-employee, that turns the face-recognition subsystem on at all.
	NOTE the polarity here is the OPPOSITE of config-id 10's enable-fr:
	  config-id 10 (per-user):   0 = Enable, 1 = Disable
	  config-id 12 (per-device): 0 = Disable, 1 = Enable
	Builds the full payload from COSEC Device's structured Face Parameters
	fields, matching the manual's field table exactly.
	"""
	def _select_num(fieldname):
		val = device_doc.get(fieldname)
		return val.split(" - ")[0] if val else None

	params = {"enable-fr": 1}
	cap_mode = _select_num("capturing_mode")
	if cap_mode is not None:
		params["capturing-mode"] = cap_mode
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
	if device_doc.access_via_qr:
		params["access-via-qr"] = 1

	return _queue_config(device_doc, "12 - Face Parameters (ARGO FACE only)", params)


# ---------------------------------------------------------------------------
# DEVICE COMMAND button group — 13 simple device-level commands. All of
# these take NO parameters beyond cmd-id itself per the manual (confirmed
# directly, each command's "Get Command Response Fields" table lists only
# cmd-id) -- so each is just a one-line queue call.
# ---------------------------------------------------------------------------
def _queue_device_command(device_doc, cmd_id_label):
	command_row = frappe.new_doc("COSEC Command Queue")
	command_row.device = device_doc.name
	command_row.cmd_id = cmd_id_label
	command_row.parameters = frappe.as_json({})
	command_row.insert(ignore_permissions=True)
	frappe.db.commit()
	return command_row.name


def clear_alarm(device_doc):
	return _queue_device_command(device_doc, "10 - Clear Alarm")


def acknowledge_alarm(device_doc):
	return _queue_device_command(device_doc, "11 - Acknowledge Alarm")


def lock_door(device_doc):
	return _queue_device_command(device_doc, "12 - Lock Door")


def unlock_door(device_doc):
	return _queue_device_command(device_doc, "13 - Unlock Door")


def normalize_door(device_doc):
	return _queue_device_command(device_doc, "14 - Normalize Door")


def open_door(device_doc):
	return _queue_device_command(device_doc, "15 - Open Door")


def get_current_event_seq_no(device_doc):
	return _queue_device_command(device_doc, "16 - Get Current Event Seq No")


def default_device(device_doc):
	return _queue_device_command(device_doc, "17 - Default Device")


def reboot_device(device_doc):
	return _queue_device_command(device_doc, "18 - Reboot Device")


def activate_aux_relay(device_doc):
	return _queue_device_command(device_doc, "19 - Activate Aux Relay")


def deactivate_aux_relay(device_doc):
	return _queue_device_command(device_doc, "20 - Deactivate Aux Relay")


def firmware_upgrade(device_doc):
	return _queue_device_command(device_doc, "21 - Firmware Upgrade")


def get_user_count(device_doc):
	return _queue_device_command(device_doc, "22 - Get User Count")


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


def push_user_to_device(employee_doc, assignment_row):
	"""Pushes User Configuration (config-id 10) for one employee to ONE
	assigned device. employee_doc holds the shared config fields (VIP,
	PIN, cards, validity, etc.) -- the same values apply no matter which
	device they're pushed to. assignment_row (a COSEC Employee Device
	Assignment child row) holds the device + cred_type + ref_user_id."""
	if not employee_doc.cosec_user_id:
		frappe.throw(f"{employee_doc.name} has no COSEC User ID set — set that before pushing to a device.")

	if not assignment_row.ref_user_id:
		assignment_row.ref_user_id = _next_ref_user_id()

	params = {
		"ref-user-id": assignment_row.ref_user_id,
		"user-id": employee_doc.cosec_user_id,
		"name": (employee_doc.employee_name or "")[:15],
		"user-active": 1 if employee_doc.user_active else 0,
		"vip": 1 if employee_doc.vip else 0,
		# Inverted polarity per the manual: 0 = Enable, 1 = Disable.
		"enable-fr": 0 if employee_doc.enable_face_recognition else 1,
	}
	if employee_doc.user_group is not None and employee_doc.user_group != 0:
		params["user-group"] = employee_doc.user_group
	if employee_doc.user_pin:
		params["user-pin"] = employee_doc.user_pin
	if employee_doc.by_pass_finger:
		params["by-pass-finger"] = 1
	if employee_doc.by_pass_palm:
		params["by-pass-palm"] = 1
	if employee_doc.card_1:
		params["card-1"] = employee_doc.card_1
	if employee_doc.card_2:
		params["card-2"] = employee_doc.card_2
	if employee_doc.validity_enable:
		params["validity-enable"] = 1
		if employee_doc.validity_date:
			d = frappe.utils.getdate(employee_doc.validity_date)
			params["validity-date-dd"] = d.day
			params["validity-date-mm"] = d.month
			params["validity-date-yyyy"] = d.year
	if employee_doc.dob_enable:
		params["dob-enable"] = 0  # same inverted style as enable-fr per the manual
		if employee_doc.dob:
			d = frappe.utils.getdate(employee_doc.dob)
			params["dob-dd"] = d.day
			params["dob-mm"] = d.month
			params["dob-yyyy"] = d.year

	if employee_doc.advanced_parameters_json:
		try:
			override = json.loads(employee_doc.advanced_parameters_json)
			params.update(override)
		except (json.JSONDecodeError, TypeError):
			frappe.throw("Advanced Parameters (JSON) is not valid JSON — fix or clear it before pushing.")

	config_row = frappe.new_doc("COSEC Config Queue")
	config_row.device = assignment_row.device
	config_row.config_id = "10 - User Configuration"
	config_row.parameters = frappe.as_json(params)
	config_row.insert(ignore_permissions=True)

	if assignment_row.status == "Not Enrolled":
		assignment_row.status = "User Push Queued"
	assignment_row.last_config_queue = config_row.name
	frappe.db.commit()
	return config_row.name


def enroll_credential(employee_doc, assignment_row):
	cred_type_number = employee_doc.cred_type.split(" - ")[0]

	params = {
		"cred-type": int(cred_type_number),
		"user-id": employee_doc.cosec_user_id,
		"finger-no": employee_doc.enroll_finger_count or 1,
		"card-no": employee_doc.enroll_card_count or 1,
		"palm-no": employee_doc.enroll_palm_count or 1,
		"face-no": employee_doc.enroll_face_count or 1,
	}
	if employee_doc.enroll_format:
		params["format"] = employee_doc.enroll_format.split(" - ")[0]

	w_flags = {
		"w_ref_user_id": "w-ref-user-id", "w_name": "w-name", "w_asc": "w-asc", "w_fc": "w-fc",
		"w_designation": "w-designation", "w_branch": "w-branch", "w_department": "w-department",
		"w_bg": "w-bg", "w_contact": "w-contact", "w_medical_history": "w-medical-history",
		"w_palm_template": "w-palm-template",
	}
	for fieldname, api_key in w_flags.items():
		if employee_doc.get(fieldname):
			params[api_key] = 1
	if employee_doc.w_fp_template:
		params["w-fp-template"] = employee_doc.w_fp_template.split(" - ")[0]

	value_fields = {
		"card_write_name": "name", "card_write_designation": "designation",
		"card_write_branch": "branch", "card_write_department": "department",
		"card_write_bg": "bg", "card_write_contact": "contact",
		"card_write_medical_history": "medical-history",
	}
	for fieldname, api_key in value_fields.items():
		val = employee_doc.get(fieldname)
		if val:
			params[api_key] = val

	command_row = frappe.new_doc("COSEC Command Queue")
	command_row.device = assignment_row.device
	command_row.cmd_id = "1 - Enroll Credential"
	command_row.parameters = frappe.as_json(params)
	command_row.insert(ignore_permissions=True)

	assignment_row.status = "Enroll Queued"
	assignment_row.last_command_queue = command_row.name
	frappe.db.commit()
	return command_row.name


def delete_credential(employee_doc, assignment_row):
	"""Uses assignment_row.cred_type (the simpler 1-Card/2-Finger/3-Palm/
	4-Face set) -- distinct from employee_doc.cred_type (Enroll's own,
	richer set) since Delete Credential's cred-type table differs per the
	manual."""
	command_row = frappe.new_doc("COSEC Command Queue")
	command_row.device = assignment_row.device
	command_row.cmd_id = "2 - Delete Credential"
	cred_type_number = employee_doc.simple_cred_type.split(" - ")[0]
	command_row.parameters = frappe.as_json({
		"cred-type": int(cred_type_number),
		"user-id": employee_doc.cosec_user_id,
	})
	command_row.insert(ignore_permissions=True)

	assignment_row.status = "Delete Queued"
	assignment_row.last_command_queue = command_row.name
	frappe.db.commit()
	return command_row.name


def _queue_user_command(employee_doc, assignment_row, cmd_id_label, extra_params=None, include_user_id=True):
	params = {}
	if include_user_id:
		params["user-id"] = employee_doc.cosec_user_id
	if extra_params:
		params.update(extra_params)

	command_row = frappe.new_doc("COSEC Command Queue")
	command_row.device = assignment_row.device
	command_row.cmd_id = cmd_id_label
	command_row.parameters = frappe.as_json(params)
	command_row.insert(ignore_permissions=True)

	assignment_row.last_command_queue = command_row.name
	frappe.db.commit()
	return command_row.name


def get_credential(employee_doc, assignment_row):
	cred_type_number = employee_doc.simple_cred_type.split(" - ")[0]
	index_field_map = {"1": "card-no", "2": "finger-no", "3": "palm-no", "4": "face-no"}
	index_key = index_field_map.get(cred_type_number, "finger-no")
	params = {"cred-type": int(cred_type_number), index_key: employee_doc.get_credential_index or 0}
	if employee_doc.get_compressed_palm:
		params["compressed-palm"] = 1
	if employee_doc.get_format:
		params["format"] = employee_doc.get_format.split(" - ")[0]
	return _queue_user_command(employee_doc, assignment_row, "3 - Get Credential", params)


def set_credential(employee_doc, assignment_row):
	if not employee_doc.set_credential_data:
		frappe.throw("Fill in 'Template/Image Data (base64, data-1)' before using Set Credential.")
	cred_type_number = employee_doc.simple_cred_type.split(" - ")[0]
	params = {
		"cred-type": int(cred_type_number),
		"finger-no": employee_doc.set_finger_count or 1,
		"palm-no": employee_doc.set_palm_count or 1,
		"face-no": employee_doc.set_face_count or 1,
		"data-1": employee_doc.set_credential_data,
	}
	if employee_doc.set_card_1:
		params["card-1"] = employee_doc.set_card_1
	if employee_doc.set_card_2:
		params["card-2"] = employee_doc.set_card_2
	if employee_doc.set_compressed_palm:
		params["compressed-palm-1"] = 1
	return _queue_user_command(employee_doc, assignment_row, "4 - Set Credential", params)


def delete_all_credentials(employee_doc, assignment_row):
	"""Removes every credential of the selected type FOR ALL USERS on this
	one assigned device (per the manual, this command has no user-id
	parameter -- it's device-wide, not per-employee, even though it's
	triggered from this employee's record)."""
	cred_type_number = employee_doc.simple_cred_type.split(" - ")[0]
	result = _queue_user_command(employee_doc, assignment_row, "5 - Delete All Credentials",
	                              {"cred-type": int(cred_type_number)}, include_user_id=False)
	assignment_row.status = "Not Enrolled"
	frappe.db.commit()
	return result


def get_credential_count(employee_doc, assignment_row):
	cred_type_number = employee_doc.simple_cred_type.split(" - ")[0]
	return _queue_user_command(employee_doc, assignment_row, "6 - Get Credential Count", {"cred-type": int(cred_type_number)})


def delete_user(employee_doc, assignment_row):
	result = _queue_user_command(employee_doc, assignment_row, "7 - Delete User")
	assignment_row.status = "Not Enrolled"
	frappe.db.commit()
	return result


def get_user_photo(employee_doc, assignment_row):
	photo_format_number = (employee_doc.photo_format or "0 - jpeg").split(" - ")[0]
	return _queue_user_command(employee_doc, assignment_row, "8 - Get User Photo", {"photo-format": int(photo_format_number)})


def set_user_photo(employee_doc, assignment_row):
	if not employee_doc.set_user_photo_data:
		frappe.throw("Fill in 'Photo Data (base64)' before using Set User Photo.")
	photo_format_number = (employee_doc.photo_format or "0 - jpeg").split(" - ")[0]
	return _queue_user_command(employee_doc, assignment_row, "9 - Set User Photo", {
		"photo-format": int(photo_format_number),
		"data": employee_doc.set_user_photo_data,
	})


# ---------------------------------------------------------------------------
# Bulk "run on every assigned device" wrappers -- these are what the
# COSEC Employee buttons actually call. Looping here, rather than making
# the caller loop, means the whole employee doc is saved ONCE at the end
# (all assignment_row status/queue-link updates included), not once per
# device -- avoiding repeated save-conflict risk on a doc with many rows.
# ---------------------------------------------------------------------------
def _run_on_all_assignments(employee_doc, single_device_fn):
	if not employee_doc.device_assignments:
		frappe.throw("This employee has no assigned devices yet — add at least one row under the Devices tab first.")

	succeeded = 0
	errors = []
	for row in employee_doc.device_assignments:
		try:
			single_device_fn(employee_doc, row)
			succeeded += 1
		except Exception:
			errors.append(f"{row.device}: {frappe.get_traceback()}")

	employee_doc.save(ignore_permissions=True)
	frappe.db.commit()
	return succeeded, errors


def push_user_to_all_devices(employee_doc):
	return _run_on_all_assignments(employee_doc, push_user_to_device)


def enroll_credential_all_devices(employee_doc):
	return _run_on_all_assignments(employee_doc, enroll_credential)


def delete_credential_all_devices(employee_doc):
	return _run_on_all_assignments(employee_doc, delete_credential)


def get_credential_all_devices(employee_doc):
	return _run_on_all_assignments(employee_doc, get_credential)


def set_credential_all_devices(employee_doc):
	return _run_on_all_assignments(employee_doc, set_credential)


def delete_all_credentials_all_devices(employee_doc):
	return _run_on_all_assignments(employee_doc, delete_all_credentials)


def get_credential_count_all_devices(employee_doc):
	return _run_on_all_assignments(employee_doc, get_credential_count)


def delete_user_all_devices(employee_doc):
	return _run_on_all_assignments(employee_doc, delete_user)


def get_user_photo_all_devices(employee_doc):
	return _run_on_all_assignments(employee_doc, get_user_photo)


def set_user_photo_all_devices(employee_doc):
	return _run_on_all_assignments(employee_doc, set_user_photo)


def sync_status_from_queue_updates():
	"""Flips a COSEC Employee Device Assignment row's status forward once
	its queued entry has genuinely reached the device. Queries the child
	table directly (it's a real table of its own) rather than loading
	every parent COSEC Employee doc, and uses update_modified=False since
	these are routine status fields, not something needing conflict
	protection against a concurrent editor."""
	for row in frappe.get_all("COSEC Employee Device Assignment", filters={"status": "User Push Queued"}, fields=["name", "last_config_queue"]):
		if row.last_config_queue and frappe.db.get_value("COSEC Config Queue", row.last_config_queue, "status") in ("Sent", "Done"):
			frappe.db.set_value("COSEC Employee Device Assignment", row.name, "status", "User Pushed", update_modified=False)

	for row in frappe.get_all("COSEC Employee Device Assignment", filters={"status": "Enroll Queued"}, fields=["name", "last_command_queue"]):
		if row.last_command_queue and frappe.db.get_value("COSEC Command Queue", row.last_command_queue, "status") in ("Sent", "Done"):
			frappe.db.set_value("COSEC Employee Device Assignment", row.name, "status", "Enrolled", update_modified=False)

	for row in frappe.get_all("COSEC Employee Device Assignment", filters={"status": "Delete Queued"}, fields=["name", "last_command_queue"]):
		if row.last_command_queue and frappe.db.get_value("COSEC Command Queue", row.last_command_queue, "status") in ("Sent", "Done"):
			frappe.db.set_value("COSEC Employee Device Assignment", row.name, "status", "Not Enrolled", update_modified=False)

	frappe.db.commit()


def restore_credential(credential_doc):
	"""Re-pushes a single previously-captured template (from
	COSEC Credential.template_data) to the device it was originally
	enrolled on, via Set Credential. Use this after a device factory-reset
	or replacement -- no physical re-enrollment needed, as long as the
	template was captured here when it was originally enrolled."""
	if not credential_doc.template_data:
		frappe.throw(
			f"{credential_doc.name} has no stored template_data — it may have been captured before "
			"the Enroll-response capture fix, or this credential type doesn't return template data "
			"(e.g. Card). Nothing to restore."
		)
	if not credential_doc.enrolled_on_device:
		frappe.throw("This credential has no 'Enrolled On Device' set — cannot determine where to restore it to.")

	employee = frappe.get_doc("COSEC Employee", credential_doc.employee)
	cred_type_number = credential_doc.cred_type.split(" - ")[0]

	command_row = frappe.new_doc("COSEC Command Queue")
	command_row.device = credential_doc.enrolled_on_device
	command_row.cmd_id = "4 - Set Credential"
	command_row.parameters = frappe.as_json({
		"cred-type": int(cred_type_number),
		"user-id": employee.cosec_user_id,
		"finger-no": 1, "palm-no": 1, "face-no": 1,
		"data-1": credential_doc.template_data,
	})
	command_row.insert(ignore_permissions=True)
	frappe.db.commit()
	return command_row.name


def restore_all_credentials(device_doc):
	"""Bulk disaster-recovery: re-pushes EVERY employee's stored credential
	template to this device via Set Credential, for every employee who has
	a COSEC Employee Device Assignment row pointing at this device.
	Intended for the scenario the user described: device gets
	factory-defaulted (via Default Device, or physically), and rather than
	re-enrolling every employee in person, previously-captured templates
	are pushed back automatically.

	Returns (queued_count, skipped_count, skipped_reasons).
	"""
	assignment_rows = frappe.get_all(
		"COSEC Employee Device Assignment",
		filters={"device": device_doc.name},
		fields=["name", "parent as employee", "cred_type"],
	)

	queued = 0
	skipped = []
	for row in assignment_rows:
		credential_name = frappe.db.get_value(
			"COSEC Credential",
			{"employee": row.employee, "enrolled_on_device": device_doc.name, "status": "Active"},
			"name",
			order_by="last_synced desc",
		)
		if not credential_name:
			skipped.append(f"{row.employee}: no stored credential found")
			continue
		credential_doc = frappe.get_doc("COSEC Credential", credential_name)
		if not credential_doc.template_data:
			skipped.append(f"{row.employee}: stored credential has no template_data")
			continue
		try:
			restore_credential(credential_doc)
			queued += 1
		except Exception:
			skipped.append(f"{row.employee}: {frappe.get_traceback()}")

	return queued, len(skipped), skipped

