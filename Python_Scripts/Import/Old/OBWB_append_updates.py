# -*- coding: utf-8 -*-
"""
Created on Thu Feb 28 11:57:38 2019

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
func_folder = root_path + r'Python_Scripts\Functions'
if func_folder not in sys.path:
    sys.path.insert(0, func_folder)
from ftp_transfer import pull_from_ftp_env
from aq_append_df_ng import aq_append_df
from splice_csv_files import splice_csv
from file_helpers import move_file_list

# local destination folder for files
processPath = root_path + 'Data'
importedPath = os.path.join(processPath, 'Succeeded')
failedPath = os.path.join(processPath, 'Failed')

# setup file with list of filename tags to pull from ftp folder
inFile = (root_path + r'Python_Scripts\Import\Config\OBWB_update_sites.csv')
site_df = pd.read_csv(inFile)

# fetch files from ftp site according to fileFilter string
filtList = site_df.fileFilter.tolist()
pull_from_ftp_env(filtList, processPath)

for row in site_df.itertuples():
    # append sites labelled Active
    if row.active.lower() == 'active':
        # get list of files transferred
        fFilt = '*' + row.fileFilter + '*.csv'
        fList = glob(os.path.join(processPath, fFilt))
        # check for files
        if not fList:
            print('No files for ' + row.fileFilter)
            continue
        # get time series names
        datasets = [row.datasets]
        # which columns to use in file
        col_index = [int(c) for c in row.columnIndex.split(';')]

        # splice files together
        df, blist = splice_csv(fList, indexCol=int(row.indexCol),
                               useCols=col_index)
        # move any bad files
        move_file_list(blist, failedPath)
        # rebuild file lits
        fList = [f for f in fList if f not in blist]
        # check for no data in file
        if df.empty or not fList:
            print('No data in file(s) ' + row.fileFilter)
            continue
        # specify timezone
# =============================================================================
#         df.index = (df.index.tz_localize('utc').
#                     tz_convert('Etc/GMT+8'))
# =============================================================================
        # set grade 0 (?)
        grdList = [0 for ts in datasets]
        # append to aquarius
        result = aq_append_df(df, datasets,
                              grade_list=grdList,
                              overwrite=True)
        # output result (# points appended, # points deleted)
        print(result)

        # if all series appended succesfully
        if min(result) >= 0:
            # move files to succeeded dir
            dst = importedPath
        else:
            # move files to failed dir
            dst = failedPath
        move_file_list(fList, dst)
