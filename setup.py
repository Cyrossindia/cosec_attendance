from setuptools import setup, find_packages

with open("requirements.txt") as f:
	install_requires = f.read().strip().split("\n")

setup(
	name="cosec_attendance",
	version="0.1.0",
	description="Independent Matrix COSEC-style Time & Attendance module for Frappe",
	author="You",
	author_email="you@example.com",
	packages=find_packages(),
	zip_safe=False,
	include_package_data=True,
	install_requires=install_requires,
)
