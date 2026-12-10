# -*- coding: utf-8 -*-
"""
Created on Tue Mar 13 14:35:41 2018
Updated Tue May 5 2025 to add new email address (CRIDDEL)

@author: jfraser
"""

import logging
import imaplib
import email
import re
import os
from datetime import datetime
from io import StringIO
import pandas as pd
import numpy as np
import time
from dotenv import load_dotenv
load_dotenv()
root_path = os.getenv('ROOT_PATH')

# placeholder folder names
processPath = root_path + 'Data'
importedPath = os.path.join(processPath, 'Succeeded')
failedPath = os.path.join(processPath, 'Failed')

# setup file with list of filename tags to pull from ftp folder
inFile = (root_path + r'Python_Scripts\Import\Config\VI_LevelSender_sites.csv')
site_df = pd.read_csv(inFile)

# timestamp filenames
dt = datetime.strftime(datetime.now(), '%Y%m%d_%H%M')


# format timestamp
def date_parser(dt):
    return datetime.strptime(dt, '%d/%m/%Y %H:%M:%S')


# this section pulls data from body of gmail and writes to csv files
# gmail login
server = 'imap.gmail.com'
port = 993

# this section pulls data from body of BCGOV gmail and writes to csv files
# gmail login
login_bcgov = os.getenv('GMAIL_U', '')
psswd_bcgov = os.getenv('G_TOKEN', '')

try:
    mail_govbc = imaplib.IMAP4_SSL(server)
    mail_govbc.login(login_bcgov, psswd_bcgov)
except imaplib.IMAP4.error as e:
    print(f'error logging in: {e}')

mail_govbc.select('inbox')

# find emails with specified string in subject - all LS Report emails
result_bcgov, data_bcgov = mail_govbc.uid('search', None, '(HEADER Subject "LS Report")')
# list of email ids
inList = data_bcgov[0].split()
# find blank lines to parse data sections
blankline = 'r\n\r\n'

# loop through all emails
for i in range(len(inList)):
    result_bcgov, data_bcgov = mail_govbc.uid('fetch', inList[i], '(RFC822)')
    # unpack
    raw = data_bcgov[0][1]
    # parse
    msg = email.message_from_bytes(raw)
    # get subject for report #
    reportNum = msg['Subject']
    # check for forwarded email
    if ':' in reportNum:
        reportNum = reportNum.split(':')[-1].strip()
    # to handle forwarded multipart email
    while msg.is_multipart():
        msg = msg.get_payload(0)
    # extract body of email
    body = msg.get_payload()

    try:
        # match levelsender header
        ls = re.search('LevelSender', body).span()
        # get first instance of 'Battery', this is levelsender batt %
        ls_batt = (body[re.search('Battery: ', body).span()[1]:
                        re.search('%', body).span(0)[0]])
        # match Logger 1 data_bcgov header
        l1 = re.search('Logger 1 Samples', body).span()

    except AttributeError as e:
        print(f'{e}\nno data_bcgov in {reportNum}')
        # move email to archive folder in gmail
        copy_result = mail_govbc.uid('COPY', inList[i], 'LS_Archive')
        if copy_result[0] == 'OK':
            mov, data_bcgov = mail_govbc.uid('STORE', inList[i], '+FLAGS', r'(\Deleted)')
            mail_govbc.expunge()
            print('Moved ' + reportNum + ' ' + mov)
        continue


    # find blank lines at end of data
    end1 = re.search('\r\n\r\n', body[l1[1]:]).span()[0]
    # extract logger data
    data1 = StringIO(body[l1[1]:][:end1])
    # get data into dataframe
    df1 = pd.read_csv(data1, index_col=None, usecols=[0, 1, 2],
                      parse_dates=[0], date_parser=date_parser)

    # add levelsender batt to this file - last point
    df1['LS_Batt'] = np.nan
    if len(df1) > 0:
        df1.iloc[-1, -1] = int(ls_batt)
    # save to csv file
    savePath = os.path.join(processPath, reportNum + '_L1_' + dt + '.csv')
    #Hard-coded this in for mystery reports appearing from these Loggers
    if '576301' not in reportNum and '576302' not in reportNum and '576303' not in reportNum and '303474' not in reportNum:
        df1.to_csv(savePath, index=False)

    # match Logger 2 data header
    # some LevelSenders may not have L2
    try:
        l2 = re.search('Logger 2 Samples', body).span()
        # find blank lines at end of data
        end2 = re.search('\r\n\r\n', body[l2[1]:]).span()[0]
        # extract logger data
        data2 = StringIO(body[l2[1]:][:end2])
        # get data into dataframe
        df2 = pd.read_csv(data2, index_col=None, usecols=[0, 1, 2],
                          parse_dates=[0], date_parser=date_parser)

        # save to csv file
        savePath = os.path.join(processPath, reportNum + '_L2_' + dt + '.csv')
        #Hard-coded this in for mystery reports appearing from this LS
        if '576301' not in reportNum and '576302' not in reportNum and '576303' not in reportNum:
            df2.to_csv(savePath, index=False)
    except AttributeError:
        print('No L2 logger for ' + reportNum)

    # move emails to archive folder in gmail
    copy_result = mail_govbc.uid('COPY', inList[i], 'LS_Archive')
    if copy_result[0] == 'OK':
        mov, data_bcgov = mail_govbc.uid('STORE', inList[i], '+FLAGS', r'(\Deleted)')
        mail_govbc.expunge()
        print('Moved ' + reportNum + ' ' + mov)

# done with gmail login
mail_govbc.close()
mail_govbc.logout()
