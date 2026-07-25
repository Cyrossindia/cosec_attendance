# Copyright (c) 2026, COSEC Attendance and contributors
# For license information, please see license.txt
"""
Matrix COSEC Devices Push API endpoints.

COSEC devices are the HTTP client; this server only responds. All endpoints
below are guest-whitelisted (devices do not authenticate with Frappe session
cookies, though Basic Auth via a Frappe User's API Key/Secret also works
transparently since it doesn't interfere with allow_guest) and return raw
text or XML — never JSON — since device firmware parses
`key=value key2=value2` pairs (or XML for ARGO FACE) rather than JSON.

DEVICE CONFIGURATION — CORRECTED (confirmed against the official Matrix
"COSEC Devices PUSH API User Guide"): devices build request URLs as

    http://<ServerURL>:<Port>/<DirectoryName>/<APIName>?<args>

— a genuine slash-separated path, where the device itself appends the
literal APIName (login, poll, getcmd, updatecmd, getconfig, updateconfig,
setevent) as a SEPARATE path segment. This is NOT compatible with Frappe's
`/api/method/<dotted.path>` convention (no slashes allowed in that
segment) — an earlier version of this docstring incorrectly suggested a
"trailing period" trick assuming APIName got concatenated directly with no
separator; that does not match actual device behavior and does not work.

The correct device configuration is:
    Directory Name: cosec-push
(no leading/trailing slash). This works via the website_route_rules
defined in hooks.py, which map real paths like /cosec-push/login to page
controllers under www/ (cosec_login.py etc.) that call the SAME handler
functions defined in this file — see www/_cosec_bridge.py for how that's
wired up. The functions below remain directly callable at
/api/method/cosec_attendance.api.push_api.<name> too, for any device or
test script (like simulate_device.ps1) that calls that convention
directly — both paths share the exact same logic, nothing is duplicated.

needed.
"""
import json

import frappe
from frappe.model.naming import make_autoname
from werkzeug.wrappers import Response

DEVICE_TYPE_ARGO_FACE = "8"


def _parse_raw_xml_body() -> dict:
	"""Fallback parser for when the device sends a raw XML POST body
	instead of a query string / form-encoded POST -- Frappe's form_dict
	only auto-populates from the latter two, so a raw XML body (likely
	used for large payloads like Face templates, which may not fit
	comfortably in a URL query string) would otherwise be read as
	completely empty.

	CONFIRMED from the manual's own example response for Face credentials:
	the root element can be <update-cmd> (not just <api>), AND the data-N
	fields are nested INSIDE a <data> wrapper element, not flat direct
	children of the root:
	    <update-cmd><face-no>3</face-no><data><data-1>Value1</data-1>
	    <data-2>Value2</data-2><data-3>Value3</data-3></data></update-cmd>
	A flat "direct children only" parse would read <data> itself (whose
	.text is empty, since it only contains child elements) as an empty
	string and completely miss data-1/2/3 nested inside it -- exactly
	the bug that caused Face template data to appear empty. Flattens
	recursively so nested tags land at the top level of the result,
	regardless of nesting depth."""
	try:
		raw = frappe.request.get_data(as_text=True)
	except Exception:
		return {}
	if not raw or "<" not in raw:
		return {}
	try:
		import xml.etree.ElementTree as ET

		def _flatten(element, result):
			children = list(element)
			if not children:
				# Leaf element -- its own tag/text is a real value.
				result[element.tag] = element.text or ""
			else:
				for child in children:
					_flatten(child, result)

		root = ET.fromstring(raw)
		result = {}
		for child in root:
			_flatten(child, result)
		return result
	except Exception:
		# Malformed/partial XML (e.g. truncated) -- try a tolerant regex
		# fallback instead of giving up entirely.
		import re
		# Note: this regex fallback only used if ElementTree itself fails
		# (malformed/truncated XML) -- it does NOT flatten nested tags the
		# way the primary path above does, so a nested <data> wrapper
		# would come through as one blob under key "data" rather than
		# data-1/data-2/etc separately in that rarer case.
		return dict(re.findall(r"<([\w-]+)\s*>(.*?)</\1\s*>", raw, re.DOTALL))


def _get_args() -> dict:
	"""Returns the incoming request's parameters, whichever form they
	arrived in -- form_dict (query string / form-encoded POST) if it has
	anything, otherwise falls back to parsing a raw XML POST body."""
	args = dict(frappe.local.form_dict)
	if not args:
		args = _parse_raw_xml_body()
	return args


