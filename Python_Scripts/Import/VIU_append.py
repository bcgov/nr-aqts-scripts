# -*- coding: utf-8 -*-
"""
Created on Dec 1 2025

@author: CRIDDEL

Adapted from code from JFRASER
"""

import pandas as pd
import os
import sys
from glob import glob
import datetime
# local python functions
from dotenv import load_dotenv
# local python functions
load_dotenv()
root_path = os.getenv('ROOT_PATH')
ff = root_path + r'Python_Scripts\Functions'
if ff not in sys.path:
    sys.path.insert(0, ff)
from aq_append_fun import aq_append_df, api_disconnect
# from splice_csv_files import splice_csv
# from file_helpers import move_file_list
from file_helpers import move_file
from ftp_transfer import pull_from_ftp_env
import logging
from logging.handlers import RotatingFileHandler
import traceback

def main():

    #Set up debugging info
    logger = logging.getLogger("Rotating Log")
    logger.setLevel(logging.DEBUG)
    handler = RotatingFileHandler(root_path + r'AQ_Logs\viu_' + str(datetime.datetime.today().month).zfill(2) + '_' + str(datetime.datetime.today().year) + '.txt')
    formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
    handler.setFormatter(formatter)
    logger.addHandler(handler)

    try:


        # setup file with list of filename tags to pull from ftp folder
        inFile = (root_path + r'Python_Scripts\Import\Config\VIU_sites.csv')
        setup_df = pd.read_csv(inFile)

        # local destination folder for files
        processPath = root_path + r'\Data'
        importedPath = os.path.join(processPath, r'Succeeded')
        failedPath = os.path.join(processPath, r'Failed')

        # fetch files from ftp site according to fileFilter string
        filt_list = setup_df.file_filter.tolist()
        pull_from_ftp_env(filt_list, processPath)

        for row in setup_df.itertuples():
            # append sites labelled Active
            if row.active.lower() == 'active':
                # get list of files transferred
                f_filt = f'*{row.file_filter}*.csv'
                f_list = glob(os.path.join(processPath, f_filt))
                # sort by date (in filename)
                f_list.sort()
                # check for files
                if not f_list:
                    logger.info('No files for ' + row.file_filter)
                    continue

                # get time series names
                target_sets = [f'{ts}@{row.site}' for ts in row.ts_sets.split(';')]
                # which columns to use in file
                headers = row.dat_cols.split(';')

                # file by file import
                for f in f_list:
                    # check for overwrite flag
                    owrite = 'overwrite' in f

                    # with open(os.path.join(
                    #         processPath, 'obwb_log.txt'
                    #         ), 'a', encoding='utf-8') as fo:
                    #     fo.write(f'reading {f}\n')

                    # read file
                    df = pd.read_csv(f,
                                     parse_dates=True,
                                     usecols=lambda c: c in headers)
                    df = df.set_index(pd.DatetimeIndex(df["DateTime"]))
                    df = df.tz_localize("-08:00")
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
                    # debug
                    # print(list(zip(ts_sets, df.columns)))

                    # set grade 0
                    grade_list = [0 for ts in ts_sets]
                    # append to aquarius
                    result = aq_append_df(df, ts_sets,
                                          grade_list=grade_list,
                                          overwrite=owrite)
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

        api_disconnect()
        
    except Exception as e:
        logger.error(str(e))
        logger.error(traceback.format_exc())
        
if __name__ == "__main__":
    main()