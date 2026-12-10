README for Creating Location Export

Process created by C. Riddel 
June 2025

Runs daily via Scheduled Task: 
AQTS Reports/Export Locations

Main Files:
Python_Scripts\Metadata\export_loc.py

Uses aq_api_client_admin.py to connect to AQTS API
Uses AWS auth/Boto3 to connect to BCBox

The AQTS API uses ENV variables, if switching user, these will need to be updated.

When run, export_loc.py writes a public file containing all AQTS locations and metadata to an S3 bucket in BCBox. I created this file as many users were asking for it as it is not something that can currently be exported from WebPortal. It is my hope to eventually have this object in the data catalogue and/or as a geo warehouse layer.

The Logfile for errors is stored under AQ_Logs\log_loc_MM_YEAR.txt