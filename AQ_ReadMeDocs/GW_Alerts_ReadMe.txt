README for Sending Weekly PGOWN Alerts 

Process created by C. Riddel 
Spring 2023

Runs weekly on Monday mornings via Scheduled Task: 
AQTS_Reports\GWAlerts

Main Files:
Python_Scripts\Aq_Alerts\gw_alert.py

Uses aq_api_client_admin.py to connect to AQTS API
Uses GMAIL login info - uses tokens generated in the GMail UI rather than a password - these tokens will need to be updated periodically - check the logfile for errors involving SMTP library

Email address: donotreply.bcgovaquarius@gmail.com
Recovery email address: aquarius@gov.bc.ca

When run, gw_alert.py obtains data from AQTS for Active Telemetry Groundwater Locations which either:
1. Have not had groundwater level data ingested for more than 72 hours
2. Have battery voltage less than 12 V in the previous week

An email is then sent to each Groundwater Technician or Specialist with a list of problem well locations, CC to Aquarius Administrator and PGOWN program manager.

When new wells are added in AQTS, the Administrator will need to manually update contact spreadsheet.
C:\Users\Public\Documents\Python_Scripts\Aq_Alerts\gw_contacts.csv

The Logfile for errors is stored under AQ_Logs\log_alert_MM_YEAR.txt