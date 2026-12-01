README for Creating New Groundwater ArcGIS Online Layer

Process created by C. Riddel 
May 2025

Runs daily via Scheduled Task: 
AGOL\CreateGWLayer

Main Files:
Python_Scripts\AGOL\AGOLGWOutput.py

Uses aq_api_client_admin.py to connect to AQTS API
Uses AGOL_Connect.py to connect to AGOL API

Both API function files use ENV variables, if switching user, these will need to be updated.

When run, AGOLGWOutput.py obtains data from AQTS for PGOWN Locations. It saves a CSV file locally:
Python_Scripts\AGOL\GW_All.csv

It then updates the pre-existing feature layer in ArcGIS Online. There is a public view of the layer which populates the Web Application.

If switching user, the new user will need to contact DataBC to have the layer and corresponding view transferred to them, as apparently only layers belonging to a user can be updated via API with the same credentials. The new user will need a non-enterprise AGOL account (username/password instead of IDIR authenticated). Open a ticket with DataBC to obtain this. There is a function in AGOL_Connect.py to create new feature layers if needed.

If the new user must create new layers, the new view will need to be made public by DataBC, but know that they are hesitant to create new layers.

The Logfile for errors is stored under AQ_Logs\log_agol_gw_MM_YEAR.txt