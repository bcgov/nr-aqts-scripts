# -*- coding: utf-8 -*-
"""
Created on Wed Feb 06 08:40:56 2019

@author: JOFRASER
"""

import pandas as pd
import os
import sys
from glob import glob
from dotenv import load_dotenv
# local python functions
load_dotenv()
root_path = os.getenv('ROOT_PATH')
ff = root_path + r'Python_Scripts\Functions'

if ff not in sys.path:
    sys.path.insert(0, ff)
from aq_append_fun import aq_append_df, tsc_disconnect
from splice_csv_files import splice_csv
from file_helpers import move_file_list
from ftp_transfer import pull_from_ftp_env

# setup file with list of filename tags to pull from ftp folder
inFile = (root_path + r'Python_Scripts\Import\Config\MR_sites.csv')
site_df = pd.read_csv(inFile)

# local destination folder for files
processPath = root_path + 'Data'
importedPath = os.path.join(processPath, 'Succeeded')
failedPath = os.path.join(processPath, 'Failed')

# fetch files from ftp site
filtList = site_df.fileFilter.tolist()
pull_from_ftp_env(filtList, processPath)

# process files now on server
for row in site_df.itertuples():
    # append sites labelled Active
    if row.active == 'Active':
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
        df, blist = splice_csv(fList, headerRow=row.header,
                               indexCol=row.indexCol, useCols=col_index)
        # move any bad file
        move_file_list(blist, failedPath)
        # rebuild file list
        fList = [f for f in fList if f not in blist]
        # check no data
        if df.empty:
            continue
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
            # move files to failed dir
            dst = failedPath
        # move files
        move_file_list(fList, dst)

tsc_disconnect()
