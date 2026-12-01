# -*- coding: utf-8 -*-
"""
Created on Tue Jun 12 09:58:40 2018

@author: JOFRASER
"""

import pandas as pd
import os
import sys
from glob import glob
from datetime import datetime
import pytz
from dotenv import load_dotenv
# local python functions
load_dotenv()
root_path = os.getenv('ROOT_PATH')
ff = root_path + r'Python_Scripts\Functions'
if ff not in sys.path:
    sys.path.insert(0, ff)
from ftp_transfer import pull_from_ftp_env
from aq_append_fun import aq_append_df, tsc_disconnect
from splice_csv_files import splice_csv
from file_helpers import move_file_list

# setup file with list of filename tags to pull from ftp folder
inFile = (root_path + r'Python_Scripts\Import\Config\PM_sites.csv')
site_df = pd.read_csv(inFile)

# overwrite data if data in file differs
overwrite = True
# prevent future dated data
dt_end = datetime.now(pytz.timezone('Etc/GMT+8'))

# local destination folder for files
processPath = root_path + 'Data'
importedPath = os.path.join(processPath, 'Succeeded')
failedPath = os.path.join(processPath, 'Failed')

# fetch files from ftp site according to fileFilter string
filtList = site_df.fileFilter.tolist()
pull_from_ftp_env(filtList, processPath)

# re-loop through files now on server
for row in site_df.itertuples():
    # append sites labelled Active
    if row.active == 'Active':
        # get list of files transferred
        fFilt = '*' + row.fileFilter + '*.txt'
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
        header = row.headers
        if header != None:
            header = 0
        # splice files together
        df, blist = splice_csv(fList, headerRow=header,
                               indexCol=0,
                               useCols=col_index)
        # move files which did not read in correctly
        move_file_list(blist, failedPath)
        # check no data
        if df.empty:
            continue
        # rebuild file list
        fList = [f for f in fList if f not in blist]
        # set timezone
        df.index = df.index.tz_localize('Etc/GMT+8')
        # trim future dated data
        df = df[:dt_end]
        # check any data
        if df.empty:
            move_file_list(fList, failedPath)
            continue
        # set grade 0
        grdList = [0 for ts in datasets]
        # append to aquarius
        result = aq_append_df(df, datasets,
                              grade_list=grdList,
                              overwrite=overwrite)
        # output result (# points appended, # points deleted)
        print(result)

        # if all series appended succesfully
        if min(result) >= 0:
            # move files to succeeded dir
            dst = importedPath
        else:
            # move files to failed dir
            dst = failedPath
        # move files
        move_file_list(fList, dst)

tsc_disconnect()
