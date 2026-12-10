Most of the data ingest scripts were written by a contractor prior to Carmen starting. Scripts created by Carmen generally follow the existing format for consistency - there are likely improvements that can be made.

Most run hourly, while a few run daily. 

**Arguably, the most important hourly script is bch_ftp_import_prod.py which ingests snow weather station data from BC Hydro's FTP site, as this data is used by the River Forecast Centre for flood/drought forecasting. Make sure this one is working before all. See the BCHydro_Ingest_ReadMe for more info.

hourly_python_batch.bat
*Run every hour :06
Py_AQTS_Reports/HourlyIngest
See batch file for items ran

daily_python_batch.bat
*Run daily at 9:35 am
Py_AQTS_Reports/Daily Ingest
See batch file for items ran
\Python_Scripts\Functions\file_cleanup_report.py sends a daily email to make sure that data are not backlogged


Most scripts have an accompanying config file found in "Python_Scripts\Import\Config". These files will tell you which Aquarius locations the script appends data to.

Log files do not currently exist for most of these scripts, so debugging may be difficult. You can run individual lines of a batch file in CMD line to see errors. 
