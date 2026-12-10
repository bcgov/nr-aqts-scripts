README for Ingesting Fire Weather data into Aquarius

Process created by C. Riddel 
October 2026

Runs hourly via Scheduled Task: 
Py_AQTS_Reports/HourlyIngest (included in hourly batch file)
Py_AQTS_Reports/Ingest_FW_11pm Runs daily at 11:50 pm

Main Files:
Python_Scripts\Import\FW_append.py

Uses aq_api_client_admin.py to connect to AQTS API

API function files use ENV variables, if switching user, these will need to be updated.

When run, FW_Append.py obtains data from Environment Canada's DataMart and ingests it into AQTS. The DataMart only has the last 24 hours of data, so gaps are possible if there are issues with the code/task scheduling. I also have the script running once a day at 4:50 pm (11:50 pm UTC) so that it obtains the 11 pm data point for all time-series before the files switch over for the day. The data is usually updated at 47 min past the hour, so running it at 4:50/11:50 pm should get the data.

Stations are listed in the config:
Python_Scripts\Import\Config\bcws_snow.csv

The Logfile for errors is stored under AQ_Logs\log_fireweather_MM_YEAR.txt