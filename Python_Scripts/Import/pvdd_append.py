# -*- coding: utf-8 -*-
"""
Created on Wed Mar 06 07:53:04 2019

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
# from splice_csv_files import splice_csv
# from file_helpers import move_file_list
from file_helpers import move_file
from ftp_transfer import pull_from_ftp_env

# local destination folder for files
processPath = root_path + 'Data'
importedPath = os.path.join(processPath, 'Succeeded')
failedPath = os.path.join(processPath, 'Failed')

# setup file with list of filename tags to pull from ftp folder
inFile = (root_path + r'Python_Scripts\Import\Config\pvdd_sites.csv')
site_df = pd.read_csv(inFile)

# fetch files from ftp site according to fileFilter string
filtList = site_df.file_filt.tolist()
pull_from_ftp_env(filtList, processPath)

for row in site_df.itertuples():
    # append sites labelled Active
    if row.active.lower() == 'active':
        # get list of files transferred
        fFilt = row.file_filt + '*.csv'
        fList = glob(os.path.join(processPath, fFilt))
        # check for files
        if not fList:
            print('No files for ' + row.file_filt)
            continue
        # get time series names
        ts_sets = [ts + '@' + row.site for ts in row.ts_sets.split(';')]
        # which columns to use in file
        headers = row.dat_cols.split(';')

        # file by file import
        for f in fList:
            # check for overwrite flag
            owrite = 'owrite' in f
            # read file
            try:
                df = pd.read_csv(f, index_col=row.index_col,
                                 parse_dates=True,
                                 usecols=lambda c: c in headers)

                # check for no data in file
                if df.empty:
                    print('No data in file(s) ' + row.file_filter)
                    move_file(f, failedPath)
                    continue

                # check for missing columns
                z = list(zip(headers[1:], ts_sets))
                ts_sets = [c[1] for c in z if c[0] in df.columns]
                dat_cols = [c[0] for c in z if c[0] in df.columns]
                # sort columns to match ts_sets
                df = df[dat_cols]

                # set grade 0
                grdList = [0 for ts in ts_sets]
                # append to aquarius
                result = aq_append_df(df, ts_sets,
                                      grade_list=grdList,
                                      overwrite=owrite)
                # output result (# points appended, # points deleted)
                print(result)

                # if all series appended succesfully
                if min(result) >= 0:
                    # move files to succeeded dir
                    dst = importedPath
                else:
                    # move files to failed dir
                    dst = failedPath
                move_file(f, dst)
            except:
                print("no data")
                move_file(f, failedPath)
                
tsc_disconnect()
