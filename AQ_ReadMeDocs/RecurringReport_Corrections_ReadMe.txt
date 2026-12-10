README adding new Recurring Reports

Process created by C. Riddel 
Spring 2024
Updated August 2025

Runs every morning via Scheduled Tasks: 
AQTS_Reports\RerunFailedReports  

Main Files:
Python_Scripts\WebPortal_Reports\CheckForMissingReports.py

Uses aq_api_client_admin.py to connect to AQTS API

When run, CheckForMissingReports.py checks AQTS to see if any Recurring Reports have not ran because the location has not yet been added to Recurring Reports. If it is not been added, the script adds it to Recurring Reports (process in AQTS).

The Logfile for errors is stored under AQ_Logs\log_failedreports_MM_YEAR.txt

Note that "Failed Reports" instead of "Missing Reports" is used throughout this task because the task used to check for failed reports (this is no longer an issue in Aquarius)