def _log_call(endpoint: str):
	"""Debug aid: record every raw incoming call so we can see exactly which
	endpoints a real device actually hits and with what parameters, instead
	of inferring it indirectly from symptoms like a stuck Config Queue."""
	try:
		args = _get_args()
		entry = frappe.new_doc("COSEC API Call Log")
		entry.endpoint = endpoint
		entry.serial_no = args.get("serial-no")
		entry.called_at = frappe.utils.now()
		entry.raw_params = frappe.as_json(args)
		entry.insert(ignore_permissions=True)
		frappe.db.commit()
	except Exception:
		# Never let logging failures break the actual device response.
		pass


def _text(body: str) -> Response:
	# The official manual's own sample response shows Content-Type: text/html
	# for this key=value text body (server: GoAhead-http) -- NOT text/plain.
	# If a device's firmware strictly checks Content-Type before treating a
	# response as valid, sending the "wrong" type here could cause it to
	# silently discard our response and just keep retrying login, which
	# matches exactly what was observed (148 real requests, all login, never
	# progressing to poll).
	return Response(body, mimetype="text/html")


def _xml(pairs: dict) -> Response:
	inner = "".join(f"<{k}>{v}</{k}>" for k, v in pairs.items())
	body = f'<?xml version="1.0" encoding="UTF-8"?><api>{inner}</api>'
	# CHANGED from text/html to text/xml, based on direct evidence from the
	# device's own firmware log: "ParseThirdPartyResponseFromXml: THIRD
	# PARTY: Document is not in XML format" -- repeated thousands of times
	# in a tight retry loop. text/html was carried over from the manual's
	# sample response for the TEXT format specifically (never confirmed
	# for XML) -- if this device's XML parser gates on Content-Type before
	# even attempting to parse the body, text/html could cause exactly
	# this rejection regardless of how well-formed the actual XML content
	# is. This is very likely the real, direct cause of the device
	# endlessly retrying the same stuck event.
	return Response(body, mimetype="text/xml")


def _respond(pairs: dict, use_xml: bool) -> Response:
	if use_xml:
		return _xml(pairs)
	return _text(" ".join(f"{k}={v}" for k, v in pairs.items()))


def _format_mac(serial_no: str) -> str:
	"""Serial No is the device's MAC address with no colons (per the
	manual). Format it properly for display, e.g. 001B09156024 ->
	00:1B:09:15:60:24. Falls back to the raw value if it isn't a clean
	12-hex-char MAC (defensive -- some devices might send something else)."""
	clean = serial_no.upper()
	if len(clean) == 12 and all(c in "0123456789ABCDEF" for c in clean):
		return ":".join(clean[i:i + 2] for i in range(0, 12, 2))
	return serial_no


def _get_or_create_device(serial_no: str, device_type: str) -> "frappe.model.document.Document":
	if frappe.db.exists("COSEC Device", serial_no):
		device = frappe.get_doc("COSEC Device", serial_no)
	else:
		device = frappe.new_doc("COSEC Device")
		device.serial_no = serial_no
		# device_name is NOT the serial number -- give it a simple,
		# genuinely auto-generated default (via Frappe's own naming
		# counter) that stays fully free-text editable afterward.
		device.device_name = make_autoname("Device-.###")
		device.insert(ignore_permissions=True)

	options = device.meta.get_field("device_type").options.split("\n")
	matching = [o for o in options if o.startswith(f"{device_type} -")]
	device_type_value = matching[0] if matching else device.device_type
	response_format_value = "XML (1)" if device_type == DEVICE_TYPE_ARGO_FACE else device.response_format

	# Use targeted, update_modified=False updates instead of a full
	# doc.save() -- this runs on nearly every login/poll/dispatch call
	# (every few seconds while a device is online), and a normal save()
	# bumps the record's `modified` timestamp every time, which causes
	# "document has been modified" save conflicts for anyone with the
	# COSEC Device form open in Desk trying to edit its config fields.
	frappe.db.set_value(
		"COSEC Device", serial_no,
		{
			"device_type": device_type_value,
			"response_format": response_format_value,
			"status": "Online",
			"last_seen": frappe.utils.now(),
			"mac_address": _format_mac(serial_no),
		},
		update_modified=False,
	)
	frappe.db.commit()
	device.reload()
	return device


def _uses_xml(device) -> bool:
	return device.response_format == "XML (1)"


