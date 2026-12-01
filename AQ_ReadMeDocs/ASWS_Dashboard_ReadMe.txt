README for ASWS Dashboard Reporting

Process created by A. Loeppky and C. Riddel 
2025

Runs daily via Scheduled Task: 
AQTS_Reports\ASWS_Dashboard

Main Files:
Python_Scripts\Aq_Alerts\asws_dashboard.py

Uses aq_api_client_admin.py to connect to AQTS API
Uses GMAIL login info - uses tokens generated in the GMail UI rather than a password - these tokens will need to be updated periodically - check the logfile for errors involving SMTP library

Email address: donotreply.bcgovaquarius@gmail.com
Recovery email address: aquarius@gov.bc.ca

Sends out a report on all automated snow weather stations to the members of the snow team (CC Aquarius Administrator). The report code was written by Andrew Loeppky.

The Logfile for errors is stored under AQ_Logs\log_asws_dash_MM_YEAR.txt