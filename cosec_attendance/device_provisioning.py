# Copyright (c) 2026, COSEC Attendance and contributors
# For license information, please see license.txt
"""
Turns a COSEC Employee's User Configuration fields (and click-time dialog
parameters, for commands) into the right Config/Command Queue entries, so
nobody has to hand-write the JSON parameters. Merged into COSEC Employee
directly (per COSEC's own native design): the employee holds the shared
User Configuration (VIP, PIN, cards, etc.), while the "Devices" child table
(COSEC Employee Device Assignment) holds the list of devices this employee
is assigned to (device, status, restrict_access, restrict_attendance only
-- no per-device credential type/ref-user-id/queue links; a single shared
cosec_ref_user_id is used for every device).

Two different interaction models, by design:
  - push_user_to_device / push_user_to_all_devices: a pure API push with
    no physical constraint, so "push to every assigned device in one
    click" makes sense and is the only mode offered.
  - Enroll/Get/Set/Delete Credential, Get/Set User Photo: these involve a
    physical action at ONE specific device (a person can only stand in
    front of one device at a time), so each takes explicit device/
    credential-type parameters chosen in a dialog at click time, rather
    than looping over every assigned device blindly. Delete All
    Credentials is the one exception -- it's device-wide by definition
    (no user-id parameter at all per the manual), so it still loops every
    assigned device automatically.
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
	for fieldname, key in (("enroll_finger_count", "enroll-finger-count"),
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
		"pulse_time": "pulse-time",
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


def _get_assignment_row(employee_doc, device):
	for row in employee_doc.device_assignments:
		if row.device == device:
			return row
	frappe.throw(f"{device} is not in this employee's assigned devices list.")


def _uses_xml_format(device_name):
	"""Auto-detect response format from the device's own type -- ARGO FACE
	(device_type 8) must use XML per the manual; everything else uses text.
	No need to ask the user for this in any dialog."""
	device_type = frappe.db.get_value("COSEC Device", device_name, "device_type") or ""
	return device_type.startswith("8 -")


def push_user_to_device(employee_doc, assignment_row):
	"""Pushes User Configuration (config-id 10) for one employee to ONE
	assigned device. Uses the employee's single shared cosec_ref_user_id
	(same ID sent to every assigned device) rather than a per-device ID,
	since ref-user-id no longer lives on the (simplified) assignment row."""
	if not employee_doc.cosec_user_id:
		frappe.throw(f"{employee_doc.name} has no COSEC User ID set — set that before pushing to a device.")

	if not employee_doc.cosec_ref_user_id:
		employee_doc.cosec_ref_user_id = _next_ref_user_id()

	params = {
		"ref-user-id": employee_doc.cosec_ref_user_id,
		"user-id": employee_doc.cosec_user_id,
		"name": (employee_doc.employee_name or "")[:15],
		"user-active": 1 if employee_doc.user_active else 0,
		"vip": 1 if employee_doc.vip else 0,
		# Inverted per LIVE-TESTED evidence: ticking "Enable Face Recognition"
		# was disabling FR on the device and vice versa -- swapped from the
		# manual's documented polarity (0=Enable/1=Disable) to match actual
		# observed device behavior.
		"enable-fr": 1 if employee_doc.enable_face_recognition else 0,
	}
	if employee_doc.user_group is not None and employee_doc.user_group != 0:
		params["user-group"] = employee_doc.user_group

	# ALWAYS send user-pin explicitly (even blank), rather than omitting the
	# key when empty -- omitting it left the device holding onto its old
	# PIN value instead of clearing it, per live testing.
	params["user-pin"] = employee_doc.user_pin or ""

	if employee_doc.by_pass_finger:
		params["by-pass-finger"] = 1
	if employee_doc.card_1:
		params["card-1"] = employee_doc.card_1
	if employee_doc.card_2:
		params["card-2"] = employee_doc.card_2

	# ALWAYS send validity-enable explicitly (0 or 1), rather than only
	# sending it when ON -- omitting it when turned OFF left the device's
	# validity setting stuck enabled, per live testing.
	params["validity-enable"] = 1 if employee_doc.validity_enable else 0
	if employee_doc.validity_enable and employee_doc.validity_date:
		d = frappe.utils.getdate(employee_doc.validity_date)
		params["validity-date-dd"] = d.day
		params["validity-date-mm"] = d.month
		params["validity-date-yyyy"] = d.year

	params["dob-enable"] = 0 if employee_doc.dob_enable else 1  # same inverted style as enable-fr per the manual
	if employee_doc.dob_enable and employee_doc.dob:
		d = frappe.utils.getdate(employee_doc.dob)
		params["dob-dd"] = d.day
		params["dob-mm"] = d.month
		params["dob-yyyy"] = d.year

	config_row = frappe.new_doc("COSEC Config Queue")
	config_row.device = assignment_row.device
	config_row.config_id = "10 - User Configuration"
	config_row.parameters = frappe.as_json(params)
	config_row.insert(ignore_permissions=True)

	if assignment_row.status == "Not Enrolled":
		assignment_row.status = "User Push Queued"
	frappe.db.commit()
	return config_row.name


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


# ---------------------------------------------------------------------------
# Dialog-driven commands: each takes explicit parameters chosen at click
# time (device, credential type, etc.) rather than reading from persistent
# doctype fields -- physically enrolling one person can only happen at one
# device at a time, so a "do this on every device at once" button doesn't
# make sense for Enroll/Get/Set/Delete Credential the way it does for the
# User Configuration push (a pure API action with no physical constraint).
# ---------------------------------------------------------------------------

def enroll_credential(employee_doc, device, cred_type, count=1):
	"""cred_type here is Enroll's own richer set: 1-Read-Only Card,
	2-Smart Card, 3-Finger, 4-Face (Palm removed). Response format is
	auto-detected from the device -- never asked in the dialog."""
	assignment_row = _get_assignment_row(employee_doc, device)
	cred_type_number = cred_type.split(" - ")[0]

	params = {
		"cred-type": int(cred_type_number),
		"user-id": employee_doc.cosec_user_id,
	}
	# Only the count relevant to the chosen credential type is meaningful;
	# send it under whichever key matches.
	count_key = {"1": "card-no", "2": "card-no", "3": "finger-no", "6": "face-no"}.get(cred_type_number, "finger-no")
	params[count_key] = count or 1
	if _uses_xml_format(device):
		params["format"] = 1

	command_row = frappe.new_doc("COSEC Command Queue")
	command_row.device = device
	command_row.cmd_id = "1 - Enroll Credential"
	command_row.parameters = frappe.as_json(params)
	command_row.insert(ignore_permissions=True)

	assignment_row.status = "Enroll Queued"
	employee_doc.save(ignore_permissions=True)
	frappe.db.commit()
	return command_row.name


def get_credential(employee_doc, device, cred_type):
	"""Pulls the credential template FROM the device and stores it directly
	on this COSEC Employee record's Finger/Face template fields (or
	Card 1/2), via push_api.py's updatecmd() handling."""
	cred_type_number = cred_type.split(" - ")[0]
	# Uses the SIMPLE cred-type set (1-Card, 2-Finger, 4-Face), same as
	# Delete/Set/Delete All/Get Count -- different numbering from Enroll's
	# own set (which uses 3 for Finger, 6 for Face).
	index_field_map = {"1": "card-no", "2": "finger-no", "4": "face-no"}
	index_key = index_field_map.get(cred_type_number, "finger-no")
	params = {"cred-type": int(cred_type_number), index_key: 0}  # 0 = all

	# CRITICAL per the manual: "For Face Credentials only format=1 (xml) is
	# supported... if argument is not passed or is plain text, then
	# failure response will be sent." Confirmed via live testing --
	# omitting this caused an explicit status=0 failure from the device.
	if cred_type_number == "4":
		params["format"] = 1

	command_row = frappe.new_doc("COSEC Command Queue")
	command_row.device = device
	command_row.cmd_id = "3 - Get Credential"
	command_row.parameters = frappe.as_json({"user-id": employee_doc.cosec_user_id, **params})
	command_row.insert(ignore_permissions=True)
	frappe.db.commit()
	return command_row.name