def _fix_base64_spaces(value: str) -> str:
	"""Base64 uses '+' as one of its characters, but in a URL query string
	'+' is the standard encoding for a literal space -- if the device (or
	whatever's in between) doesn't properly percent-encode '+' as %2B
	before sending base64 data as part of a query string, every '+' in the
	original data arrives here as a space instead, corrupting it. A
	genuine base64 string never legitimately contains a space, so it's
	safe to assume any space we see was originally a '+' and restore it."""
	if not value:
		return value
	return value.replace(" ", "+")


def _resolve_employee(field_1: str | None, field_5: str | None):
	if field_5:
		name = frappe.db.get_value("COSEC Employee", {"cosec_user_id": field_5}, "name")
		if name:
			return name
	if field_1:
		name = frappe.db.get_value(
			"COSEC Employee", {"cosec_ref_user_id": field_1}, "name"
		) or frappe.db.get_value("COSEC Employee", {"cosec_user_id": field_1}, "name")
		if name:
			return name
	return None


# ---------------------------------------------------------------------------
# 1. Login
# ---------------------------------------------------------------------------
@frappe.whitelist(allow_guest=True)
def login():
	_log_call("login")
	args = _get_args()
	serial_no = args.get("serial-no")
	device_type = args.get("device-type")

	device = _get_or_create_device(serial_no, device_type)

	# CRITICAL, explicitly stated in the manual: "the expected response
	# will be in text format for login" -- this applies to ALL devices,
	# INCLUDING ARGO FACE. The format=1 VALUE inside this text response is
	# what tells the device to use XML for future command/config/event
	# responses -- it does NOT mean this login response itself should be
	# XML. We had this backwards: _uses_xml(device) was making the actual
	# response body XML for ARGO FACE, which the device's login parser
	# (expecting only key=value text) likely couldn't parse at all --
	# matching exactly the 30-second "no response received" retry pattern
	# observed via COSEC API Call Log timing, rather than the 5-second
	# poll-interval that would follow a recognized successful login.
	return _respond(
		{
			"poll-interval": device.poll_interval or 5,
			"poll-duration": device.poll_duration or 15,
			"poll-count": device.poll_count or 3,
			"status": 1,
			"format": 1 if _uses_xml(device) else 0,
		},
		use_xml=False,
	)


# ---------------------------------------------------------------------------
# 2. Poll
# ---------------------------------------------------------------------------
@frappe.whitelist(allow_guest=True)
def poll():
	_log_call("poll")
	args = _get_args()
	serial_no = args.get("serial-no")

	if frappe.db.exists("COSEC Device", serial_no):
		frappe.db.set_value(
			"COSEC Device", serial_no,
			{"last_seen": frappe.utils.now(), "status": "Online"},
			update_modified=False,
		)
		device = frappe.get_doc("COSEC Device", serial_no)
	else:
		device = _get_or_create_device(serial_no, args.get("device-type", "0"))

	cmd_pending = frappe.db.exists("COSEC Command Queue", {"device": serial_no, "status": "Pending"})
	cnfg_pending = frappe.db.exists("COSEC Config Queue", {"device": serial_no, "status": "Pending"})

	frappe.db.commit()
	return _respond(
		{"cmd-avlbl": 1 if cmd_pending else 0, "cnfg-avlbl": 1 if cnfg_pending else 0, "status": 1},
		use_xml=_uses_xml(device),
	)


# ---------------------------------------------------------------------------
# 3. Get Command / Update Command
# ---------------------------------------------------------------------------
@frappe.whitelist(allow_guest=True)
def getcmd():
	_log_call("getcmd")
	args = _get_args()
	serial_no = args.get("serial-no")
	device = frappe.get_doc("COSEC Device", serial_no) if frappe.db.exists("COSEC Device", serial_no) else None

	row_name = frappe.db.get_value(
		"COSEC Command Queue", {"device": serial_no, "status": "Pending"}, "name", order_by="queued_on asc"
	)
	if not row_name:
		return _respond({"status": 0}, use_xml=_uses_xml(device) if device else False)

	row = frappe.get_doc("COSEC Command Queue", row_name)
	row.status = "Sent"
	row.sent_on = frappe.utils.now()
	row.save(ignore_permissions=True)
	frappe.db.commit()

	cmd_id = row.cmd_id.split(" - ")[0]
	params = json.loads(row.parameters) if row.parameters else {}
	payload = {"cmd-id": cmd_id, **params}
	return _respond(payload, use_xml=_uses_xml(device) if device else False)


