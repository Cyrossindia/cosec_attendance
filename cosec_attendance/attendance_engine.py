# Copyright (c) 2026, COSEC Attendance and contributors
# For license information, please see license.txt
"""
Core punch -> Attendance Record processing engine.

v1 scope / known simplifications:
  - N-punch handling beyond 2 punches takes first-punch as IN and
    last-punch as OUT; no detailed IN/OUT pair segmentation yet.
  - Net Work Hours Policy's "Eligible Hours Only" mode currently falls back
    to Gross Duration.
  - Absentee Policy's "Both-Sided" club/cover rule only converts a
    Week-Off/Holiday to Absent if the *next* day has already been
    processed at the time this day runs.
"""
import frappe
from frappe.utils import get_datetime, getdate, time_diff_in_hours, add_days


def get_effective_policy(policy_doctype, employee_doc, employee_fieldname):
	value = employee_doc.get(employee_fieldname)
	if value:
		return frappe.get_doc(policy_doctype, value)
	default_name = frappe.db.get_value(policy_doctype, {"is_default": 1, "disabled": 0}, "name")
	if default_name:
		return frappe.get_doc(policy_doctype, default_name)
	frappe.throw(f"No default {policy_doctype} is configured, and none is assigned to {employee_doc.name}.")


ENTERPRISE_GROUP_FIELDS_BY_SPECIFICITY = [
	"section", "department", "branch", "organization",
	"category", "grade", "designation",
	"custom_group_1", "custom_group_2", "custom_group_3",
]


def get_shift_for_date(employee, date):
	rows = frappe.get_all(
		"Shift Assignment",
		filters={"employee": employee, "from_date": ["<=", date]},
		fields=["name", "shift_configuration", "to_date"],
		order_by="from_date desc",
	)
	for row in rows:
		if not row.to_date or getdate(row.to_date) >= getdate(date):
			return row.shift_configuration
	return None


def get_week_off_group_for_employee(employee_doc):
	for fieldname in ENTERPRISE_GROUP_FIELDS_BY_SPECIFICITY:
		group = employee_doc.get(fieldname)
		if not group:
			continue
		week_off_group = frappe.db.get_value(
			"Shift Schedule", {"enterprise_group": group, "week_off_group": ["is", "set"]}, "week_off_group"
		)
		if week_off_group:
			return week_off_group
	return None


WEEKDAY_FIELD = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]


def is_week_off(employee_doc, date):
	group_name = get_week_off_group_for_employee(employee_doc)
	if not group_name:
		return False
	group = frappe.get_doc("Week Off Group", group_name)
	weekday = getdate(date).weekday()
	return bool(group.get(WEEKDAY_FIELD[weekday]))


def is_holiday(employee_doc, date):
	schedules = frappe.get_all(
		"Holiday Schedule",
		filters={"from_date": ["<=", date], "to_date": [">=", date], "disabled": 0},
		fields=["name"],
	)
	for sched in schedules:
		if frappe.db.exists("Holiday", {"parent": sched.name, "holiday_date": date}):
			return True
	return False


def get_attendance_period_bounds(attendance_policy, date):
	date = getdate(date)
	if attendance_policy.attendance_period_type == "Calendar Month":
		start = date.replace(day=1)
		if date.month == 12:
			end = date.replace(day=31)
		else:
			end = add_days(date.replace(month=date.month + 1, day=1), -1)
		return start, end

	start_day = attendance_policy.custom_period_start_day or 1
	if date.day >= start_day:
		start = date.replace(day=start_day)
		next_month = date.month + 1 if date.month < 12 else 1
		next_year = date.year if date.month < 12 else date.year + 1
		end = add_days(date.replace(year=next_year, month=next_month, day=start_day), -1)
	else:
		prev_month = date.month - 1 if date.month > 1 else 12
		prev_year = date.year if date.month > 1 else date.year - 1
		start = date.replace(year=prev_year, month=prev_month, day=start_day)
		end = add_days(date.replace(day=start_day), -1)
	return start, end


def count_prior_occurrences_in_period(employee, period_start, before_date, fieldname):
	return frappe.db.count(
		"Attendance Record",
		filters={
			"employee": employee,
			"attendance_date": ["between", [period_start, add_days(before_date, -1)]],
			fieldname: [">", 0],
		},
	)


def upsert_attendance_record(employee, date, **kwargs):
	record_name = f"{employee}-{date}"
	if frappe.db.exists("Attendance Record", record_name):
		record = frappe.get_doc("Attendance Record", record_name)
		if record.is_locked:
			frappe.throw(
				f"Attendance Record {record_name} is locked by a Monthly Attendance Process. "
				"Use an Attendance Correction to change it."
			)
	else:
		record = frappe.new_doc("Attendance Record")
		record.employee = employee
		record.attendance_date = date

	for key, value in kwargs.items():
		record.set(key, value)
	record.processed_on = frappe.utils.now()

	if record.is_new():
		record.insert(ignore_permissions=True)
	else:
		record.save(ignore_permissions=True)
	return record


