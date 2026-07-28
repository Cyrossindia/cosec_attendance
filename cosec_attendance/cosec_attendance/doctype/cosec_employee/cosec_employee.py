# Copyright (c) 2026, COSEC Attendance and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document


class COSECEmployee(Document):
	def validate(self):
		# Assigning a device is meant to be entirely optional -- but if a
		# row gets added (e.g. by clicking "+ Add Row") and left with no
		# Device selected, Frappe's own mandatory-field check on that row
		# blocks saving the whole document. Silently drop any such empty
		# rows here, before that check runs, rather than forcing the user
		# to manually delete them.
		if self.device_assignments:
			self.device_assignments = [row for row in self.device_assignments if row.device]

	@frappe.whitelist()
	def convert_photo_to_base64(self):
		"""Reads the file attached in photo_upload directly via Frappe's own
		File doctype and returns it base64-encoded. Done server-side rather
		than via client-side fetch()/FileReader, which proved unreliable
		(likely fighting private-file auth/CORS specifics in the browser) --
		reading the file directly through Frappe's own File API sidesteps
		all of that."""
		import base64

		if not self.photo_upload:
			frappe.throw("No photo attached in 'Upload Photo' yet.")

		file_doc = frappe.get_doc("File", {"file_url": self.photo_upload})
		content = file_doc.get_content()
		if isinstance(content, str):
			content = content.encode("utf-8")
		return base64.b64encode(content).decode("ascii")

	@frappe.whitelist()
	def push_user_to_all_devices(self):
		from cosec_attendance.device_provisioning import push_user_to_all_devices

		succeeded, errors = push_user_to_all_devices(self)
		msg = f"Pushed User Configuration to {succeeded} device(s)."
		if errors:
			msg += "<br><br><b>Errors:</b><br>" + "<br>".join(errors)
		frappe.msgprint(msg, title="Push User to Devices", indicator="green" if not errors else "orange")
		return succeeded

	@frappe.whitelist()
	def enroll_credential(self, device, cred_type, count=1):
		from cosec_attendance.device_provisioning import enroll_credential

		return enroll_credential(self, device, cred_type, count)

	@frappe.whitelist()
	def get_credential(self, device, cred_type):
		from cosec_attendance.device_provisioning import get_credential

		return get_credential(self, device, cred_type)

	@frappe.whitelist()
	def set_credential(self, device, cred_type):
		from cosec_attendance.device_provisioning import set_credential

		return set_credential(self, device, cred_type)

	@frappe.whitelist()
	def delete_credential(self, device, cred_type):
		from cosec_attendance.device_provisioning import delete_credential

		return delete_credential(self, device, cred_type)

	@frappe.whitelist()
	def delete_all_credentials(self, cred_type):
		from cosec_attendance.device_provisioning import delete_all_credentials

		queued, errors = delete_all_credentials(self, cred_type)
		msg = f"Queued Delete All Credentials on {queued} device(s)."
		if errors:
			msg += "<br><br><b>Errors:</b><br>" + "<br>".join(errors)
		frappe.msgprint(msg, title="Delete All Credentials", indicator="green" if not errors else "orange")
		return queued

	@frappe.whitelist()
	def get_credential_count(self, device, cred_type):
		from cosec_attendance.device_provisioning import get_credential_count

		return get_credential_count(self, device, cred_type)

	@frappe.whitelist()
	def delete_user(self, devices):
		from cosec_attendance.device_provisioning import delete_user

		if isinstance(devices, str):
			devices = frappe.parse_json(devices)
		queued, errors = delete_user(self, devices)
		msg = f"Queued Delete User on {queued} device(s)."
		if errors:
			msg += "<br><br><b>Errors:</b><br>" + "<br>".join(errors)
		frappe.msgprint(msg, title="Delete User", indicator="green" if not errors else "orange")
		return queued

	@frappe.whitelist()
	def get_user_photo(self, device):
		from cosec_attendance.device_provisioning import get_user_photo

		return get_user_photo(self, device)

	@frappe.whitelist()
	def set_user_photo(self, device):
		from cosec_attendance.device_provisioning import set_user_photo

		return set_user_photo(self, device)

	@frappe.whitelist()
	def assign_devices(self, devices):
		"""Adds a Devices-tab row for each given device, skipping any this
		employee is already assigned to. Used by the bulk 'Assign Device(s)'
		action on the COSEC Employee list view."""
		if isinstance(devices, str):
			devices = frappe.parse_json(devices)

		existing = {row.device for row in (self.device_assignments or [])}
		added = 0
		for device in devices:
			if device in existing:
				continue
			self.append("device_assignments", {"device": device, "status": "Not Enrolled"})
			added += 1

		if added:
			self.save(ignore_permissions=True)
			frappe.db.commit()
		return added

	@frappe.whitelist()
	def get_linked_documents_summary(self):
		"""Returns [{"doctype": ..., "count": ...}, ...] for every document
		type currently linked to this employee -- used to build the
		warning dialog before a cascading delete."""
		from frappe.desk.form.linked_with import get_linked_docs, get_linked_doctypes

		linkinfo = get_linked_doctypes("COSEC Employee")
		linked = get_linked_docs("COSEC Employee", self.name, linkinfo=linkinfo)
		summary = []
		for dt, docs in linked.items():
			if docs:
				summary.append({"doctype": dt, "count": len(docs)})
		return summary

	@frappe.whitelist()
	def delete_with_linked_documents(self):
		"""Deletes every linked document first, then this employee itself.
		Only ever call this AFTER the user has explicitly confirmed via the
		warning dialog (see cosec_employee.js) -- this is a genuinely
		destructive, irreversible bulk-delete operation."""
		from frappe.desk.form.linked_with import get_linked_docs, get_linked_doctypes

		linkinfo = get_linked_doctypes("COSEC Employee")
		linked = get_linked_docs("COSEC Employee", self.name, linkinfo=linkinfo)

		deleted_count = 0
		failed = []
		for dt, docs in linked.items():
			for d in docs:
				doc_name = d.get("name")
				try:
					frappe.delete_doc(dt, doc_name, force=True, ignore_permissions=True)
					deleted_count += 1
				except Exception:
					failed.append(f"{dt} {doc_name}")
					frappe.log_error(frappe.get_traceback(), f"Failed to delete linked {dt} while cascading delete of {self.name}")

		frappe.delete_doc("COSEC Employee", self.name, ignore_permissions=True)
		frappe.db.commit()
		return {"deleted_count": deleted_count, "failed": failed}