@frappe.whitelist(allow_guest=True)
def updatecmd():
	_log_call("updatecmd")
	args = _get_args()
	serial_no = args.get("serial-no")
	cmd_id = args.get("cmd-id")
	status = args.get("status")

	row_name = frappe.db.get_value(
		"COSEC Command Queue",
		{"device": serial_no, "status": "Sent", "cmd_id": ["like", f"{cmd_id} -%"]},
		"name",
		order_by="sent_on desc",
	)
	if row_name:
		row = frappe.get_doc("COSEC Command Queue", row_name)
		row.status = "Done" if status == "1" else "Failed"
		row.response_status = status
		extra = {k: v for k, v in args.items() if k not in ("device-type", "serial-no", "cmd-id", "status")}
		row.response_parameters = json.dumps(extra)
		row.save(ignore_permissions=True)

		# Enroll (1) and Get Credential (3) responses carry template data —
		# capture it. Delete (2) and Delete All (5) responses mark existing
		# credential records as Deleted instead. Get Credential Count (6)
		# carries cred-count-* fields. Get User Photo (8) carries the
		# photo itself in 'data'.
		if cmd_id in ("1", "3") and status == "1" and extra:
			_store_credential_from_response(row, extra)
			if cmd_id == "1":
				# Auto-fire a Get Credential right after a confirmed
				# successful Enroll, so the just-enrolled credential is
				# reliably re-synced via a real Get Credential round-trip
				# rather than depending solely on whatever the Enroll
				# response itself happened to include. The manual "Get
				# Credential" button remains available any time afterward
				# for an on-demand manual refresh.
				_queue_get_credential_after_enroll(row)
		elif cmd_id in ("2", "5") and status == "1":
			_mark_credentials_deleted(row)
		elif cmd_id == "6" and status == "1" and extra:
			_store_credential_count_from_response(row, extra)
		elif cmd_id == "8" and status == "1" and extra.get("data"):
			_store_photo_from_response(row, extra)

	cmd_pending = frappe.db.exists("COSEC Command Queue", {"device": serial_no, "status": "Pending"})
	frappe.db.commit()

	from cosec_attendance.device_provisioning import sync_status_from_queue_updates
	sync_status_from_queue_updates()

	return _respond({"cmd-avlbl": 1 if cmd_pending else 0, "status": 1}, use_xml=False)


def _mark_credentials_deleted(command_row):
	"""Handle Delete Credential (cmd-id 2) and Delete All Credentials
	(cmd-id 5) responses by clearing the matching stored template slot(s)
	on COSEC Employee. Delete All Credentials has no user-id (it's
	device-wide per the manual) -- in that case, clear for every employee
	assigned to this device."""
	params = json.loads(command_row.parameters) if command_row.parameters else {}
	user_id = params.get("user-id")
	cred_type_number = str(params.get("cred-type", ""))  # simple set: 1-Card,2-Finger,4-Face

	if user_id:
		employee = frappe.db.get_value("COSEC Employee", {"cosec_user_id": user_id}, "name")
		if not employee:
			return
		employees = [employee]
	else:
		employees = frappe.get_all(
			"COSEC Employee Device Assignment", filters={"device": command_row.device}, pluck="parent"
		)

	for emp in employees:
		if cred_type_number == "2":
			frappe.db.delete("COSEC Finger Template", {"parent": emp})
		elif cred_type_number == "4":
			frappe.db.delete("COSEC Face Template", {"parent": emp})
		# Card (1): clearing card_1/card_2 on delete isn't automatic here,
		# since a delete doesn't specify which slot -- left as a manual
		# edit if the admin wants to clear it.


def _store_photo_from_response(command_row, extra: dict):
	"""Handle Get User Photo (cmd-id 8) responses -- stores the returned
	base64 photo directly into COSEC Employee.set_user_photo_data, the
	same field Set User Photo reads from to send it back out."""
	params = json.loads(command_row.parameters) if command_row.parameters else {}
	user_id = params.get("user-id")
	if not user_id:
		return
	employee = frappe.db.get_value("COSEC Employee", {"cosec_user_id": user_id}, "name")
	if not employee:
		return
	photo_data = _fix_base64_spaces(extra["data"])
	frappe.db.set_value("COSEC Employee", employee, "set_user_photo_data", photo_data, update_modified=False)


