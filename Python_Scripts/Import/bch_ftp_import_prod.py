# -*- coding: utf-8 -*-
"""
Created on Mon May  3 13:11:58 2021

@author: jofraser
"""

import pandas as pd
import os
from os.path import join
# from glob import glob
import sys
from dotenv import load_dotenv
load_dotenv()
root_path = os.getenv('ROOT_PATH')
ff = root_path + r'Python_Scripts\Functions'
from datetime import datetime
# local python functions
if ff not in sys.path:
    sys.path.insert(0, ff)
# from aq_api_fun import create_basic_ts
from aq_append_fun import aq_overwrite_df, tsc_disconnect
from sftp_fun import sftp_key_pull

import logging
from logging.handlers import RotatingFileHandler
import traceback

#Set up debugging info
logger = logging.getLogger("Rotating Log")
logger.setLevel(logging.DEBUG)
handler = RotatingFileHandler(root_path + r'AQ_Logs\bchydro_ingest_' + str(datetime.today().month).zfill(2) + '_' + str(datetime.today().year) + '.txt')
formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
handler.setFormatter(formatter)
logger.addHandler(handler)


try:
    # local destination folder for files
    processPath = root_path + r'Data'
    importedPath = join(processPath, r'Succeeded')
    failedPath = join(processPath, r'Failed')
    tempPath = join(processPath, r'Temp')

    # file with location info
    loc_file =  join(tempPath, 'BCHydro_Loc_List_PROD.csv')
    loc_df = pd.read_csv(loc_file, header=0, index_col=None,
                         usecols=['Name', 'Identifier', 'Name_bch'])

    # qc codes
    qc_file = join(tempPath, 'bch_qc_codes.csv')
    qc_df = pd.read_csv(qc_file, index_col=0)

    # =============================================================================
    # sftp fetch files from BCH
    # =============================================================================
    # current year data files & associated parameter
    file_dict = {
        'ExternalSnowWaterEqNative.csv': 'SW',
        'ExternalSnowDepthNative.csv': 'SD',
        'ExternalAirTempHourly.csv': 'TA',
        'ExternalPrecipNativeSecondary.csv': 'PC',
        }

    # for updating previous year data
    # file_dict = {
    #     'ExternalSnowWaterEqNative_PY.csv': 'SW',
    #     'ExternalSnowDepthNative_PY.csv': 'SD',
    #     'ExternalAirTempHourly_PY.csv': 'TA',
    #     }

    # sftp creds
    server = os.getenv("SFTP_URL")
    usr = 'export'
    key_path = os.getenv("SFTP_KEY_PATH")
    key_pass = os.getenv("SFTP_KEY_PW")
    ftp_dir = 'export'
    local_dir = tempPath

    # pull files
    sftp_key_pull(list(file_dict.keys()), server, usr, key_path, key_pass,
                  ftp_dir, local_dir)

    # =============================================================================
    # create time-series
    # =============================================================================
    # process each data file
    for param_file, param in file_dict.items():
        # read file into dataframe
        param_df = pd.read_csv(join(local_dir, param_file), index_col=0,
                               header=1, parse_dates=True)
        # handle empty files(!)
        if param_df.empty:
            print(f'No data in {param_file}')
            continue
        # handle mis-named columns
        param_df.columns = ['/'.join([col.split('/')[0], col.split('/')[-1]])
                            for col in param_df.columns]
        # data is in PST
        param_df.index = param_df.index.tz_localize('Etc/GMT+8')

        # get BCH name in file
        bch_name_list = [c.split('/')[0] for c in param_df.columns
                         if c.endswith('Value')]
        # loop through locations
        for row in loc_df.itertuples():
            # get bch name
            bch_loc = row.Name_bch
            # check if param data for this location
            if bch_loc not in bch_name_list:
                print(f'{bch_loc} not in {param_file}')
                continue
            # create timeseries
            ts = f'{param}.FTP@{row.Identifier}'
            # print(ts)
            # create_basic_ts(ts, pub=False)
            # column with values
            dat_col = f'{bch_loc}/Value'
            qc_col = f'{bch_loc}/QC'
            ts_df = param_df.loc[:, [dat_col, qc_col]]
            ts_df.dropna(subset=[dat_col], inplace=True)
            # check for any data
            if ts_df.empty:
                print(f'no data for {bch_loc} in {param_file}')
                continue
            # map bch qc code to aquarius grade
            grd_list = [qc_df.loc[qc, 'grade'] if qc in qc_df.index else 0
                        for qc in ts_df[qc_col]]
            ts_df = ts_df[[dat_col]]
            # overwrite data
            aq_overwrite_df(ts_df, [ts], grade_list=[grd_list])

    tsc_disconnect()
    logger.info("Data ingested")
    
except Exception as e:
        logger.error(str(e))
        logger.error(traceback.format_exc())