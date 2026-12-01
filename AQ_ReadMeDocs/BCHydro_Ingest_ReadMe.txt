Read Me for Data ingested into Aquarius from BC Hydro's FTP Site

Script created by J. Fraser 2021-2023

Main files:
\Python_Scripts\Import\bch_ftp_import_prod.py
\Data\Temp\BCHydro_Loc_List_PROD.csv

Date files replaced every hour:
\Data\Temp\ExternalAirTempHourly.csv
\Data\Temp\ExternalPrecipNativeSecondary.csv
\Data\Temp\ExternalSnowDepthNative.csv
\Data\Temp\ExternalSnowWaterEqNative.csv

Runs as part of the hourly ingest batch file
hourly_python_batch.bat
*Run every hour :06
Py_AQTS_Reports/HourlyIngest

This script pulls four files (one for each parameter) from BC Hydro's FTP. Data is then filtered by the csv file and ingested into AQTS.
In order to add new stations to this process, add the station in AQTS and then add it to \Data\Temp\BCHydro_Loc_List_PROD.csv. Ensure you have the correct BC Hydro Name - you will need to look it up in the data files which are also stored under \Data\Temp.  

