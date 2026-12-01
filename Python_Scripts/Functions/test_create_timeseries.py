# -*- coding: utf-8 -*-
"""
Created on Thu Jun 24 11:15:40 2021

@author: jofraser
"""


import sys
# local python functions
from dotenv import load_dotenv
# local python functions
load_dotenv()
root_path = os.getenv('ROOT_PATH')
ff = root_path + 'Python_Scripts\Functions'
if ff not in sys.path:
    sys.path.insert(0, ff)
from test_aq_api_fun import create_basic_ts

# list of timeseries to create
loc_list = ['2D07AP', '4A31P']

# dict for each parameter
ts_list = [{'param': 'PC',
            'label': 'BCH_QC',
            'gap': 60},
           {'param': 'SW',
            'label': 'BCH_QC',
            'gap': 60},
           {'param': 'SD',
            'label': 'BCH_QC',
            'gap': 60},
           {'param': 'TA',
            'label': 'BCH_QC',
            'gap': 60},
           {'param': 'Precip Total',
            'label': 'BCH_QC_Daily',
            'gap': 1440},
           {'param': 'TA',
            'label': 'BCH_QC_Daily_Max',
            'gap': 1440},
           {'param': 'TA',
            'label': 'BCH_QC_Daily_Min',
            'gap': 1440}]

# create timeseries in each location
for loc in loc_list:
    # loop through timeseries list
    for tsd in ts_list:
        # build timeseries name
        ts = tsd['param'] + '.' + tsd['label'] + '@' + loc
        # get gap tolerance
        gap = tsd['gap']
        # output
        print(f'creating {ts}...')
        result = create_basic_ts(ts, gap=gap, pub=False)
        if result[0]:
            print(result[1])
