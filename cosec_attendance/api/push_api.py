# Copyright (c) 2026, COSEC Attendance and contributors
# For license information, please see license.txt
"""
Matrix COSEC Devices Push API endpoints.

COSEC devices are the HTTP client; this server only responds. All endpoints
below are guest-whitelisted (devices do not authenticate with Frappe session
cookies) and return raw text or XML — never JSON — since device firmware
parses `key=value key2=value2` pairs (or XML for ARGO FACE) rather than JSON.

Device configuration — the "trailing period" Directory-field trick described
in earlier revisions of this docstring (pointing "Directory" at
`api/method/cosec_attendance.api.push_api.` and letting the device append its
own endpoint name) did NOT work on the real ARGO FACE unit this app was
tested against. That device required the FULL path typed in manually, e.g.:

    api/method/cosec_attendance.api.push_api.login

with the endpoint name included, not auto-appended. Whether this device's
"Third Party Server" screen supports separate URLs per endpoint (login vs
poll vs getcmd vs getconfig vs setevent) under some other, not-yet-explored
menu is still an open question. Observed behavior so far: the device only
ever calls `login` on a repeating interval — it has not been observed
calling `poll` at all, which means it never learns cmd-avlbl/cnfg-avlbl the
normal way. As a mitigation, `login()` below also reports cmd-avlbl/
cnfg-avlbl (mirroring what `poll()` reports), on the chance this device
treats every heartbeat hit the same way regardless of which URL it's
configured to call. Confirm by watching whether COSEC Command/Config Queue
rows move from "Pending" to "Sent" after this change deploys; if they still
never move, this device is not acting on those fields from `login` either,
and the real fix is a deeper investigation into what single URL/response
shape this device actually expects.
"""
import json

import frappe
from werkzeug.wrappers import Response

DEVICE_TYPE_ARGO_FACE = "8"


def _text(body: str) -> Response:
	return Response(body, mimetype="text/plain")


def _xml(pairs: dict) -> Response:
	inner = "".join(f"<{k}>{v}</{k}>" for k, v in pairs.items())
	return Response(f"<api>{inner}</api>", mimetype="application/xml")


def _respond(pairs: dict, use_xml: bool) -> Response:
	if use_xml:
		return _xml(pairs)
	return _text(" ".join(f"{k}={v}" for k, v in pairs.items()))


def _get_or_create_device(serial_no: str, device_type: str) -> "frappe.model.document.Document":
	if frappe.db.exists("COSEC Device", serial_no):
		device = frappe.get_doc("COSEC Device", serial_no)
	else:
		device = frappe.new_doc("COSEC Device")
		device.serial_no = serial_no
		device.device_name = serial_no
		device.insert(ignore_permissions=True)

	options = device.meta.get_field("device_type").options.split("\n")
	matching = [o for o in options if o.startswith(f"{device_type} -")]
	if matching:
		device.device_type = matching[0]
	device.status = "Online"
	device.last_seen = frappe.utils.now()
	if device_type == DEVICE_TYPE_ARGO_FACE:
		device.response_format = "XML (1)"
	device.save(ignore_permissions=True)
	frappe.db.commit()
	return device


def _uses_xml(device) -> bool:
	return device.response_format == "XML (1)"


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
	args = frappe.local.form_dict
	serial_no = args.get("serial-no")
	device_type = args.get("device-type")

	device = _get_or_create_device(serial_no, device_type)

	# Mirrors poll()'s availability check — see module docstring for why:
	# this device model appears to only ever call login(), never poll(),
	# so this is the only chance to signal pending work to it.
	cmd_pending = frappe.db.exists("COSEC Command Queue", {"device": serial_no, "status": "Pending"})
	cnfg_pending = frappe.db.exists("COSEC Config Queue", {"device": serial_no, "status": "Pending"})

	return _respond(
		{
			"poll-interval": device.poll_interval or 5,
			"poll-duration": device.poll_duration or 15,
			"poll-count": device.poll_count or 3,
			"cmd-avlbl": 1 if cmd_pending else 0,
			"cnfg-avlbl": 1 if cnfg_pending else 0,
			"status": 1,
			"format": 1 if _uses_xml(device) else 0,
		},
		use_xml=_uses_xml(device),
	)


