README for Ingesting Signal Strength Data from NOAA GOES DADDS

Process created by C. Riddel 
May 2025

Runs daily via Scheduled Task: 
Python_Imports/add signal strength

Main Files:
Python_Scripts\Import\add_sig.py

Uses aq_api_client_admin.py to connect to AQTS API
Uses Token generated from DADDS website

The API function files use a token assigned to a user, if switching administrator, they will need to create an account here:https://dadds-dcs.data.nesdis.noaa.gov. They will then need to create a new token under Other > Developer > Overview > API Keys > Regenerate Key   

When run, add_sig.py obtains signal strength data for snow stations from https://dadds-dcs.data.nesdis.noaa.gov/. It then adds the data to snow stations in Aquarius. Signal Strength is transmitted in the telemetry message for snow stations, but the way our DCS Toolkit is configured does not allow this data to be decoded with other parameters, so we must access it via Field Test.

The Logfile for errors is stored under AQ_Logs\signal_strength_alert_MM_YEAR.txt