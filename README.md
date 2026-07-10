# COSEC Attendance

An **independent** Frappe/ERPNext module that replicates Matrix COSEC's
Time & Attendance, Shifts & Schedule, and Leave Management functionality
end-to-end — masters, policies, shift engine, device Push-API integration,
daily/monthly attendance processing, leave management, and reports.

This app does **not** depend on the `hr` app. It ships its own Employee
master (`COSEC Employee`), its own Shift/Attendance/Leave doctypes, and its
own reports. It optionally links to core ERPNext `Employee` (a plain text
reference field, not a hard Link dependency) if you want to cross-reference
payroll data later — nothing breaks if `hr` isn't installed.

## Build phases
- **Phase 1 (this commit)**: app skeleton, Enterprise Group, COSEC Employee,
  COSEC Device, and all seven Attendance/Absentee/Overtime/Net-Work-Hours/
  Late-IN/Early-OUT/C-OFF policy DocTypes.
- Phase 2: Shift Configuration, Week Off Group, Holiday Schedule, Shift
  Schedule / Manage Shift.
- Phase 3: Device Push API endpoints (login/poll/getcmd/setevent/...),
  COSEC Punch Log, COSEC Command Queue.
- Phase 4: Daily/Monthly Attendance Process, Attendance Record, Attendance
  Correction.
- Phase 5: Leave Type, Leave Group, Accrual Policy, Leave Application,
  Leave Balance.
- Phase 6: Reports (Attendance Register, Muster Roll, Monthly Hours
  Summary, Exceptions dashboard, etc.)

## Install
```
bench get-app cosec_attendance /path/to/this/repo
bench --site yoursite.local install-app cosec_attendance
```