def _store_credential_count_from_response(command_row, extra: dict):
	"""Handle Get Credential Count (cmd-id 6) responses -- captures
	cred-count-card/finger/face into COSEC Employee's read-only count
	fields."""
	params = json.loads(command_row.parameters) if command_row.parameters else {}
	user_id = params.get("user-id")
	if not user_id:
		return
	employee = frappe.db.get_value("COSEC Employee", {"cosec_user_id": user_id}, "name")
	if not employee:
		return

	updates = {}
	if "cred-count-card" in extra:
		updates["card_credential_count"] = extra["cred-count-card"]
	if "cred-count-finger" in extra:
		updates["finger_credential_count"] = extra["cred-count-finger"]
	if "cred-count-face" in extra:
		updates["face_credential_count"] = extra["cred-count-face"]
	if updates:
		frappe.db.set_value("COSEC Employee", employee, updates, update_modified=False)


def _store_credential_from_response(command_row, extra: dict):
	"""Stores a successful Enroll (cmd-id 1) or Get Credential (cmd-id 3)
	response into the right slot(s) of COSEC Employee's finger_templates /
	face_templates child tables (or card_1/card_2 for Card types).

	IMPORTANT: Enroll and Get Credential use DIFFERENT cred-type numbering
	schemes per the manual (Enroll: 1,2,3-Finger,6-Face; Get Credential:
	1,2-Finger,4-Face) -- which one applies depends on command_row.cmd_id.

	Get Credential requests are always sent with index=0 ("all") in this
	app, so a Finger/Face response's finger-no/face-no field is a COUNT of
	templates provided (in data-1..data-N), not a single index -- store
	each into slots 1..N. Enroll responses, by contrast, carry a single
	freshly-enrolled credential; its own finger-no/face-no there reflects
	how many were JUST enrolled starting from slot 1 (this app enrolls
	starting from slot 1 each time, so the same 1..N slot-filling logic
	applies equally to both cases)."""
	params = json.loads(command_row.parameters) if command_row.parameters else {}
	user_id = params.get("user-id")
	if not user_id:
		return
	employee = frappe.db.get_value("COSEC Employee", {"cosec_user_id": user_id}, "name")
	if not employee:
		return

	is_enroll = command_row.cmd_id.startswith("1 -")
	cred_type_number = str(params.get("cred-type", ""))
	finger_value = cred_type_number == ("3" if is_enroll else "2")
	face_value = cred_type_number == ("6" if is_enroll else "4")
	card_value_type = cred_type_number in ("1", "2") and not finger_value and not face_value

	def _store_slots(child_doctype, count_field_in_response, data_offset):
		"""data_offset: per the manual (Updating Get Credential Command
		Request), data-1..data-10 carry Finger/Palm templates, while
		data-11..data-30 carry Face images specifically -- Face is NOT
		data-1 onward like Finger is. Passing the wrong offset (as this
		code previously did, always starting at data-1 for both) means
		Face responses are silently never found, even when the device
		genuinely sent real data at data-11 etc."""
		count = int(extra.get(count_field_in_response) or 1)
		count = max(1, min(count, 20 if data_offset else 10))
		now = frappe.utils.now()
		for i in range(1, count + 1):
			slot = i  # slot_no stored locally always starts at 1, regardless of the response's data-N numbering
			template = extra.get(f"data-{data_offset + i}")
			if not template:
				continue
			template = _fix_base64_spaces(template)
			existing = frappe.db.get_value(child_doctype, {"parent": employee, "slot_no": slot}, "name")
			if existing:
				frappe.db.set_value(child_doctype, existing, {"template_data": template, "last_synced": now}, update_modified=False)
			else:
				new_row = frappe.get_doc({
					"doctype": child_doctype,
					"parent": employee,
					"parenttype": "COSEC Employee",
					"parentfield": "finger_templates" if child_doctype == "COSEC Finger Template" else "face_templates",
					"slot_no": slot,
					"template_data": template,
					"last_synced": now,
				})
				new_row.insert(ignore_permissions=True)

	if finger_value:
		_store_slots("COSEC Finger Template", "finger-no", data_offset=0)
	elif face_value:
		# Reverted the earlier +10 offset guess: the manual's own example
		# XML response for Face credentials shows generic data-1/data-2/
		# data-3 (nested inside a <data> wrapper -- see _parse_raw_xml_body),
		# not data-11 onward. The real bug causing empty Face data was the
		# nesting itself not being flattened, not an offset issue. Testing
		# with offset=0 now that nesting is fixed; revisit only if a real
		# device response (now correctly parsed) shows otherwise.
		_store_slots("COSEC Face Template", "face-no", data_offset=0)
	elif card_value_type:
		# Card / Smart Card -- positional mapping ONLY: whatever the DEVICE
		# calls card-1 always goes to our card_1 field, card-2 always to
		# card_2. Deliberately does NOT guess when the response is
		# ambiguous (e.g. only sends card-no/data-1 without distinguishing
		# which slot) -- a prior "fill whichever field is blank" fallback
		# for that case caused real data corruption: an Enroll confirmation
		# for a single card scan could report just one value, and if
		# card_1 was already filled, the fallback silently overwrote card_2
		# with a duplicate/wrong value. Better to leave it unchanged than
		# guess wrong.
		updates = {}
		if extra.get("card-1"):
			updates["card_1"] = extra["card-1"]
		if extra.get("card-2"):
			updates["card_2"] = extra["card-2"]
		if updates:
			frappe.db.set_value("COSEC Employee", employee, updates, update_modified=False)


