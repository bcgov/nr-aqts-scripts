# -*- coding: utf-8 -*-
"""
Created on Fri Aug 25 09:50:39 2023

@author: jofraser

DFO Big Bar data - no config input file
"""

import os
import sys
from datetime import datetime
from glob import glob
import pandas as pd
from dotenv import load_dotenv
# custom modules
load_dotenv()
root_path = os.getenv('ROOT_PATH')
ff = root_path + r'Python_Scripts\Functions'
if ff not in sys.path:
    sys.path.insert(0, ff)
from aq_append_fun import aq_append_df, tsc_disconnect
# from splice_csv_files import splice_csv
from file_helpers import move_file
from ftp_transfer import pull_from_ftp_env


# =============================================================================
# file parsing setup
# =============================================================================
# setup for file parsing
setup_list = [
    {
     'file_filter': 'Shelly',
     'index_col': 'Timestamp',
     'dat_cols':
         {
         'Stage.Active@Shelly_Cr': 'Stage.Telemetry@08HB0039',
         'Water Temp.Ott500@Shelly_Cr': 'Water Temp.Telemetry@08HB0039',
         'Discharge.Active@Shelly_Cr': 'Discharge.Telemetry@08HB0039',
         },
     },

    ]

# =============================================================================
# file handling
# =============================================================================
# local destination folder for files
processPath = root_path + 'Data'
importedPath = os.path.join(processPath, 'Succeeded')
failedPath = os.path.join(processPath, 'Failed')

# date tag in case of duplicate files
dtag = datetime.now().strftime('%Y%m%d%H%M%S') + '_'

# get list of file filters for ftp
filt_list = [d['file_filter'] for d in setup_list]
# pull from ftp server
pull_from_ftp_env(filt_list, processPath)

# =============================================================================
# process files
# =============================================================================
# loop through setup
for ts_dict in setup_list:
    # get list of files
    f_filt = f'*{ts_dict["file_filter"]}*.csv'
    f_list = glob(os.path.join(processPath, f_filt))
    # import file by file due to overwrite
    for f in f_list:
        # check for overwrite flag
        owrite = 'owrite' in f
        # get column headers
        headers = ([ts_dict['index_col']] +
                   [k for k, v in ts_dict['dat_cols'].items()])
        # read files into dataframe
        df = pd.read_csv(f, index_col=ts_dict['index_col'],
                         parse_dates=True,
                         usecols=lambda c: c in headers)

        # check for data
        if df.empty:
            print(f'No data in file: {f}')
            move_file(f, failedPath)
            continue

        # map columns to target time-series
        ts_sets = [ts_dict['dat_cols'][col] for col in df.columns]
        # set grade to 0
        grade_list = [0 for ts in ts_sets]
        # append to aquarius
        result = aq_append_df(df, ts_sets,
                              grade_list = grade_list,
                              overwrite=owrite)
        # output
        print(result)

        # select destination folder based on append result
        if min(result) >= 0:
            dst = importedPath
        else:
            dst = failedPath
        # move files to failed dir
        move_file(f, dst)

tsc_disconnect()
