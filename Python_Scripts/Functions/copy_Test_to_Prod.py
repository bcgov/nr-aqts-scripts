# -*- coding: utf-8 -*-
"""
Created on Thu Nov 30 12:59:28 2023

@author: jofraser

pull PC secondary data previously loaded into Test
append to Prod
"""


import pandas as pd
from os.path import join
# from glob import glob
import sys
# local python functions
from dotenv import load_dotenv
# local python functions
load_dotenv()
root_path = os.getenv('ROOT_PATH')
ff = root_path + 'Python_Scripts\Functions'
if ff not in sys.path:
    sys.path.insert(0, ff)
from test_aq_pull_fun import get_aq_df
from aq_append_fun import aq_append_df


# temp folder
tempPath = root_path + 'Data\Temp'
# file with location info
loc_file =  join(tempPath, 'BCHydro_Loc_List.csv')
loc_df = pd.read_csv(loc_file, header=0, index_col=None,
                     usecols=['Name', 'Identifier', 'Name_bch'])

# ftp file to read locations from
param_file = join(tempPath, 'ExternalPrecipNativeSecondary.csv')
param = 'PC'

# read a few rows to get column headers
param_df = pd.read_csv(param_file, index_col=0,
                       header=1, nrows=5)
# rename columns
param_df.columns = ['/'.join([col.split('/')[0], col.split('/')[-1]])
                    for col in param_df.columns]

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
    # pull all data from Test
    ts_df = get_aq_df(ts, metaCols=True)
    # extract grades into list
    grd_list = ts_df[f'GradeCode_{ts}'].to_list()
    # subset to values
    ts_df = ts_df[[f'NumericValue_{ts}']]
    # overwrite data
    aq_append_df(ts_df, [ts], grade_list=[grd_list])
