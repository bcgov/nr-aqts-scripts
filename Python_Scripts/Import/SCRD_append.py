# -*- coding: utf-8 -*-
"""
Created on Tue Jun 12 09:58:40 2018

@author: JOFRASER
"""

import pandas as pd
import os
import sys
from datetime import datetime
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
config_file = (root_path + r'Python_Scripts\Import\Config\SCRD_sites.csv')
site_df = pd.read_csv(config_file)

# local destination folder for files
processPath = root_path + 'Data'
importedPath = os.path.join(processPath, 'Succeeded')
failedPath = os.path.join(processPath, 'Failed')

# date tag in case of duplicate files
dtag = datetime.now().strftime('%Y%m%d%H%M%S') + '_'

# fetch files from ftp server
filt_list = site_df.file_filter.tolist()
pull_from_ftp_env(filt_list, processPath)

# process files now on server
for row in site_df.itertuples():
    # append sites labelled Active
    if row.active.lower() == 'active':
        # get list of files transferred
        f_filt = f'*{row.file_filter}*.csv'
        f_list = glob(os.path.join(processPath, f_filt))
        if not f_list:
            continue
        # check for overwrite flag
        owrite = any(['owrite' in f for f in f_list])

        # get time series names
        ts_sets = [f'{ts}@{row.site}' for ts in row.ts_sets.split(';')]
        # which columns to use in file
        dat_cols = row.dat_cols.split(';')

        # splice files together
        df, b_list = splice_csv(f_list, indexCol=row.index_col,
                                useCols=lambda c: c in dat_cols)

        # move files which did not read in correctly
        if b_list:
            move_file_list(b_list, failedPath)
            # rebuild list of good files
            f_list = [f for f in f_list if f not in b_list]

        # check for missing data
        if df.empty:
            print(f'no data for {f_filt}')
            continue

        # check for missing columns
        z = list(zip(dat_cols[1:], ts_sets))
        ts_sets = [c[1] for c in z if c[0] in df.columns]
        dat_cols = [c[0] for c in z if c[0] in df.columns]
        # sort columns to match ts_sets
        df = df[dat_cols]
        # check for duplicates in case of multiple files
        df = df[~df.index.duplicated()]

        # set grade 0
        grade_list = [0 for ts in ts_sets]
        # append to aquarius
        result = aq_append_df(df, ts_sets,
                              grade_list=grade_list,
                              overwrite=owrite)
        # output result (# points appended, # points deleted)
        print(result)

        # select destination folder based on append result
        if min(result) >= 0:
            dst = importedPath
        else:
            dst = failedPath
        # move files to failed dir
        move_file_list(f_list, dst)

tsc_disconnect()
