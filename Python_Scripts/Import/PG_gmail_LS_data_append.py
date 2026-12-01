# -*- coding: utf-8 -*-
"""
Created on Mon Nov 26 12:30:31 2018

@author: JOFRASER
"""

import imaplib
import email
import re
import os
from datetime import datetime
from io import StringIO
from glob import glob
import pandas as pd
import sys
from dotenv import load_dotenv
# local python functions
load_dotenv()
root_path = os.getenv('ROOT_PATH')
ff = root_path + r'Python_Scripts\Functions'
if ff not in sys.path:
    sys.path.insert(0, ff)
from aq_append_fun import aq_append_df
from splice_csv_files import splice_csv
from file_helpers import move_file_list

# placeholder folder names
processPath = root_path + 'Data'
importedPath = os.path.join(processPath, 'Succeeded')
failedPath = os.path.join(processPath, 'Failed')

# setup file with list of filename tags to pull from ftp folder
inFile = (root_path + r'Python_Scripts\Import\Config\PG_LevelSender_sites.csv')
site_df = pd.read_csv(inFile)


# format timestamp
def date_parser(dt):
    return datetime.strptime(dt, '%d/%m/%Y %H:%M:%S')


# =============================================================================
# this section pulls data from body of gmail and writes to csv files
# =============================================================================

login = os.getenv('GMAIL_U', '')
psswd = os.getenv('G_TOKEN', '')
server = 'imap.gmail.com'
port = 993

mail = imaplib.IMAP4_SSL(server)
mail.login(login, psswd)
mail.select('inbox')

# find emails with specified string in subject
result, data = mail.uid('search', None, '(HEADER Subject "302281 LS Report")')
# list of email ids
inList = data[0].split()
# find blank lines to parse data sections
blankline = 'r\n\r\n'

# loop through all emails
for i in range(len(inList)):
    result, data = mail.uid('fetch', inList[i], '(RFC822)')
    # unpack
    raw = data[0][1]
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

    # match levelsender header
    ls = re.search('LevelSender', body).span()
    # get first instance of 'Battery', this is levelsender batt %
    ls_batt = (body[re.search('Battery: ', body).span()[1]:
                    re.search('%', body).span(0)[0]])

    # match Logger 1 data header
    l1 = re.search('Logger 1 Samples', body).span()
    # find blank lines at end of data
    end1 = re.search('\r\n\r\n', body[l1[1]:]).span()[0]
    # extract logger data
    data1 = StringIO(body[l1[1]:][:end1])
    # get data into dataframe
    df1 = pd.read_csv(data1, index_col=None,
                      parse_dates=[0], date_parser=date_parser)

    # add levelsender batt to this file
    df1['LS_Batt'] = ls_batt
    # save to csv file
    savePath = os.path.join(processPath, reportNum + '_L1.csv')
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
        df2 = pd.read_csv(data2, index_col=None,
                          parse_dates=[0], date_parser=date_parser)

        # save to csv file
        savePath = os.path.join(processPath, reportNum + '_L2.csv')
        df2.to_csv(savePath, index=False)
    except AttributeError:
        print('No L2 logger for ' + reportNum)

    # move emails to archive folder in gmail
    copy_result = mail.uid('COPY', inList[i], 'LS_Archive')
    if copy_result[0] == 'OK':
        mov, data = mail.uid('STORE', inList[i], '+FLAGS', r'(\Deleted)')
        mail.expunge()
        print('Moved ' + reportNum + ' ' + mov)

# done with gmail login
mail.close()
mail.logout()

# *************************************************************************
# this section reads data from csv files and appends to aquarius
for row in site_df.itertuples():
    # can flag as inactive to suspend imports
    if row.active.lower() == 'active':
        # get list of files transferred
        fFilt = '*' + row.fileFilter + '*.csv'
        fList = glob(os.path.join(processPath, fFilt))
        if not fList:
            continue
        # get time series names
        datasets = []
        col_index = []
        for item in row.datasets.split(';'):
            datasets.append(item + '@' + row.site)
        for col in row.columnIndex.split(';'):
            col_index.append(int(col))

        # splice files together
        df, blist = splice_csv(fList, headerRow=None,
                               indexCol=row.indexCol,
                               useCols=col_index,
                               skipRows=1)
        # move files which did not read in correctly
        move_file_list(blist, failedPath)
        # rebuild file list
        fList = [f for f in fList if f not in blist]
        # set timezone
        df.index = df.index.tz_localize('Etc/GMT+8')
        # set grade 0
        grdList = [0 for ts in datasets]
        # append to aquarius
        result = aq_append_df(df, datasets,
                              grade_list=grdList)
        # output result (# points appended, # points deleted)
        print(result)

        # if all series appended succesfully
        if min(result) >= 0:
            # move files to succeeded dir
            dst = importedPath
        else:
            # move to failed
            dst = failedPath
        # move files to desired folder
        move_file_list(fList, dst)
