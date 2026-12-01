README for Sending Weekly PGOWN Alerts 

Process created by C. Riddel 
Summer 2025

Runs daily at 10 am via Scheduled Task: 
AQTS_Reports\StaleDataAlert

Main Files:
Python_Scripts\Aq_Alerts\stale_data_alert.py

Uses aq_api_client_admin.py to connect to AQTS API
Uses GMAIL login info - uses tokens generated in the GMail UI rather than a password - these tokens will need to be updated periodically - check the logfile for errors involving SMTP library

Email address: donotreply.bcgovaquarius@gmail.com
Recovery email address: aquarius@gov.bc.ca

When run, stale_data_alert.py obtains data from AQTS for Active Telemetry Time-series which have had data appended in the last 90 days, but no data appended in the last 2 days.

An email is then sent with the list of stale time-series to the Aquarius Administrator.

The Logfile for errors is stored under AQ_Logs\stale_alert_MM_YEAR.txt