def set_credential(employee_doc, device, cred_type):
	"""Pushes the employee's already-stored template/card value(s) TO the
	chosen device -- the reverse direction of Get Credential / Enroll.
	Reads directly from COSEC Employee's finger_templates/face_templates
	child tables (or card_1/card_2), sending every stored slot in one Set
	Credential command (its own spec supports multiple data-N fields)."""
	cred_type_number = cred_type.split(" - ")[0]

	command_row = frappe.new_doc("COSEC Command Queue")
	command_row.device = device
	command_row.cmd_id = "4 - Set Credential"
	params = {
		"cred-type": int(cred_type_number),
		"user-id": employee_doc.cosec_user_id,
	}

	if cred_type_number == "2":  # Finger
		if not employee_doc.finger_templates:
			frappe.throw("No stored Finger templates found for this employee — use Get Credential or Enroll first.")
		params["finger-no"] = len(employee_doc.finger_templates)
		for row in employee_doc.finger_templates:
			params[f"data-{row.slot_no}"] = row.template_data
	elif cred_type_number == "4":  # Face
		if not employee_doc.face_templates:
			frappe.throw("No stored Face templates found for this employee — use Get Credential or Enroll first.")
		params["face-no"] = len(employee_doc.face_templates)
		for row in employee_doc.face_templates:
			params[f"data-{row.slot_no}"] = row.template_data
	elif cred_type_number == "1":  # Card
		if not employee_doc.card_1:
			frappe.throw("No stored Card value found for this employee (Card 1 is blank) — enroll a card first.")
		params["card-1"] = employee_doc.card_1
		if employee_doc.card_2:
			params["card-2"] = employee_doc.card_2
	else:
		frappe.throw(f"Unsupported credential type for Set Credential: {cred_type}")

	command_row.parameters = frappe.as_json(params)
	command_row.insert(ignore_permissions=True)
	frappe.db.commit()
	return command_row.name