def _queue_get_credential_after_enroll(enroll_command_row):
	"""Queues a Get Credential command for the same employee/device/
	credential type right after a confirmed successful Enroll, so the
	credential is reliably re-synced via a real round-trip rather than
	depending solely on whatever the Enroll response itself included.

	IMPORTANT: Enroll's cred-type numbering (1,2,3-Finger,6-Face) differs
	from Get Credential's (1,2-Finger,4-Face) -- map between them."""
	params = json.loads(enroll_command_row.parameters) if enroll_command_row.parameters else {}
	user_id = params.get("user-id")
	enroll_cred_type = str(params.get("cred-type", ""))
	if not user_id or not enroll_cred_type:
		return

	# Enroll cred-type -> Get Credential (simple) cred-type
	simple_cred_type_map = {"1": "1", "2": "1", "3": "2", "6": "4"}
	simple_cred_type = simple_cred_type_map.get(enroll_cred_type)
	if not simple_cred_type:
		return

	index_field_map = {"1": "card-no", "2": "finger-no", "4": "face-no"}
	index_key = index_field_map.get(simple_cred_type, "finger-no")

	get_cred_row = frappe.new_doc("COSEC Command Queue")
	get_cred_row.device = enroll_command_row.device
	get_cred_row.cmd_id = "3 - Get Credential"
	get_cred_params = {"cred-type": int(simple_cred_type), "user-id": user_id, index_key: 0}
	if simple_cred_type == "4":  # Face requires format=1 (XML) per the manual
		get_cred_params["format"] = 1
	get_cred_row.parameters = frappe.as_json(get_cred_params)
	get_cred_row.insert(ignore_permissions=True)
	frappe.db.commit()


def getconfig():
	_log_call("getconfig")
	args = _get_args()
	serial_no = args.get("serial-no")
	device = frappe.get_doc("COSEC Device", serial_no) if frappe.db.exists("COSEC Device", serial_no) else None

	row_name = frappe.db.get_value(
		"COSEC Config Queue", {"device": serial_no, "status": "Pending"}, "name", order_by="queued_on asc"
	)
	if not row_name:
		return _respond({"status": 0}, use_xml=_uses_xml(device) if device else False)

	row = frappe.get_doc("COSEC Config Queue", row_name)
	row.status = "Sent"
	row.sent_on = frappe.utils.now()
	row.save(ignore_permissions=True)
	frappe.db.commit()

	config_id = row.config_id.split(" - ")[0]
	params = json.loads(row.parameters) if row.parameters else {}
	payload = {"config-id": config_id, **params}
	return _respond(payload, use_xml=_uses_xml(device) if device else False)


@frappe.whitelist(allow_guest=True)
def updateconfig():
	_log_call("updateconfig")
	args = _get_args()
	serial_no = args.get("serial-no")
	config_id = args.get("config-id")
	status = args.get("status")

	row_name = frappe.db.get_value(
		"COSEC Config Queue",
		{"device": serial_no, "status": "Sent", "config_id": ["like", f"{config_id} -%"]},
		"name",
		order_by="sent_on desc",
	)
	if row_name:
		frappe.db.set_value(
			"COSEC Config Queue", row_name, "status", "Done" if status == "1" else "Failed"
		)
		frappe.db.set_value("COSEC Config Queue", row_name, "response_status", status)

	cnfg_pending = frappe.db.exists("COSEC Config Queue", {"device": serial_no, "status": "Pending"})
	frappe.db.commit()

	from cosec_attendance.device_provisioning import sync_status_from_queue_updates
	sync_status_from_queue_updates()

	return _respond({"cnfg-avlbl": 1 if cnfg_pending else 0, "status": 1}, use_xml=False)


