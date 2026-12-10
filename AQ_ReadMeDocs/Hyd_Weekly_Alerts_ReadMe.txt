README for Sending Weekly Hydrometric Alerts 

Process created by C. Riddel 
Spring 2024

Runs weekly on Monday mornings via Scheduled Task: 
AQTS_Reports\WeeklyHydAlert

Main Files:
Python_Scripts\Aq_Alerts\weekly_hyd_alert.py

Uses API_auth.py to connect to AQTS API
Uses GMAIL login info - uses tokens generated in the GMAIL UI rather than a password - these tokens will need to be updated periodically - check the logfile for errors involving SMTP library

Email address: donotreply.bcgovaquarius@gmail.com
Recovery email address: aquarius@gov.bc.ca

When run, weekly_hyd_alert.py obtains data from AQTS for Active Telemetry Hydrometric Locations with a 'Provincial Hydrometric Network' tag which either:
1. Have not had stage data ingested for more than 72 hours
2. Have battery voltage less than 12 V in the previous week

An email is then sent to Hydrometrics Supervisor with a list of problem locations.

The Logfile for errors is stored under AQ_Logs\log_alert_hyd_weekly_MM_YEAR.txt