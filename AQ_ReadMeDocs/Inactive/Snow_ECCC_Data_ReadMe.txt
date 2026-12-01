README for Creating New Groundwater ArcGIS Online Layers

Process created by C. Riddel 
November 2024

Runs daily via Scheduled Task: 
Python_Imports\eccc data append

Main Files:
Python_Scripts\ECCC\eccc_data.py
Python_Scripts\ECCC\mcculloch_data.py

Uses aq_api_client_admin.py to connect to AQTS API

When run, eccc_data.py obtains snow depth and air temp data from https://api.weather.gc.ca/collections/climate-hourly and appends to Puntzi Mountain Snow Station (1C22AP) in Aquarius.
When run, mcculloch_data.py obtains cumulative precip and snow depth data from https://dd.weather.gc.ca/observations/swob-ml/partners/bc-tran/ and appends it to McCulloch Station in Aquarius - this is BC Transportation Data, but we pull it from the ECCC Data Mart. There was also a section of the script obtaining BC Fire Weather data (air temp), but the ASWS is now pulling that data directly via GOES, and there were issues with the BC Forests data hub, so that ingest has been stopped as of Jan 8, 2025. 

The Logfiles for errors are stored under AQ_Logs\log_eccc_MM_YEAR.txt
and
AQ_Logs\log_mcculloch_MM_YEAR.txt
respectively.