README for Sending Daily Hydrometric Alerts 

Process created by C. Riddel 
Spring 2024

Runs nightly via Scheduled Task: 
AQTS_Reports\DailyHydAlert

Main Files:
Python_Scripts\Aq_Alerts\daily_hyd_alert.py

Uses aq_api_client_admin.py to connect to AQTS API
Uses GMAIL login info - uses tokens generated in the GMAIL UI rather than a password - these tokens will need to be updated periodically - check the logfile for errors involving SMTP library

Authentication uses Windows ENV variables, if switching user, these will need to be updated.

Email address: donotreply.bcgovaquarius@gmail.com
Recovery email address: aquarius@gov.bc.ca

When run, daily_hyd_alert.py obtains data from AQTS for Active Telemetry Hydrometric Locations with a 'Provincial Hydrometric Network' tag which have a difference in stage of more than 1 m over the last 24 hours.

An email is then sent to Hydrometrics Supervisor with a list of problem well locations.

The Logfile for errors is stored under AQ_Logs\log_alert_hyd_MM_YEAR.txt