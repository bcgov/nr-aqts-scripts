# -*- coding: utf-8 -*-
"""
Created on Thu Oct 14 11:58:51 2021

@author: jofraser
"""

from datetime import datetime
import pytz
import sys
# local python functions
from dotenv import load_dotenv
# local python functions
load_dotenv()
root_path = os.getenv('ROOT_PATH')
ff = root_path + 'Python_Scripts\Functions'
if ff not in sys.path:
    sys.path.insert(0, ff)
from aq_api_fun import delete_data


tz = pytz.timezone('Etc/GMT+8')

start_dt = datetime(2022, 5, 1, tzinfo=tz)
end_dt = datetime(2022, 5, 3, 12, tzinfo=tz)

ts_list = []

for ts in ts_list:
    delete_data(ts, start_dt, end_dt)