# ---------------------------------------------------------------------------
# 5. Set Events (attendance / access / system events)
# ---------------------------------------------------------------------------
EVT_LABELS = {
	"101": "101 - User Allowed (Access)",
	"111": "111 - Visitor Allowed",
	"151": "151 - User Denied - Invalid User",
	"157": "157 - User Denied - Disabled",
	"201": "201 - Door Status Changed",
	"405": "405 - Enrollment",
	"409": "409 - Credentials Deleted",
	"451": "451 - Configuration Change",
}

SFC_LABELS = {
	"1": "1 - Official Work IN",
	"2": "2 - Official Work OUT",
	"5": "5 - Regular IN",
	"6": "6 - Regular OUT",
	"7": "7 - Break End",
	"8": "8 - Break Start",
}


@frappe.whitelist(allow_guest=True)
def setevent():
	_log_call("setevent")
	args = _get_args()
	serial_no = args.get("serial-no")
	seq_no = args.get("seq-no")
	evt_id = str(args.get("evt_id") or args.get("evt-id") or "")

	device = None
	if frappe.db.exists("COSEC Device", serial_no):
		device = frappe.get_doc("COSEC Device", serial_no)
	else:
		device = _get_or_create_device(serial_no, args.get("device-type", "0"))

	# TEST: acknowledgment now matches the device's configured format
	# (XML for ARGO FACE in format=1 mode) instead of always being plain
	# text -- Login required this exact fix earlier in this build (the
	# device would never progress past retrying it otherwise), so it's
	# worth testing whether setevent's ack has the same requirement,
	# given a device stuck endlessly re-sending the same one event.
	use_xml = _uses_xml(device) if device else False

	# De-duplicate re-sent events using (device, seq_no).
	if seq_no and frappe.db.exists("COSEC Device Event", {"device": serial_no, "seq_no": seq_no}):
		return _respond({"status": 1}, use_xml=use_xml)

	date_str = f"{args.get('date-yyyy')}-{int(args.get('date-mm', 1)):02d}-{int(args.get('date-dd', 1)):02d}"
	time_str = f"{int(args.get('time-hh', 0)):02d}:{int(args.get('time-mm', 0)):02d}:{int(args.get('time-ss', 0)):02d}"

	field_1 = args.get("field-1")
	field_2 = args.get("field-2")
	field_3 = args.get("field-3")
	field_4 = args.get("field-4")
	field_5 = args.get("field-5")

	event = frappe.new_doc("COSEC Device Event")
	event.device = serial_no
	event.seq_no = seq_no
	event.evt_id = EVT_LABELS.get(evt_id, "Other")
	event.event_datetime = f"{date_str} {time_str}"
	event.field_1 = field_1
	event.field_2 = field_2
	event.field_3 = field_3
	event.field_4 = field_4
	event.field_5 = field_5

	employee = _resolve_employee(field_1, field_5)
	if employee:
		event.employee = employee

	if evt_id == "101":
		event.log_type = "OUT" if field_4 == "1" else "IN"
		if field_2 in SFC_LABELS:
			event.special_function_code = SFC_LABELS[field_2]

	event.insert(ignore_permissions=True)
	frappe.db.commit()

	# Gap visibility: track the last seq_no seen per device. A jump of more
	# than 1 suggests the device may have skipped sending some events
	# (rather than buffering and resending them) -- surfaced as a plain
	# field for manual inspection, since we can't force device-side
	# buffering behavior from the server, only detect a likely gap.
	if seq_no:
		try:
			prev_seq = frappe.db.get_value("COSEC Device", serial_no, "last_seq_no")
			if prev_seq and str(prev_seq).isdigit() and str(seq_no).isdigit():
				if int(seq_no) - int(prev_seq) > 1:
					frappe.db.set_value(
						"COSEC Device", serial_no, "last_seq_gap_detected",
						f"Jumped from {prev_seq} to {seq_no} at {frappe.utils.now()}",
						update_modified=False,
					)
			frappe.db.set_value("COSEC Device", serial_no, "last_seq_no", seq_no, update_modified=False)
		except Exception:
			pass  # never let gap-tracking break real punch logging

	if employee and evt_id == "101" and event.log_type:
		# Dedicated raw checkin log (separate from the broader COSEC Device
		# Event, which also covers alarms/door-status/config-change events)
		checkin = frappe.new_doc("COSEC Raw Checkin")
		checkin.employee = employee
		checkin.device = serial_no
		checkin.event_datetime = event.event_datetime
		checkin.log_type = event.log_type
		checkin.seq_no = seq_no
		checkin.special_function_code = event.special_function_code
		checkin.source_device_event = event.name
		checkin.insert(ignore_permissions=True)

		from cosec_attendance.hr_sync import sync_checkin_to_hr
		hr_checkin_name = sync_checkin_to_hr(employee, event.event_datetime, event.log_type, serial_no)
		if hr_checkin_name:
			checkin.db_set("synced_to_hr", 1, update_modified=False)
		frappe.db.commit()

	return _respond({"status": 1}, use_xml=use_xml)
