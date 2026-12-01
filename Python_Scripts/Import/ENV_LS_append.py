# -*- coding: utf-8 -*-
"""
Created on Tue Mar 13 14:35:41 2018

@author: jfraser
"""

import os
from glob import glob
import pandas as pd
import sys
from dotenv import load_dotenv
# local functions
load_dotenv()
root_path = os.getenv('ROOT_PATH')
ff = root_path + r'Python_Scripts\Functions'

if ff not in sys.path:
    sys.path.insert(0, ff)
from aq_append_fun import aq_append_df, tsc_disconnect
from splice_csv_files import splice_csv
from file_helpers import move_file_list

# placeholder folder names
processPath = root_path + 'Data'
importedPath = os.path.join(processPath, 'Succeeded')
failedPath = os.path.join(processPath, 'Failed')

# setup file with list of filename tags to pull from ftp folder
inFile = (root_path + r'Python_Scripts\Import\Config\ENV_LevelSender_sites.csv')
setup_df = pd.read_csv(inFile)

# data are in PDT as of May 2024
tz = 'Etc/GMT+7'

# loop through setup file
for row in setup_df.itertuples():
    # can flag as inactive to suspend imports
    if row.active == 'Active':
        # get list of files transferred
        fFilt = f'*{row.fileFilter}*.csv'
        fList = glob(os.path.join(processPath, fFilt))
        if not fList:
            continue
        # get time series names
        datasets = [f'{c}@{row.site}' for c in row.datasets.split(';')]
        # get columns to parse (integer index)
        col_index = [int(c) for c in row.columnIndex.split(';')]

        # splice files together
        df, blist = splice_csv(fList,
                               headerRow=None,
                               indexCol=row.indexCol,
                               useCols=col_index,
                               skipRows=1)

        # set timezone
        df.index = df.index.tz_localize(tz)
        # set grade 0
        grdList = [0 for ts in datasets]
        # append to aquarius
        result = aq_append_df(df, datasets,
                              grade_list=grdList)
        # output result (# points appended, # points deleted)
        print(result)

        # move files which did not read in correctly
        move_file_list(blist, failedPath)
        # rebuild list of good files
        fList = [f for f in fList if f not in blist]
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