def delete_credential(employee_doc, device, cred_type):
	assignment_row = _get_assignment_row(employee_doc, device)
	cred_type_number = cred_type.split(" - ")[0]

	command_row = frappe.new_doc("COSEC Command Queue")
	command_row.device = device
	command_row.cmd_id = "2 - Delete Credential"
	command_row.parameters = frappe.as_json({
		"cred-type": int(cred_type_number),
		"user-id": employee_doc.cosec_user_id,
	})
	command_row.insert(ignore_permissions=True)

	assignment_row.status = "Delete Queued"
	employee_doc.save(ignore_permissions=True)
	frappe.db.commit()
	return command_row.name


def delete_all_credentials(employee_doc, cred_type):
	"""Device-wide by definition (no user-id parameter per the manual) --
	applies to every device this employee is assigned to automatically,
	no device picker needed."""
	if not employee_doc.device_assignments:
		frappe.throw("This employee has no assigned devices.")
	cred_type_number = cred_type.split(" - ")[0]

	queued = 0
	errors = []
	for row in employee_doc.device_assignments:
		try:
			command_row = frappe.new_doc("COSEC Command Queue")
			command_row.device = row.device
			command_row.cmd_id = "5 - Delete All Credentials"
			command_row.parameters = frappe.as_json({"cred-type": int(cred_type_number)})
			command_row.insert(ignore_permissions=True)
			row.status = "Not Enrolled"
			queued += 1
		except Exception:
			errors.append(f"{row.device}: {frappe.get_traceback()}")

	employee_doc.save(ignore_permissions=True)
	frappe.db.commit()
	return queued, errors


def get_credential_count(employee_doc, device, cred_type):
	cred_type_number = cred_type.split(" - ")[0]
	command_row = frappe.new_doc("COSEC Command Queue")
	command_row.device = device
	command_row.cmd_id = "6 - Get Credential Count"
	command_row.parameters = frappe.as_json({
		"cred-type": int(cred_type_number),
		"user-id": employee_doc.cosec_user_id,
	})
	command_row.insert(ignore_permissions=True)
	frappe.db.commit()
	return command_row.name


def delete_user(employee_doc, devices):
	"""devices is a list of device names -- the dialog offers a multi-select
	so a single device or "all assigned" can both be expressed the same way."""
	if not devices:
		frappe.throw("Select at least one device.")

	queued = 0
	errors = []
	for device in devices:
		try:
			assignment_row = _get_assignment_row(employee_doc, device)
			command_row = frappe.new_doc("COSEC Command Queue")
			command_row.device = device
			command_row.cmd_id = "7 - Delete User"
			command_row.parameters = frappe.as_json({"user-id": employee_doc.cosec_user_id})
			command_row.insert(ignore_permissions=True)
			assignment_row.status = "Not Enrolled"
			queued += 1
		except Exception:
			errors.append(f"{device}: {frappe.get_traceback()}")

	employee_doc.save(ignore_permissions=True)
	frappe.db.commit()
	return queued, errors


def get_user_photo(employee_doc, device):
	"""Pulls the photo FROM the device. The actual base64 capture into
	set_user_photo_data happens once the device's Update Command response
	arrives (see push_api.py's updatecmd handling for cmd-id 8) -- this
	function just queues the request."""
	command_row = frappe.new_doc("COSEC Command Queue")
	command_row.device = device
	command_row.cmd_id = "8 - Get User Photo"
	command_row.parameters = frappe.as_json({
		"user-id": employee_doc.cosec_user_id,
		"photo-format": int((employee_doc.photo_format or "0 - jpeg").split(" - ")[0]),
	})
	command_row.insert(ignore_permissions=True)
	frappe.db.commit()
	return command_row.name


