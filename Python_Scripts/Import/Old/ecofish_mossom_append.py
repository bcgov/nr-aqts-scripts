# -*- coding: utf-8 -*-
"""
Created on Wed Feb 06 08:40:56 2019

@author: JOFRASER
"""

import pandas as pd
from glob import glob
from datetime import datetime
import os
import sys
# local python functions
ff = r'C:\Users\Public\Documents\Python_Scripts\Functions'
if ff not in sys.path:
    sys.path.insert(0, ff)
from aq_append_fun import aq_append_df, tsc_disconnect
from splice_csv_files import splice_csv
from file_helpers import move_file_list
from ftp_transfer import pull_from_ftp_env


# local destination folder for files
processPath = r'C:\Users\Public\Documents\Data'
importedPath = os.path.join(processPath, 'Succeeded')
failedPath = os.path.join(processPath, 'Failed')

# fetch files from ftp site
f_filt = '_MossomCreekStation_'
pull_from_ftp_env(f_filt, processPath)

# get list of files transferred
f_filt = '*' + f_filt + '*.csv'
f_list = glob(os.path.join(processPath, f_filt))
# abort if no files to process
if not f_list:
    sys.exit()
# set time series names
loc = '08GA0001'
ts_sets = ['Stage.Telemetry@' + loc, 'TW.Telemetry@' + loc]
# columns to pull from file
dat_cols = ['Date', 'Time',
            'Water Level(AVG)', 'Water Temperature(AVG)']


# fix date format
def dt_parse(d, t):
    dt = datetime.strptime(d + t, '%Y/%M/%d%H:%m:%S')
    return dt


# splice files together
df, b_list = splice_csv(f_list, headerRow=0,
                       indexCol=0, useCols=dat_cols,
                       parseDates=[['Date', 'Time']],
                       date_parser=dt_parse)
# move any bad file
move_file_list(b_list, failedPath)
# rebuild file list
f_list = [f for f in f_list if f not in b_list]
# check no data
if df.empty:
    sys.exit()
# set timezone
df.index = df.index.tz_localize('Etc/GMT+8')
# set grade 0
grd_list = [0 for ts in ts_sets]
# append to aquarius
result = aq_append_df(df, ts_sets,
                      grade_list=grd_list)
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
move_file_list(f_list, dst)

tsc_disconnect()
