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
from dotenv import load_dotenv
# local python functions
load_dotenv()
root_path = os.getenv('ROOT_PATH')
ff = root_path + r'Python_Scripts\Functions'

if ff not in sys.path:
    sys.path.insert(0, ff)
from ftp_transfer import pull_from_ftp_env
from aq_append_fun import aq_append_df, tsc_disconnect
from file_helpers import move_file

# setup file with list of filename tags to pull from ftp folder
setup_file = (root_path + r'\Python_Scripts\Import\Config\elkgrass_sites.csv')
setup_df = pd.read_csv(setup_file, encoding='cp1252')

# flag to overwrite new data
overwrite = False

# local destination folder for files
processPath = root_path + 'Data'
importedPath = os.path.join(processPath, 'Succeeded')
failedPath = os.path.join(processPath, 'Failed')

# fetch files from ftp site according to fileFilter string
filtList = setup_df.file_filt.tolist()
pull_from_ftp_env(filtList, processPath)


# def parse_dt(dt):
#     """
#     parse hobolink date format
#     """
#     return datetime.strptime(dt, '%m/%d/%y %H:%M:%S')


for row in setup_df.itertuples():
    # append sites labelled Active
    if row.active.lower() == 'active':
        # get list of files transferred
        file_filt = f'*{row.file_filt}*.csv'
        f_list = glob(os.path.join(processPath, file_filt))
        # file by file import
        for f in  f_list:
            # get time series names
            ts_sets = [f'{ts}@{row.site}' for ts in row.ts_sets.split(';')]
            # which columns to use in file
            dat_cols = row.dat_cols.split(';')

            # splice files together
            df = pd.read_csv(f, header=0,
                             index_col=[row.index_col],
                             # parse_dates=True,
                             usecols=lambda c: c in dat_cols)
                             # date_parser=parse_dt)

            # check for no data in file
            if df.empty or df.isna().all().all():
                print(f'No data parsed from {f}')
                move_file(f, failedPath)
                continue

            # check for missing columns
            z = list(zip(dat_cols[1:], ts_sets))
            ts_sets = [c[1] for c in z if c[0] in df.columns]
            dat_cols = [c[0] for c in z if c[0] in df.columns]
            # sort columns to match ts_sets
            df = df[dat_cols]

            # convert hobolink data to PST
            # df.index = df.index.tz_localize(row.tzinfo)
            df.index = pd.to_datetime(df.index, format='%m/%d/%y %H:%M:%S %z')
            # set grade 0
            grdList = [0 for ts in ts_sets]
            # append to aquarius
            result = aq_append_df(df, ts_sets,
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
            move_file(f, dst)

tsc_disconnect()
