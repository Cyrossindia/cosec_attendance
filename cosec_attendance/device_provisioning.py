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
		for fieldname, key in (("dt_year", "year"), ("dt_month", "month"), ("dt_date", "date"),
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
	cred_type_number = access_doc.cred_type.split(" - ")[0]

	params = {
		"cred-type": int(cred_type_number),
		"user-id": employee.cosec_user_id,
		"finger-no": access_doc.enroll_finger_count or 1,
		"card-no": access_doc.enroll_card_count or 1,
		"palm-no": access_doc.enroll_palm_count or 1,
		"face-no": access_doc.enroll_face_count or 1,
	}
	if access_doc.enroll_format:
		params["format"] = access_doc.enroll_format.split(" - ")[0]

	# Smart Card write-back flags + values -- only meaningful when
	# cred-type = Smart Card (2), but harmless to include otherwise since
	# the device only writes to card format when that credential type is
	# actually being enrolled.
	w_flags = {
		"w_ref_user_id": "w-ref-user-id", "w_name": "w-name", "w_asc": "w-asc", "w_fc": "w-fc",
		"w_designation": "w-designation", "w_branch": "w-branch", "w_department": "w-department",
		"w_bg": "w-bg", "w_contact": "w-contact", "w_medical_history": "w-medical-history",
		"w_palm_template": "w-palm-template",
	}
	for fieldname, api_key in w_flags.items():
		if access_doc.get(fieldname):
			params[api_key] = 1
	if access_doc.w_fp_template:
		params["w-fp-template"] = access_doc.w_fp_template.split(" - ")[0]

	value_fields = {
		"card_write_name": "name", "card_write_designation": "designation",
		"card_write_branch": "branch", "card_write_department": "department",
		"card_write_bg": "bg", "card_write_contact": "contact",
		"card_write_medical_history": "medical-history",
	}
	for fieldname, api_key in value_fields.items():
		val = access_doc.get(fieldname)
		if val:
			params[api_key] = val

	command_row = frappe.new_doc("COSEC Command Queue")
	command_row.device = access_doc.device
	command_row.cmd_id = "1 - Enroll Credential"
	command_row.parameters = frappe.as_json(params)
	command_row.insert(ignore_permissions=True)

	access_doc.status = "Enroll Queued"
	access_doc.last_command_queue = command_row.name
	access_doc.save(ignore_permissions=True)
	frappe.db.commit()
	return command_row.name


def delete_credential(access_doc):
	"""Delete Credential (cmd-id 2) uses a SIMPLER cred-type set
	(1-Card/2-Finger/3-Palm/4-Face) than Enroll's -- see simple_cred_type."""
	employee = frappe.get_doc("COSEC Employee", access_doc.employee)

	command_row = frappe.new_doc("COSEC Command Queue")
	command_row.device = access_doc.device
	command_row.cmd_id = "2 - Delete Credential"
	cred_type_number = access_doc.simple_cred_type.split(" - ")[0]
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


def _queue_user_command(access_doc, cmd_id_label, extra_params=None, include_user_id=True):
	"""Shared helper for the ad-hoc per-user commands below. Unlike
	push_user_to_device/enroll_credential/delete_credential, these are
	standalone actions available any time regardless of the row's
	provisioning status."""
	params = {}
	if include_user_id:
		employee = frappe.get_doc("COSEC Employee", access_doc.employee)
		params["user-id"] = employee.cosec_user_id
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
	cred_type_number = access_doc.simple_cred_type.split(" - ")[0]
	index_field_map = {"1": "card-no", "2": "finger-no", "3": "palm-no", "4": "face-no"}
	index_key = index_field_map.get(cred_type_number, "finger-no")
	params = {"cred-type": int(cred_type_number), index_key: access_doc.get_credential_index or 0}
	if access_doc.get_compressed_palm:
		params["compressed-palm"] = 1
	if access_doc.get_format:
		params["format"] = access_doc.get_format.split(" - ")[0]
	return _queue_user_command(access_doc, "3 - Get Credential", params)


def set_credential(access_doc):
	if not access_doc.set_credential_data:
		frappe.throw("Fill in 'Template/Image Data (base64, data-1)' before using Set Credential.")
	cred_type_number = access_doc.simple_cred_type.split(" - ")[0]
	params = {
		"cred-type": int(cred_type_number),
		"finger-no": access_doc.set_finger_count or 1,
		"palm-no": access_doc.set_palm_count or 1,
		"face-no": access_doc.set_face_count or 1,
		"data-1": access_doc.set_credential_data,
	}
	if access_doc.set_card_1:
		params["card-1"] = access_doc.set_card_1
	if access_doc.set_card_2:
		params["card-2"] = access_doc.set_card_2
	if access_doc.set_compressed_palm:
		params["compressed-palm-1"] = 1
	return _queue_user_command(access_doc, "4 - Set Credential", params)


def delete_all_credentials(access_doc):
	"""Removes every credential of the selected type FOR ALL USERS on this
	device (per the manual, Delete All Credentials has no user-id
	parameter at all -- it's device-wide, not per-employee). Reset this
	row's status back to 'Not Enrolled' since this employee's credentials
	are certainly gone too, but be aware this command affects every other
	enrolled user on the device as well."""
	cred_type_number = access_doc.simple_cred_type.split(" - ")[0]
	result = _queue_user_command(access_doc, "5 - Delete All Credentials", {"cred-type": int(cred_type_number)}, include_user_id=False)
	access_doc.status = "Not Enrolled"
	access_doc.save(ignore_permissions=True)
	frappe.db.commit()
	return result


def get_credential_count(access_doc):
	cred_type_number = access_doc.simple_cred_type.split(" - ")[0]
	return _queue_user_command(access_doc, "6 - Get Credential Count", {"cred-type": int(cred_type_number)})


def delete_user(access_doc):
	"""Removes the employee entirely from the device. Reset status back to
	'Not Enrolled' -- without this, the Add/Update User button would keep
	misleadingly saying 'Update User' after the user genuinely no longer
	exists on the device."""
	result = _queue_user_command(access_doc, "7 - Delete User")
	access_doc.status = "Not Enrolled"
	access_doc.save(ignore_permissions=True)
	frappe.db.commit()
	return result


def get_user_photo(access_doc):
	photo_format_number = (access_doc.photo_format or "0 - jpeg").split(" - ")[0]
	return _queue_user_command(access_doc, "8 - Get User Photo", {"photo-format": int(photo_format_number)})


def set_user_photo(access_doc):
	if not access_doc.set_user_photo_data:
		frappe.throw("Fill in 'Photo Data (base64)' before using Set User Photo.")
	photo_format_number = (access_doc.photo_format or "0 - jpeg").split(" - ")[0]
	return _queue_user_command(access_doc, "9 - Set User Photo", {
		"photo-format": int(photo_format_number),
		"data": access_doc.set_user_photo_data,
	})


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
