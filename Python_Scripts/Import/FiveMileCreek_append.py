# -*- coding: utf-8 -*-
"""
Created on Tue Apr 22 2025

@author: CRIDDEL - adapted from JOFRASER
"""

import pandas as pd
import os
import sys
from glob import glob
import datetime
from dotenv import load_dotenv

import logging
from logging.handlers import RotatingFileHandler
import traceback

# local python functions
load_dotenv()
root_path = os.getenv('ROOT_PATH')
ff = root_path + r'Python_Scripts\Functions'

if ff not in sys.path:
    sys.path.insert(0, ff)
#from ftp_transfer import pull_from_ftp_env_generic
from ftp_transfer import pull_from_ftp_env
from aq_append_fun import aq_append_df, tsc_disconnect
# from splice_csv_files import splice_csv
from file_helpers import move_file

#pull_from_ftp_env(filtList, processPath)

# def dtParse(dt):
#     return datetime.strptime(dt, '%y-%m-%d %H:%M:%S')


def main():
   

    #Set up debugging info
    logger = logging.getLogger("Rotating Log")
    logger.setLevel(logging.DEBUG)
    handler = RotatingFileHandler(root_path + r'AQ_Logs\fmc_' + str(datetime.datetime.today().month).zfill(2) + '_' + str(datetime.datetime.today().year) + '.txt')
    formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
    handler.setFormatter(formatter)
    logger.addHandler(handler)

    try:
        
        # flag to overwrite new data
        overwrite = False
        fileFilter = 'Five Mile Creek'

        # local destination folder for files
        processPath = root_path + 'Data'
        importedPath = os.path.join(processPath, 'Succeeded')
        failedPath = os.path.join(processPath, 'Failed')

        # fetch files from ftp site according to fileFilter string
        filtList = [fileFilter]
        ftpDir = "/pub/incoming/Five Mile Creek"
        pull_from_ftp_env(filtList, processPath)
        
        

        f_filt = '*' + fileFilter + '*.csv'
        f_list = glob(os.path.join(processPath, f_filt))
        # check for files
        if not f_list:
            logger.info('No files for ' + fileFilter)
        # file by file
        for f in f_list:
            # get time series names
            ts_sets = ["HG.Telemetry@08NH0001"] #[f'{ts}@{row.site}' for ts in row.ts_sets.split(';')]
            # which columns to use in file
            dat_cols = ["Level"]

            # splice files together
            df = pd.read_csv(f, header=0,
                             names=["Date", "Time", "Level"])[:-1]
                             # parse_dates=True,
                             # date_parser=parse_dt)
            df['Date'] = df['Date'].apply(lambda x: pd.to_datetime(x).strftime('%Y-%m-%d'))
            df['Time'] = df['Time'].apply(lambda x: pd.to_datetime(x).strftime('%H:%M:%S'))
                                 
            df['index'] = df['Date'] + ' ' + df['Time']
            df = df.set_index("index")
            df.index = pd.to_datetime(df.index, format='%Y-%m-%d %H:%M:%S')
         
            #df = df.set_index("index")    
            # check for no data in file
            if df.empty or df.isna().all().all():
                print(f'No data parsed from {f}')
                move_file(f, failedPath)
                continue

            # check for missing columns
            z = list(zip(dat_cols[1:], ts_sets))
            #ts_sets = ['Level']#[c[1] for c in z if c[0] in df.columns]
            # sort columns to match ts_sets
            df = df[['Level']]

            
            #set index

            df.index = df.index.tz_localize("-08:00")    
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
        
        logger.info("Done.")

        tsc_disconnect()
        
    except Exception as e:
        logger.error(str(e))
        logger.error(traceback.format_exc())
        
if __name__ == "__main__":
    main()