def set_user_photo(employee_doc, device):
	"""Sends the CURRENTLY STORED photo (set_user_photo_data, from either a
	manual upload or a prior Get User Photo) TO the chosen device."""
	if not employee_doc.set_user_photo_data:
		frappe.throw("No photo stored yet — upload one in the Photo tab, or use Get User Photo first.")
	command_row = frappe.new_doc("COSEC Command Queue")
	command_row.device = device
	command_row.cmd_id = "9 - Set User Photo"
	command_row.parameters = frappe.as_json({
		"user-id": employee_doc.cosec_user_id,
		"photo-format": int((employee_doc.photo_format or "0 - jpeg").split(" - ")[0]),
		"data": employee_doc.set_user_photo_data,
	})
	command_row.insert(ignore_permissions=True)
	frappe.db.commit()
	return command_row.name


def sync_status_from_queue_updates():
	"""Flips a COSEC Employee Device Assignment row's status forward once
	its queued entry has genuinely reached the device. Queries the child
	table directly rather than loading every parent COSEC Employee doc,
	using update_modified=False since these are routine status fields."""
	for row in frappe.get_all("COSEC Employee Device Assignment", filters={"status": "User Push Queued"}, fields=["name", "parent"]):
		last_config = frappe.db.get_value(
			"COSEC Config Queue", {"device": frappe.db.get_value("COSEC Employee Device Assignment", row.name, "device")},
			"status", order_by="creation desc",
		)
		if last_config in ("Sent", "Done"):
			frappe.db.set_value("COSEC Employee Device Assignment", row.name, "status", "User Pushed", update_modified=False)

	for row in frappe.get_all("COSEC Employee Device Assignment", filters={"status": "Enroll Queued"}, fields=["name", "device"]):
		last_command = frappe.db.get_value("COSEC Command Queue", {"device": row.device, "cmd_id": "1 - Enroll Credential"}, "status", order_by="creation desc")
		# Only "Done" (a genuine updatecmd confirmation) counts here -- "Sent"
		# just means the device fetched the command via getcmd, which
		# happens almost immediately on its poll cycle, well before it's
		# had any chance to prompt for and receive the physical
		# finger/face scan. Treating "Sent" as sufficient (as the other
		# checks below still reasonably do, since those don't involve
		# waiting on a person to physically act) was flipping this to
		# "Enrolled" the moment the device merely picked up the command,
		# not when it actually confirmed success.
		if last_command == "Done":
			frappe.db.set_value("COSEC Employee Device Assignment", row.name, "status", "Enrolled", update_modified=False)

	for row in frappe.get_all("COSEC Employee Device Assignment", filters={"status": "Delete Queued"}, fields=["name", "device"]):
		last_command = frappe.db.get_value("COSEC Command Queue", {"device": row.device, "cmd_id": "2 - Delete Credential"}, "status", order_by="creation desc")
		if last_command in ("Sent", "Done"):
			frappe.db.set_value("COSEC Employee Device Assignment", row.name, "status", "Not Enrolled", update_modified=False)

	frappe.db.commit()


def restore_credential(employee_doc, device, cred_type):
	"""Re-pushes a single previously-captured template/card value (stored
	directly on the employee record) to the given device, via Set
	Credential. Use this after a device factory-reset or replacement --
	no physical re-enrollment needed, as long as the value was captured
	here when it was originally enrolled. Thin wrapper around
	set_credential -- kept as its own name for clarity when called from
	the bulk disaster-recovery path below."""
	return set_credential(employee_doc, device, cred_type)


def restore_all_credentials(device_doc):
	"""Bulk disaster-recovery: re-pushes every employee's stored
	Finger/Face template and Card value to this device via Set Credential,
	for every employee assigned to it. Intended for the scenario the user
	described: device gets factory-defaulted (via Default Device, or
	physically), and rather than re-enrolling every employee in person,
	previously-captured values are pushed back automatically.

	Returns (queued_count, skipped_count, skipped_reasons).
	"""
	assignment_rows = frappe.get_all(
		"COSEC Employee Device Assignment",
		filters={"device": device_doc.name},
		fields=["parent as employee"],
	)

	queued = 0
	skipped = []
	CRED_TYPES_TO_TRY = [("2 - Finger", "finger_templates"), ("4 - Face", "face_templates"), ("1 - Card", "card_1")]
	for row in assignment_rows:
		employee_doc = frappe.get_doc("COSEC Employee", row.employee)
		found_any = False
		for cred_type_label, source_field in CRED_TYPES_TO_TRY:
			if not employee_doc.get(source_field):
				continue
			found_any = True
			try:
				restore_credential(employee_doc, device_doc.name, cred_type_label)
				queued += 1
			except Exception:
				skipped.append(f"{row.employee} ({cred_type_label}): {frappe.get_traceback()}")
		if not found_any:
			skipped.append(f"{row.employee}: no stored Finger/Face/Card value found")

	return queued, len(skipped), skipped