# ---------------------------------------------------------------------------
# 2. Poll
# ---------------------------------------------------------------------------
@frappe.whitelist(allow_guest=True)
def poll():
	args = frappe.local.form_dict
	serial_no = args.get("serial-no")

	if frappe.db.exists("COSEC Device", serial_no):
		frappe.db.set_value("COSEC Device", serial_no, "last_seen", frappe.utils.now())
		frappe.db.set_value("COSEC Device", serial_no, "status", "Online")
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
	args = frappe.local.form_dict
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
	args = frappe.local.form_dict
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
		# credential records as Deleted instead.
		if cmd_id in ("1", "3") and status == "1" and extra:
			_store_credential_from_response(row, extra)
		elif cmd_id in ("2", "5") and status == "1":
			_mark_credentials_deleted(row)

	cmd_pending = frappe.db.exists("COSEC Command Queue", {"device": serial_no, "status": "Pending"})
	frappe.db.commit()

	from cosec_attendance.device_provisioning import sync_status_from_queue_updates
	sync_status_from_queue_updates()

	return _respond({"cmd-avlbl": 1 if cmd_pending else 0, "status": 1}, use_xml=False)


def _label_cred_type(raw_cred_type) -> str:
	"""COSEC Credential.cred_type is a Select field storing full labels like
	'3 - Fingerprint', but commands/responses carry just the raw number.
	Map one to the other so the field actually validates."""
	options = frappe.get_meta("COSEC Credential").get_field("cred_type").options.split("\n")
	raw = str(raw_cred_type)
	matching = [o for o in options if o.startswith(f"{raw} -")]
	return matching[0] if matching else options[0]


def _mark_credentials_deleted(command_row):
	"""Handle Delete Credential (cmd-id 2) and Delete All Credentials (cmd-id 5)
	responses by marking the matching local COSEC Credential record(s) Deleted."""
	params = json.loads(command_row.parameters) if command_row.parameters else {}
	user_id = params.get("user-id")
	cred_type = params.get("cred-type")

	filters = {"enrolled_on_device": command_row.device, "status": "Active"}
	if user_id:
		employee = frappe.db.get_value("COSEC Employee", {"cosec_user_id": user_id}, "name")
		if not employee:
			return
		filters["employee"] = employee
	if cred_type:
		filters["cred_type"] = _label_cred_type(cred_type)

	for cred_name in frappe.get_all("COSEC Credential", filters=filters, pluck="name"):
		frappe.db.set_value("COSEC Credential", cred_name, "status", "Deleted")


def _store_credential_from_response(command_row, extra: dict):
	params = json.loads(command_row.parameters) if command_row.parameters else {}
	user_id = params.get("user-id")
	if not user_id:
		return
	employee = frappe.db.get_value("COSEC Employee", {"cosec_user_id": user_id}, "name")
	if not employee:
		return
	template = extra.get("data-1") or ""
	cred_type_label = _label_cred_type(params.get("cred-type", 3))
	# On a fresh Enroll, replace any existing Active credential of the same
	# type/index for this employee on this device rather than accumulating
	# duplicates (e.g. re-enrolling the same finger).
	existing = frappe.get_all(
		"COSEC Credential",
		filters={
			"employee": employee, "enrolled_on_device": command_row.device,
			"cred_type": cred_type_label, "status": "Active",
		},
		pluck="name",
	)
	for name in existing:
		frappe.db.set_value("COSEC Credential", name, "status", "Deleted")

	cred = frappe.new_doc("COSEC Credential")
	cred.employee = employee
	cred.cred_type = cred_type_label
	cred.cred_index = params.get("finger-no", 1)
	cred.enrolled_on_device = command_row.device
	cred.template_data = template
	cred.last_synced = frappe.utils.now()
	cred.insert(ignore_permissions=True)


# ---------------------------------------------------------------------------
# 4. Get Configuration / Update Configuration
# ---------------------------------------------------------------------------
@frappe.whitelist(allow_guest=True)
def getconfig():
	args = frappe.local.form_dict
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
	args = frappe.local.form_dict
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
	args = frappe.local.form_dict
	serial_no = args.get("serial-no")
	seq_no = args.get("seq-no")
	evt_id = str(args.get("evt_id") or args.get("evt-id") or "")

	if not frappe.db.exists("COSEC Device", serial_no):
		_get_or_create_device(serial_no, args.get("device-type", "0"))

	# De-duplicate re-sent events using (device, seq_no).
	if seq_no and frappe.db.exists("COSEC Device Event", {"device": serial_no, "seq_no": seq_no}):
		return _text("status=1")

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

	return _text("status=1")
