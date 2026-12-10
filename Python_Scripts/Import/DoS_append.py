# -*- coding: utf-8 -*-
"""
Created on Tue Jun 12 09:58:40 2018

@author: JOFRASER

2021-07-30 adapt from Altagas_append for DoS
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


# local destination folder for files
processPath = root_path + 'Data'
importedPath = os.path.join(processPath, 'Succeeded')
failedPath = os.path.join(processPath, 'Failed')

# date tag in case of duplicate files
dtag = datetime.now().strftime('%Y%m%d%H%M%S') + '_'

# fetch files from ftp server
loc_sets = [{'f_filt': 'BearR_at_Num1_Bridge',
            'ts': 'Stage.Telemetry@08DC0001'},
            {'f_filt': 'BitterC_at_Moti_Bridge',
             'ts': 'Stage.Telemetry@08DC0002'}]

# process files now on server
for loc in loc_sets:
    # get files from ftp
    f_filt = loc['f_filt']
    pull_from_ftp_env(f_filt, processPath)
    # get files in processing folder
    f_list = glob(os.path.join(processPath, f_filt + '*.csv'))
    # skip if no files
    if not f_list:
        continue
    # check for overwrite flag
    owrite = any(['owrite' in f for f in f_list])

    # splice files together
    df, blist = splice_csv(f_list)

    # append to aquarius
    result = aq_append_df(df, [loc['ts']],
                          grade_list=[0],
                          overwrite=owrite)
    # output result (# points appended, # points deleted)
    print(result)

    # move files which did not read in correctly
    move_file_list(blist, failedPath)
    # rebuild list of good files
    f_list = [f for f in f_list if f not in blist]
    # select destination folder based on append result
    if min(result) >= 0:
        dst = importedPath
    else:
        dst = failedPath
    # move files to failed dir
    move_file_list(f_list, dst)

tsc_disconnect()
