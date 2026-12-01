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
     'file_filter': 'BigBar_US',
     'index_col': 'Timestamp',
     'dat_cols':
         {
         'Stage.Active@Frase_BBUSl': 'Stage.Telemetry@08MD0002',
         'Discharge.Active@Frase_BBUSl': 'Discharge.Telemetry@08MD0002',
         'Water Temp.Active@Frase_BBUSl': 'Water Temp.Telemetry@08MD0002',
         },
     },

    {
     'file_filter': 'BigBar_Eddy',
     'index_col': 'Timestamp',
     'dat_cols':
         {
         'Stage.Active@Frase_BBEdd': 'Stage.Telemetry@08MD0003',
         'Discharge.Active@Frase_BBEdd': 'Discharge.Telemetry@08MD0003',
         'Water Temp.Active@Frase_BBEdd': 'Water Temp.Telemetry@08MD0003',
         'Turbidity, Form Neph.Ave@Frase_BBEdd': 'Turbidity, Form Neph.Telemetry_Ave@08MD0003',
         'Turbidity, Form Neph.Active_Median@Frase_BBEdd': 'Turbidity, Form Neph.Telemetry_Med@08MD0003',
         'Turbidity, Form Neph.Min@Frase_BBEdd': 'Turbidity, Form Neph.Telemetry_Min@08MD0003',
         'Turbidity, Form Neph.Variance@Frase_BBEdd': 'Turbidity, Form Neph.Telemetry_Var@08MD0003',
         'Tur_wipe_code.Wipecode@Frase_BBEdd': 'Sensor_Code.Telemetry_Turb_Wipe@08MD0003',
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
        try:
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
        except:
            print("no data")
            move_file(f, failedPath)
            
tsc_disconnect()
