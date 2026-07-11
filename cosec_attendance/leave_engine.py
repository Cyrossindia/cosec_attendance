# Copyright (c) 2026, COSEC Attendance and contributors
# For license information, please see license.txt
"""
Leave balance ledger + accrual processing.

v1 scope / known simplifications:
  - Balance is a simple running sum of Leave Ledger Entry amounts; there is
    no FIFO consumption or per-accrual-batch expiry enforcement. An
    Accrual entry's `expiry_date` is recorded but not yet used to zero out
    unused balance automatically.
  - Leave Application approval = submission (no separate review step). Use
    Frappe's built-in Workflow feature on top of this doctype if you want
    a review step — no custom code needed for that.
  - Half-day leave combined with a partial day of actual attendance is not
    finely merged in attendance_engine.py.
"""
import frappe
from frappe.utils import date_diff, getdate


def get_leave_balance(employee, leave_type, as_of_date=None):
	as_of_date = as_of_date or frappe.utils.today()
	result = frappe.db.sql(
		"""
		select sum(amount) as balance
		from `tabLeave Ledger Entry`
		where employee=%s and leave_type=%s and posting_date<=%s
		""",
		(employee, leave_type, as_of_date),
	)
	return result[0][0] or 0 if result else 0


def get_effective_leave_group(employee_doc):
	if employee_doc.get("leave_group"):
		return employee_doc.get("leave_group")
	default_name = frappe.db.get_value("Leave Group", {"is_default": 1, "disabled": 0}, "name")
	return default_name


def post_ledger_entry(employee, leave_type, amount, posting_date, transaction_type,
                        leave_application=None, expiry_date=None, remarks=None):
	entry = frappe.new_doc("Leave Ledger Entry")
	entry.employee = employee
	entry.leave_type = leave_type
	entry.posting_date = posting_date
	entry.transaction_type = transaction_type
	entry.amount = amount
	entry.leave_application = leave_application
	entry.expiry_date = expiry_date
	entry.remarks = remarks
	entry.insert(ignore_permissions=True)
	return entry


def validate_leave_application(leave_app):
	days = date_diff(leave_app.to_date, leave_app.from_date) + 1
	if leave_app.is_half_day:
		days -= 0.5
	leave_app.total_leave_days = days

	leave_type = frappe.get_doc("Leave Type", leave_app.leave_type)
	if leave_type.requires_balance_check:
		balance = get_leave_balance(leave_app.employee, leave_app.leave_type, leave_app.from_date)
		if balance < days:
			frappe.throw(
				f"Insufficient {leave_type.leave_type_name} balance: {balance} available, {days} requested."
			)
	if leave_type.club_cover_notice_days:
		notice_given = date_diff(leave_app.from_date, frappe.utils.today())
		if notice_given < leave_type.club_cover_notice_days:
			frappe.msgprint(
				f"Note: {leave_type.leave_type_name} normally requires "
				f"{leave_type.club_cover_notice_days} days notice; this application gives {notice_given}.",
				indicator="orange",
			)


def post_leave_application_ledger_entry(leave_app):
	post_ledger_entry(
		leave_app.employee, leave_app.leave_type, -leave_app.total_leave_days,
		leave_app.from_date, "Application", leave_application=leave_app.name,
		remarks=f"Leave {leave_app.from_date} to {leave_app.to_date}",
	)


def reverse_leave_application_ledger_entry(leave_app):
	existing = frappe.get_all(
		"Leave Ledger Entry",
		filters={"leave_application": leave_app.name, "transaction_type": "Application"},
		pluck="name",
	)
	for name in existing:
		frappe.delete_doc("Leave Ledger Entry", name, ignore_permissions=True, force=True)


def run_accrual_process(as_of_date, enterprise_group=None):
	filters = {"status": "Active"}
	if enterprise_group:
		filters_list = []
		for fieldname in ["section", "department", "branch", "organization", "category", "grade",
		                   "designation", "custom_group_1", "custom_group_2", "custom_group_3"]:
			filters_list += frappe.get_all("COSEC Employee", filters={**filters, fieldname: enterprise_group}, pluck="name")
		employees = sorted(set(filters_list))
	else:
		employees = frappe.get_all("COSEC Employee", filters=filters, pluck="name")

	as_of = getdate(as_of_date)
	errors = []
	count = 0
	for employee_name in employees:
		try:
			employee = frappe.get_doc("COSEC Employee", employee_name)
			group_name = get_effective_leave_group(employee)
			if not group_name:
				continue
			group = frappe.get_doc("Leave Group", group_name)
			for row in group.leave_types:
				if row.accrual_frequency == "None" or not row.accrual_amount:
					continue
				due = (row.accrual_frequency == "Monthly") or (row.accrual_frequency == "Yearly" and as_of.month == 1 and as_of.day == 1)
				if not due:
					continue
				already_posted = frappe.db.exists(
					"Leave Ledger Entry",
					{
						"employee": employee_name, "leave_type": row.leave_type,
						"transaction_type": "Accrual", "posting_date": as_of_date,
					},
				)
				if already_posted:
					continue
				post_ledger_entry(employee_name, row.leave_type, row.accrual_amount, as_of_date, "Accrual")
			count += 1
		except Exception:
			errors.append(f"{employee_name}: {frappe.get_traceback()}")
	frappe.db.commit()
	return count, errors


def get_approved_leave_for_date(employee, date):
	rows = frappe.get_all(
		"Leave Application",
		filters={"employee": employee, "status": "Approved", "docstatus": 1,
		         "from_date": ["<=", date], "to_date": [">=", date]},
		fields=["name", "leave_type", "is_half_day"],
	)
	return rows[0] if rows else None


def post_coff_accrual(employee_name, attendance_date, overtime_hours):
	c_off_policy = None
	employee = frappe.get_doc("COSEC Employee", employee_name)
	if employee.get("c_off_policy"):
		c_off_policy = frappe.get_doc("C-OFF Policy", employee.c_off_policy)
	else:
		default_name = frappe.db.get_value("C-OFF Policy", {"is_default": 1, "disabled": 0}, "name")
		if default_name:
			c_off_policy = frappe.get_doc("C-OFF Policy", default_name)
	if not c_off_policy or not c_off_policy.min_overtime_hours_for_coff:
		return
	if overtime_hours < c_off_policy.min_overtime_hours_for_coff:
		return

	coff_leave_type = frappe.db.get_value("Leave Type", {"category": "C-OFF", "disabled": 0}, "name")
	if not coff_leave_type:
		return

	if c_off_policy.conversion_rule == "Hour for Hour":
		amount = round(overtime_hours / 8.0, 2)
	else:
		amount = int(overtime_hours // c_off_policy.min_overtime_hours_for_coff)
	if amount <= 0:
		return

	expiry_date = None
	if c_off_policy.coff_validity_days:
		expiry_date = frappe.utils.add_days(attendance_date, c_off_policy.coff_validity_days)

	already_posted = frappe.db.exists(
		"Leave Ledger Entry",
		{"employee": employee_name, "leave_type": coff_leave_type, "transaction_type": "Accrual",
		 "posting_date": attendance_date},
	)
	if already_posted:
		return

	post_ledger_entry(
		employee_name, coff_leave_type, amount, attendance_date, "Accrual",
		expiry_date=expiry_date,
		remarks=f"C-OFF earned from {overtime_hours}h overtime on {attendance_date}"
		+ (" (requires approval to avail)" if c_off_policy.requires_approval else ""),
	)