# 8. Unified dispatch — for devices whose "Third Party Server" screen only
#    supports ONE fixed URL for everything (confirmed via COSEC API Call Log:
#    the device only ever calls whatever single path is typed into its
#    Directory Name field — it does not vary the path per action, and there
#    is no evidence it follows up on a separate call after seeing
#    cmd-avlbl/cnfg-avlbl in a response).
#
# Per the spec, login/poll/getcmd/getconfig requests are IDENTICAL in shape
# (just device-type + serial-no) — there is nothing in the request itself
# that could tell them apart. So for a single-URL device, we collapse all
# four into ONE combined response every time: poll settings, availability
# flags, AND the actual pending command/config payload inline, in the one
# call this device is capable of making.
#
# The three genuinely distinguishable "device reporting back" shapes
# (updatecmd has cmd-id+status; updateconfig has config-id+status; setevent
# has seq-no+evt_id) are detected and routed to the existing, unmodified
# handlers — so this endpoint is purely additive and doesn't change
# behavior for any device that DOES call the separate endpoints correctly.
#
# Point a single-URL device's Directory Name at:
#   api/method/cosec_attendance.api.push_api.dispatch
# ---------------------------------------------------------------------------
@frappe.whitelist(allow_guest=True)
def dispatch():
	_log_call("dispatch")
	args = _get_args()

	if "evt_id" in args or "evt-id" in args:
		return setevent()
	if "cmd-id" in args and "status" in args:
		return updatecmd()
	if "config-id" in args and "status" in args:
		return updateconfig()

	# Otherwise: combined login + poll + getcmd + getconfig
	serial_no = args.get("serial-no")
	device_type = args.get("device-type", "0")
	device = _get_or_create_device(serial_no, device_type)

	payload = {
		"poll-interval": device.poll_interval or 5,
		"poll-duration": device.poll_duration or 15,
		"poll-count": device.poll_count or 3,
		"status": 1,
		"format": 1 if _uses_xml(device) else 0,
	}

	cmd_row_name = frappe.db.get_value(
		"COSEC Command Queue", {"device": serial_no, "status": "Pending"}, "name", order_by="queued_on asc"
	)
	cnfg_row_name = frappe.db.get_value(
		"COSEC Config Queue", {"device": serial_no, "status": "Pending"}, "name", order_by="queued_on asc"
	)
	payload["cmd-avlbl"] = 1 if cmd_row_name else 0
	payload["cnfg-avlbl"] = 1 if cnfg_row_name else 0

	# Commands take priority per spec (SKILL.md: "if both available, device
	# does Get Command first") — include the actual payload inline since
	# this device never calls getcmd/getconfig as separate follow-ups.
	if cmd_row_name:
		row = frappe.get_doc("COSEC Command Queue", cmd_row_name)
		row.status = "Sent"
		row.sent_on = frappe.utils.now()
		row.save(ignore_permissions=True)
		params = json.loads(row.parameters) if row.parameters else {}
		payload["cmd-id"] = row.cmd_id.split(" - ")[0]
		payload.update(params)
	elif cnfg_row_name:
		row = frappe.get_doc("COSEC Config Queue", cnfg_row_name)
		row.status = "Sent"
		row.sent_on = frappe.utils.now()
		row.save(ignore_permissions=True)
		params = json.loads(row.parameters) if row.parameters else {}
		payload["config-id"] = row.config_id.split(" - ")[0]
		payload.update(params)

	if cmd_row_name or cnfg_row_name:
		from cosec_attendance.device_provisioning import sync_status_from_queue_updates
		sync_status_from_queue_updates()

	frappe.db.commit()
	return _respond(payload, use_xml=_uses_xml(device))