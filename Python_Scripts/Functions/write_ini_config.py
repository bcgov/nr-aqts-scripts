# -*- coding: utf-8 -*-
"""
Created on Thu Oct  7 11:42:13 2021

@author: jofraser
"""

import configparser
import pandas as pd
from dotenv import load_dotenv
# local python functions
load_dotenv()
root_path = os.getenv('ROOT_PATH')

# setup file with list of filename tags to pull from ftp folder
inFile = (root_path + 'Python_Scripts\Config\pvdd_sites.csv')
site_df = pd.read_csv(inFile)

config = configparser.ConfigParser()

for row in site_df.itertuples():
    config[row.file_filt] = {}
    config[row.file_filt]['active'] = row.active
    config[row.file_filt]['index_col'] = row.index_col
    ts_sets = [ts + '@' + row.site for ts in row.ts_sets.split(';')]
    dat_cols = row.dat_cols.split(';')[1:]
    ts_map = '\n' + '\n'.join([z[0] + ' : ' + z[1]
                               for z in list(zip(dat_cols, ts_sets))])
    config[row.file_filt]['ts_map'] = ts_map

with open('pvdd.ini', 'w') as configfile:
    config.write(configfile)
