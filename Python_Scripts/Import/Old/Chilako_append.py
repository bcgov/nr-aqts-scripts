# -*- coding: utf-8 -*-
"""
Created on Tue Jun 12 09:58:40 2018

@author: JOFRASER
"""

import pandas as pd
import os
import sys
from dotenv import load_dotenv
load_dotenv()
root_path = os.getenv('ROOT_PATH')
ff = root_path + r'Python_Scripts\Functions'

from glob import glob
# local python functions
if ff not in sys.path:
    sys.path.insert(0, ff)
from aq_append_fun import aq_append_df, tsc_disconnect
from splice_csv_files import splice_csv
from file_helpers import move_file_list

"""
Chilako running as single site
Filename filter etc defined in the script
Files are saved to Data folder by AutoPoll software
"""

# local destination folder for files
processPath = root_path + 'Data'
importedPath = os.path.join(processPath, 'Succeeded')
failedPath = os.path.join(processPath, 'Failed')


# get list of files in Data folder
fFilt = 'Chilako_X-Link*.csv'
fList = glob(os.path.join(processPath, fFilt))

# weed out empty files
bList = [f for f in fList if os.stat(f).st_size == 0]
# remove empty files
for bf in bList:
    os.remove(bf)

# rebuild list of files
fList = [f for f in fList if f not in bList]

# process any non-empty files remaining
if fList:

    # specify time series names
    datasets = ['HG.Telemetry@08JC0008',
                'YB.Telemetry@08JC0008']
    data_cols = [0, 1, 5]

    # splice files together
    df, bList = splice_csv(fList, indexCol=0, headerRow=None,
                           useCols=data_cols, naValues=-99999.0)

    # move files which did not read in correctly
    move_file_list(bList, failedPath)
    # rebuild list of good files
    fList = [f for f in fList if f not in bList]

    # check for data
    if not df.empty:
        # drop missing rows from stage column, will drop 23:59:59 batt entries
        df.dropna(subset=[1], inplace=True)

        # set timezone
        df.index = df.index.tz_localize('Etc/GMT+7')
        # set grade 0
        grdList = [0 for ts in datasets]

        # append to aquarius
        result = aq_append_df(df, datasets,
                              grade_list=grdList)
        # output result (# points appended, # points deleted)
        print(result)

        # if all series appended succesfully
        if min(result) >= 0:
            # move files to succeeded dir
            dst = importedPath
        else:
            # move files to failed dir
            dst = failedPath
    else:
        dst = failedPath

    move_file_list(fList, dst)

tsc_disconnect()
