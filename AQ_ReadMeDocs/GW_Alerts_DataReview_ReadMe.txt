README for Sending Monthly PGOWN Alerts for In Review Data 

Process created by C. Riddel 
Spring 2026

Runs monthly on 1st via Scheduled Task: 
AQTS_Reports\GWAlerts_DataReview

Main Files:
Python_Scripts\Aq_Alerts\gw_alert_datareview.py

Uses aq_api_client_admin.py to connect to AQTS API
Uses GMAIL login info - uses tokens generated in the GMail UI rather than a password - these tokens will need to be updated periodically - check the logfile for errors involving SMTP library

Email address: donotreply.bcgovaquarius@gmail.com
Recovery email address: aquarius@gov.bc.ca

When run, gw_alert_datareview.py obtains data from AQTS for Active Telemetry Groundwater Locations which have "In Review" data over the last year.

An email is then sent to Groundwater Specialist with a list of well locations, CC to Aquarius Administrator and PGOWN program manager.

The Logfile for errors is stored under AQ_Logs\log_alert_MM_YEAR.txt