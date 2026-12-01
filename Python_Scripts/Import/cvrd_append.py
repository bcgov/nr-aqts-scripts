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
from file_helpers import move_file
from ftp_transfer import pull_from_ftp_env

# local destination folder for files
processPath = root_path + 'Data'
importedPath = os.path.join(processPath, 'Succeeded')
failedPath = os.path.join(processPath, 'Failed')

# setup file with list of filename tags to pull from ftp folder
inFile = (root_path + r'\Python_Scripts\Import\Config\cvrd_sites.csv')
# read configuration file into pandas df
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
        # file by file import
        for f in fList:
            # check for overwrite flag
            overwrite = '_owrite' in f
            # get time series names
            ts_sets = [ts + '@' + row.site for ts in row.ts_sets.split(';')]
            # which columns to use in file
            dat_cols = row.dat_cols.split(';')
            # read in file
            try:
                df = pd.read_csv(f, index_col=row.index_col,
                             parse_dates=True,
                             usecols=lambda c: c in dat_cols)
            except pd.errors.EmptyDataError:
                move_file(f, failedPath)
                continue
            # check for missing columns
            z = list(zip(dat_cols[1:], ts_sets))
            ts_sets = [c[1] for c in z if c[0] in df.columns]
            dat_cols = [c[0] for c in z if c[0] in df.columns]
            # sort columns to match ts_sets
            df = df[dat_cols]

            # check for no data
            if df.empty:
                move_file(f, failedPath)
                continue

            # set grade 0
            grdList = [0 for ts in ts_sets]
            # append to aquarius
            result = aq_append_df(df, ts_sets,
                                  grade_list=grdList,
                                  overwrite=overwrite)
            # output result (# points appended)
            print(result)

            # if all series appended succesfully
            if min(result) >= 0:
                # move files to succeeded dir
                dst = importedPath
            else:
                # move files to failed dir
                dst = failedPath
            move_file(f, dst)

# release api auth
tsc_disconnect()
