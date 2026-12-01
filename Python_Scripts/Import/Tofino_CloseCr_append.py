# -*- coding: utf-8 -*-
"""
Created on Fri Sep 25 11:39:10 2020

@author: JOFRASER

one off - no config file for Close Creek (Tofino)
"""

import pandas as pd
import os
from glob import glob
import sys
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

# file filter for ftp
fFilt = 'Close_Ck'

# pull files from ftp server
pull_from_ftp_env(fFilt, processPath)

# Aquarius location name
locId = '08HC0003'

# timeseries in files
ts_sets = ['Stage.Telemetry@' + locId,
           'Discharge.Telemetry@' + locId]

# file filter for glob
fFilt = 'Close_Ck*.csv'

# get list of files now in processing
fList = glob(os.path.join(processPath, fFilt))

# read file(s) into dataframe
df, blist = splice_csv(fList)

# append to aquarius
result = aq_append_df(df, ts_sets)
print(result)

# move any bad files
if blist:
    move_file_list(blist, failedPath)
    # update good file list
    fList = [f for f in fList if f not in blist]

# move to appropriate folder
if min(result) >= 0:
    dst = importedPath
else:
    dst = failedPath

move_file_list(fList, dst)

tsc_disconnect()
