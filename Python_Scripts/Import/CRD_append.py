# -*- coding: utf-8 -*-
"""
Created on May 14 2026

@author: CRIDDEL

Adapted from code from JFRASER
"""

import pandas as pd
import os
import sys
from glob import glob
import datetime
import requests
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
import logging
from logging.handlers import RotatingFileHandler
import traceback

def main():

    #Set up debugging info
    logger = logging.getLogger("Rotating Log")
    logger.setLevel(logging.DEBUG)
    handler = RotatingFileHandler(root_path + r'AQ_Logs\crd_' + str(datetime.datetime.today().month).zfill(2) + '_' + str(datetime.datetime.today().year) + '.txt')
    formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
    handler.setFormatter(formatter)
    logger.addHandler(handler)

    try:


        # setup file with list of filename tags to pull from ftp folder
        inFile = (root_path + r'Python_Scripts\Import\Config\CRD_sites.csv')
        setup_df = pd.read_csv(inFile)

        # local destination folder for files
        processPath = root_path + r'\Data'
        importedPath = os.path.join(processPath, r'Succeeded')
        failedPath = os.path.join(processPath, r'Failed')
        
        response_all = requests.get('https://webservices.crd.bc.ca/weatherdata/ENV_20200309')
        data_all = response_all.json()['DATA']
        
        df_all = pd.DataFrame.from_dict(data_all)

        for row in setup_df.itertuples():
            # append sites labelled Active
            print(row.site)
            df = df_all[df_all['StationName'] == row.site]
            #df['DateTimeString'] = pd.to_datetime(df['DateTimeString'])
            #df['DateTimeString'] = df['DateTimeString'].apply(lambda x: pd.Timestamp.isoformat(x))
            #loop through parameters
            if row.active.lower() == 'active':
                if len(df) == 0:
                    logger.info('No data for ' + row.site)
                    continue
                # get time series names
                target_sets = [f'{ts}@{row.site_aq}' for ts in row.ts_sets.split(';')]
                # which columns to use in file
                headers = row.dat_cols.split(';')

                # file by file import
                    # check for overwrite flag
                owrite = True #True
                #df = pd.read_csv(f,
                #                 parse_dates=True,
                #                 usecols=lambda c: c in headers)
                df = df.set_index(pd.DatetimeIndex(df["DateTimeString"]))
                df = df.tz_localize("-08:00")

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

        api_disconnect()
        
    except Exception as e:
        logger.error(str(e))
        logger.error(traceback.format_exc())
        
if __name__ == "__main__":
    main()