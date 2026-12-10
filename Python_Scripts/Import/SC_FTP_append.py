# -*- coding: utf-8 -*-
"""
Created on Tue Jun 12 09:58:40 2018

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

# setup file with list of filename tags to pull from ftp folder
inFile = (root_path + r'\Python_Scripts\Import\Config\SC_FTP_sites.csv')
setup_df = pd.read_csv(inFile)
setup_df.file_filter = setup_df.file_filter.astype(str)

# local destination folder for files
processPath = root_path + 'Data'
importedPath = os.path.join(processPath, 'Succeeded')
failedPath = os.path.join(processPath, 'Failed')

# fetch files from ftp site according to fileFilter string
filt_list = setup_df.file_filter.tolist()
pull_from_ftp_env(filt_list, processPath)

for row in setup_df.itertuples():
    # append sites labelled Active
    if row.active.lower() == 'active':
        # get list of files transferred
        f_filt = f'*{row.file_filter}*.csv'
        f_list = glob(os.path.join(processPath, f_filt))
        # check for files
        if not f_list:
            print('No files for ' + row.file_filter)
            continue

        # get time series names
        target_sets = [f'{ts}@{row.site}' for ts in row.ts_sets.split(';')]
        # which columns to use in file
        headers = row.dat_cols.split(';')

        # file by file import
        for f in f_list:
            # check for overwrite flag
            owrite = 'owrite' in f
            #try:
            # read file
            df = pd.read_csv(f, 
                        #index_col=row.index_col,
                         parse_dates=True,
                         skiprows=row.skip_rows,
                         dayfirst=True,
                         usecols=lambda c: c in headers)
                         
            df = df.iloc[:-1]
            #print(df.index)
            
            df = df.set_index(pd.DatetimeIndex(df["Time"], dayfirst=True))
            df = df.tz_localize("-08:00")
        
        # check for no data in file
        
            if df.empty:
                print(f'No data in file: {f}')
                move_file(f, failedPath)
                continue

            # check for missing columns
            z = list(zip(headers[1:], target_sets))
            ts_sets = [c[1] for c in z if c[0] in df.columns]
            dat_cols = [c[0] for c in z if c[0] in df.columns]
            # sort columns to match ts_sets
            df = df[dat_cols]
            print(df)
            # set grade 0
            grade_list = [0 for ts in ts_sets]
            # append to aquarius
            result = aq_append_df(df, ts_sets,
                                 grade_list=grade_list,
                                 overwrite=False)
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
            move_file(f, dst)
            #except:
            #    print("no data")
                #move_file(f, failedPath)
                

tsc_disconnect()