def apply_club_cover(employee, employee_doc, date, status):
	absentee_policy = get_effective_policy("Absentee Policy", employee_doc, "absentee_policy")

	prev_record = frappe.db.get_value("Attendance Record", f"{employee}-{add_days(date, -1)}", "status")
	prev_is_absent = prev_record == "Absent"

	if absentee_policy.club_cover_sides == "Single-Sided":
		trigger = prev_is_absent
	else:
		next_record = frappe.db.get_value("Attendance Record", f"{employee}-{add_days(date, 1)}", "status")
		trigger = prev_is_absent and next_record == "Absent"

	if not trigger:
		return status
	if status == "Week Off" and absentee_policy.convert_weekoff_to_absent:
		return "Absent"
	if status == "Holiday" and absentee_policy.convert_holiday_to_absent:
		return "Absent"
	return status


def apply_late_early_period_limits(employee, employee_doc, date, attendance_policy, status, late_by, early_by):
	period_start, _ = get_attendance_period_bounds(attendance_policy, date)
	remarks = []

	if late_by > 0:
		late_policy = get_effective_policy("Late IN Policy", employee_doc, "late_in_policy")
		if late_policy.max_late_ins_allowed_per_period:
			prior = count_prior_occurrences_in_period(employee, period_start, date, "late_by_minutes")
			if prior + 1 > late_policy.max_late_ins_allowed_per_period:
				status, remarks = _apply_action(late_policy.action_on_exceed, status, remarks, "Late-IN limit exceeded")

	if early_by > 0:
		early_policy = get_effective_policy("Early OUT Policy", employee_doc, "early_out_policy")
		if early_policy.max_early_outs_allowed_per_period:
			prior = count_prior_occurrences_in_period(employee, period_start, date, "early_by_minutes")
			if prior + 1 > early_policy.max_early_outs_allowed_per_period:
				status, remarks = _apply_action(early_policy.action_on_exceed, status, remarks, "Early-OUT limit exceeded")

	return status, remarks


def _apply_action(action, status, remarks, reason):
	if action == "Mark Half Day" and status == "Present":
		status = "Half Day"
		remarks.append(f"{reason}: marked Half Day")
	elif action == "Mark Absent":
		status = "Absent"
		remarks.append(f"{reason}: marked Absent")
	elif action == "Salary Deduction":
		remarks.append(f"{reason}: flagged for salary deduction (no payroll integration in this app)")
	return status, remarks


