# -*- coding: utf-8 -*-
"""
Created on Tue Jun 12 09:58:40 2018

@author: JOFRASER

2020-05-31 adapt for Fitzsimmons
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
# from splice_csv_files import splice_csv
from file_helpers import move_file
from ftp_transfer import pull_from_ftp_env

# local destination folder for files
processPath = root_path + 'Data'
importedPath = os.path.join(processPath, 'Succeeded')
failedPath = os.path.join(processPath, 'Failed')
logFile = os.path.join(processPath, 'Logs', 'Fitzsimmons_log.txt')

# init log file
if not os.path.isfile(logFile):
    with open(logFile, 'w') as fo:
        fo.write('Runtime\tPoints_Appended\tLast_Date\n')
# get runtime
dtag = datetime.now().strftime('%Y-%m-%d %H:%M')

# aquarius location
locId = '08MG0002'
# timeseries
ts_sets = ['Stage.Telemetry@' + locId,
           'Discharge.Telemetry@' + locId,
           'TW.Telemetry@' + locId]

# fetch files from ftp site
# filename tag for Fitzsimmons
fFilt = 'Fitzsimmons_'
pull_from_ftp_env(fFilt, processPath)

# get list of files transferred
fFilt = f'{fFilt}*.csv'
fList = glob(os.path.join(processPath, fFilt))

# file by file import
for f in fList:
    # check for overwrite flag
    owrite = 'owrite' in f

    # splice files together
    df = pd.read_csv(f, header=0, index_col=0, parse_dates=True)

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
        # move files to failed
        dst = failedPath

    move_file(f, dst)

tsc_disconnect()

# log results
with open(logFile, 'a') as fo:
    fo.write(dtag + '\t' +
             str(max(result)) + '\t' +
             str(df.index[-1]) + '\n')
