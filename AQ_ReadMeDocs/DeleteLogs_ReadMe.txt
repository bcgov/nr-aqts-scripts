README for Deleting Logs

Process created by C. Riddel 
August 2024

Runs monthly via Scheduled Task: 
AQTS_Reports\Delete Old Logs

Main Files:
Python_Scripts\Aq_Alerts\delete_logs.py

All logs created by Carmen's processes end in MM_YYYY. 
This task goes through AQUARIUS/AQ_Logs and deletes any files that are older than 3 months to prevent the log folder from becoming enormous.