def process_employee_day(employee_name, date):
	from cosec_attendance.leave_engine import get_approved_leave_for_date, post_coff_accrual

	employee = frappe.get_doc("COSEC Employee", employee_name)
	attendance_policy = get_effective_policy("Attendance Policy", employee, "attendance_policy")

	shift_name = get_shift_for_date(employee_name, date)
	shift = frappe.get_doc("Shift Configuration", shift_name) if shift_name else None

	day_events = frappe.get_all(
		"COSEC Device Event",
		filters={
			"employee": employee_name,
			"evt_id": "101 - User Allowed (Access)",
			"consumed_by_daily_process": 0,
			"event_datetime": ["between", [f"{date} 00:00:00", f"{date} 23:59:59"]],
		},
		fields=["name", "event_datetime"],
		order_by="event_datetime asc",
	)

	if not day_events:
		leave = get_approved_leave_for_date(employee_name, date)
		if leave:
			status = "On Leave"
		elif is_holiday(employee, date):
			status = apply_club_cover(employee_name, employee, date, "Holiday")
		elif is_week_off(employee, date):
			status = apply_club_cover(employee_name, employee, date, "Week Off")
		else:
			status = "Absent"
		return upsert_attendance_record(
			employee_name, date, status=status, shift_configuration=shift_name,
			total_punches=0, gross_hours=0, net_work_hours=0,
		)

	punch_times = [get_datetime(e.event_datetime) for e in day_events]
	first_punch, last_punch = punch_times[0], punch_times[-1]
	gross_hours = time_diff_in_hours(last_punch, first_punch) if last_punch != first_punch else 0
	net_work_hours = gross_hours

	late_by_minutes = 0
	early_by_minutes = 0
	status = "Present"
	overtime_hours = 0

	if shift:
		late_policy = get_effective_policy("Late IN Policy", employee, "late_in_policy")
		early_policy = get_effective_policy("Early OUT Policy", employee, "early_out_policy")
		overtime_policy = get_effective_policy("Overtime Policy", employee, "overtime_policy")

		shift_start = get_datetime(f"{date} {shift.start_time}")
		shift_end = get_datetime(f"{date} {shift.end_time}")
		if shift.is_night_shift and shift_end <= shift_start:
			shift_end = frappe.utils.add_to_date(shift_end, days=1)

		grace_late = late_policy.grace_period_minutes or 0
		grace_early = early_policy.grace_period_minutes or 0

		late_minutes = (first_punch - shift_start).total_seconds() / 60
		if late_minutes > grace_late:
			late_by_minutes = int(late_minutes)

		early_minutes = (shift_end - last_punch).total_seconds() / 60
		if early_minutes > grace_early:
			early_by_minutes = int(early_minutes)

		if shift.attendance_calculation_type == "Shift Based":
			min_full = shift.min_hours_full_day or 0
			min_half = shift.min_hours_half_day or 0
		else:
			min_full = shift.custom_min_hours_full_day or 0
			min_half = shift.custom_min_hours_half_day or 0

		if min_full and net_work_hours >= min_full:
			status = "Present"
		elif min_half and net_work_hours >= min_half:
			status = "Half Day"
		elif min_full or min_half:
			status = "Absent"

		if min_full and net_work_hours > min_full:
			excess = net_work_hours - min_full
			max_ot = overtime_policy.max_overtime_hours_per_day
			overtime_hours = min(excess, max_ot) if max_ot else excess
			min_ot_minutes = overtime_policy.min_overtime_duration_minutes or 0
			if overtime_hours * 60 < min_ot_minutes:
				overtime_hours = 0

	extra_remarks = []
	if shift and (late_by_minutes or early_by_minutes):
		status, extra_remarks = apply_late_early_period_limits(
			employee_name, employee, date, attendance_policy, status, late_by_minutes, early_by_minutes
		)

	record = upsert_attendance_record(
		employee_name, date,
		status=status,
		shift_configuration=shift_name,
		first_punch=first_punch,
		last_punch=last_punch,
		total_punches=len(punch_times),
		gross_hours=round(gross_hours, 2),
		net_work_hours=round(net_work_hours, 2),
		late_by_minutes=late_by_minutes,
		early_by_minutes=early_by_minutes,
		overtime_hours=round(overtime_hours, 2),
		remarks="; ".join(extra_remarks) if extra_remarks else None,
	)

	if overtime_hours:
		post_coff_accrual(employee_name, date, overtime_hours)

	for event in day_events:
		frappe.db.set_value("COSEC Device Event", event.name, "consumed_by_daily_process", 1)

	return record


def run_daily_process(process_date, enterprise_group=None):
	filters = {"status": "Active"}
	if enterprise_group:
		matches = []
		for fieldname in ENTERPRISE_GROUP_FIELDS_BY_SPECIFICITY + ["organization", "branch"]:
			matches += frappe.get_all("COSEC Employee", filters={**filters, fieldname: enterprise_group}, pluck="name")
		employees = sorted(set(matches))
	else:
		employees = frappe.get_all("COSEC Employee", filters=filters, pluck="name")

	errors = []
	count = 0
	for employee_name in employees:
		try:
			process_employee_day(employee_name, process_date)
			count += 1
		except Exception:
			errors.append(f"{employee_name}: {frappe.get_traceback()}")
	frappe.db.commit()
	return count, errors


def run_monthly_process(period_start, period_end, enterprise_group=None):
	filters = {"attendance_date": ["between", [period_start, period_end]]}
	records = frappe.get_all("Attendance Record", filters=filters, pluck="name")
	errors = []
	count = 0
	for record_name in records:
		try:
			frappe.db.set_value("Attendance Record", record_name, "is_locked", 1)
			count += 1
		except Exception:
			errors.append(f"{record_name}: {frappe.get_traceback()}")
	frappe.db.commit()
	return count, errors


def apply_correction(correction_doc):
	record_name = f"{correction_doc.employee}-{correction_doc.attendance_date}"
	if not frappe.db.exists("Attendance Record", record_name):
		frappe.throw(f"No Attendance Record found for {correction_doc.employee} on {correction_doc.attendance_date}.")

	record = frappe.get_doc("Attendance Record", record_name)
	field_map = {
		"Status": "status",
		"First Punch": "first_punch",
		"Last Punch": "last_punch",
		"Net Work Hours": "net_work_hours",
		"Overtime Hours": "overtime_hours",
	}
	fieldname = field_map.get(correction_doc.field_changed)
	if fieldname:
		correction_doc.db_set("old_value", record.get(fieldname), update_modified=False)
		record.set(fieldname, correction_doc.new_value)
	record.is_manually_edited = 1
	record.remarks = f"{(record.remarks or '')}\nCorrected via {correction_doc.name}: {correction_doc.reason}".strip()
	record.flags.ignore_permissions = True
	record.save(ignore_permissions=True)
