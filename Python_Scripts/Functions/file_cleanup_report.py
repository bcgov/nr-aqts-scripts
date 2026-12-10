# -*- coding: utf-8 -*-
"""
Created on Sat Feb 16 11:41:41 2019

@author: JOFRASER
Updated Summer 2025 by C Riddel - new email
"""

from os import listdir, stat, path, scandir, remove
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
# from email.mime.base import MIMEBase
# from email import encoders
from datetime import datetime, timedelta
import pandas as pd
import pytz
import sys
import os
from dotenv import load_dotenv
# local python functions
load_dotenv()
root_path = os.getenv('ROOT_PATH')
ff = root_path + 'Python_Scripts\Functions'
if ff not in sys.path:
    sys.path.insert(0, ff)
from aq_api_fun import get_ts_meta
from ftp_transfer import get_num_ftp_files
import os

# =============================================================================
# get last datatimes for listed locations
# =============================================================================
# input/output file to update
dataFile = (root_path + 'Data\Temp\AQTS_LastDataTimes.csv')

# read into dataframe
loc_df = pd.read_csv(dataFile)

# intiialize list of timestamps
end_list = []
mod_list = []

# loop through location file
for row in loc_df.itertuples():
    ts_meta = get_ts_meta(row.TimeSeries)
    end_dt = pd.to_datetime(ts_meta.get('RawEndTime'))
    # end_dt = end_dt.strftime('%Y-%m-%d %H:%M %z')
    mod_dt = pd.to_datetime(ts_meta.get('LastModified'))
    mod_dt = mod_dt.replace(microsecond=0, nanosecond=0)
    mod_dt = mod_dt.astimezone(pytz.timezone('Etc/GMT+8'))
    # mod_dt = mod_dt.strftime('%Y-%m-%d %H:%M %z')
    end_list.append(end_dt)
    mod_list.append(mod_dt)

# update timestamp column
loc_df['LastDataTime'] = end_list
loc_df['LastModTime'] = mod_list

# sort to get oldest at top
loc_df.sort_values(by=['LastDataTime'], inplace=True)

# write back to csv
loc_df.to_csv(dataFile, index=False)

# =============================================================================
# delete old files and get file counts
# =============================================================================
# folder paths of interest
processPath = root_path + 'Data'
importedPath = path.join(processPath, 'Succeeded')
failedPath = path.join(processPath, 'Failed')

# delete files older than 30 days ago
oldDate = datetime.now() - timedelta(days=30)

removed = 0
importedFiles = 0
with scandir(importedPath) as ff:
    for f in ff:
        if f.is_file() and datetime.fromtimestamp(stat(f).st_mtime) < oldDate:
            remove(f)
            removed = removed + 1
        else:
            importedFiles = importedFiles + 1
# some output
print('Deleted ' + str(removed) + ' files from Imported folder\n'
      'Files remaining in Imported: ' + str(importedFiles))

removed = 0
failedFiles = 0
with scandir(failedPath) as ff:
    for f in ff:
        if f.is_file() and datetime.fromtimestamp(stat(f).st_mtime) < oldDate:
            remove(f)
            removed = removed + 1
        else:
            failedFiles = failedFiles + 1
# some output
print('Deleted ' + str(removed) + ' files from Failed folder\n'
      'Files remaining in Failed: ' + str(failedFiles))

# count files in processing, on ftp
processFiles = len([f for f in listdir(processPath)
                    if path.isfile(path.join(processPath, f))])
ftpFiles = get_num_ftp_files() - 5

# =============================================================================
# send results via gmail, Mon - Fri
# =============================================================================
# check weekday
if datetime.now().weekday() < 5:
    # gmail login
    login = os.getenv('GMAIL_U')
    psswd = os.getenv('G_TOKEN')
    server = 'imap.gmail.com'

    recipients = os.getenv('AQ_REC')

    message = ('<p>Total files in processing: ' + str(processFiles) + '<br>'
               'Total files in succeded: ' + str(importedFiles) + '<br>'
               'Total files in failed: ' + str(failedFiles) + '<br>'
               'Total files on ftp: ' + str(ftpFiles) + '<br>'
               '<br>Daily list of latest data points:</p>')
    # add table as html
    message = message + loc_df.to_html(index=False, justify='left')
    
    subject = 'BC MoECCS AQTS Notification'
    body = MIMEText(message, 'html')
    sender = login

    def send_email(subject, body, sender, recipients, password):
        msg = body
        msg['Subject'] = subject
        msg['From'] = sender
        msg['To'] = recipients
        #msg['CC'] = cc
        rcpt = recipients
        with smtplib.SMTP_SSL('smtp.gmail.com', 465) as smtp_server:
           smtp_server.login(sender, password)
           smtp_server.sendmail(sender, rcpt, msg.as_string())

    send_email(subject, body, sender, recipients, psswd)
