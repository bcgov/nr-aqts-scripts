####################################################################
# Created by Carmen Riddel
# Dec 8, 2023                        
# To ingest data from ECCC into Aquarius - FOR INTERNAL QA/QC ONLY 
####################################################################

import logging
from logging.handlers import RotatingFileHandler
import traceback
import sys
import pandas as pd
import win32com.client
import requests
import os
from datetime import datetime, timedelta
from dotenv import load_dotenv
# local python functions
load_dotenv()
root_path = os.getenv('ROOT_PATH')
print(root_path)
ff = root_path + 'Python_Scripts\Functions'

if ff not in sys.path:
    sys.path.insert(0, ff)
from aq_api_client import aq_api_client

#Set up debugging info
logger = logging.getLogger("Rotating Log")
logger.setLevel(logging.DEBUG)
handler = RotatingFileHandler(root_path + '\AQ_Logs\log_eccc_' +  str(datetime.today().month).zfill(2) + '_' + str(datetime.today().year) + '.txt')


formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
handler.setFormatter(formatter)
logger.addHandler(handler)

def format_time(x):
    return x.isoformat() + "Z"

try:

    #Open session
    session = aq_api_client()
    session.connect()

    #Time-series IDs taken from AQ
    ta_id = 'a081122e71334db9ad49203a6930f815'
    sd_id = '58cc402b86cf4a6b9e3407223b404482'

    #Get the last time stamp of the time-series
    resp_ta = session.publish.get('/GetTimeSeriesDescriptionListByUniqueId/?TimeSeriesUniqueIds=' + ta_id)
    resp_ta_json = resp_ta.json()['TimeSeriesDescriptions']

    resp_sd = session.publish.get('/GetTimeSeriesDescriptionListByUniqueId/?TimeSeriesUniqueIds=' + sd_id)
    resp_sd_json = resp_sd.json()['TimeSeriesDescriptions']

    latest_time_ta = (datetime.strptime(resp_ta_json[0]['CorrectedEndTime'].split("T")[0], "%Y-%m-%d") - timedelta(1)).strftime("%Y-%m-%d")
    latest_time_sd = (datetime.strptime(resp_sd_json[0]['CorrectedEndTime'].split("T")[0], "%Y-%m-%d") - timedelta(1)).strftime("%Y-%m-%d")

    #Today + 1 day (just to be sure we get newest data)
    end = (datetime.now() + timedelta(1)).strftime("%Y-%m-%d")

    #API calls to ECCC
    #TA data available hourly
    url_hourly_new = "https://api.weather.gc.ca/collections/climate-hourly/items?datetime=" + latest_time_ta + "/" + end + "&CLIMATE_IDENTIFIER=1086558&sortby=PROVINCE_CODE,CLIMATE_IDENTIFIER,LOCAL_DATE"
    print(url_hourly_new)
    puntzi_data_hr = requests.get(url_hourly_new).json()
    hour_df = pd.DataFrame.from_dict(puntzi_data_hr['features'])['properties'].apply(pd.Series)
    temp_df = hour_df[['UTC_DATE', 'TEMP']]
    temp_df = temp_df.rename(columns={"UTC_DATE": "Time", "TEMP": "Value"})
    temp_df['Time'] = pd.to_datetime(temp_df['Time'])
    temp_df['Time'] = temp_df['Time'].apply(lambda x: format_time(x))
    temp_df = temp_df.dropna(subset = ['Value'])
    print(temp_df)

    #SD data only available daily
    url_daily_new = "https://api.weather.gc.ca/collections/climate-daily/items?datetime=" + latest_time_sd + "/" + end + "&CLIMATE_IDENTIFIER=1086558&sortby=PROVINCE_CODE,CLIMATE_IDENTIFIER,LOCAL_DATE"
    puntzi_data_day = requests.get(url_daily_new).json()
    sd_df = pd.DataFrame.from_dict(puntzi_data_day['features'])['properties'].apply(pd.Series)
    sd_df = sd_df[['LOCAL_DATE', 'SNOW_ON_GROUND']]
    sd_df['LOCAL_DATE'] = pd.to_datetime(sd_df['LOCAL_DATE'])
    sd_df['Time'] = sd_df['LOCAL_DATE'] + pd.DateOffset(hours=8)
    sd_df = sd_df[['Time', 'SNOW_ON_GROUND']]
    sd_df['Time'] = sd_df['Time'].apply(lambda x: format_time(x))
    sd_df = sd_df.rename(columns={"SNOW_ON_GROUND": "Value"})
    sd_df = sd_df.dropna(subset = ['Value'])


    #Create JSON to make POST request
    dict_ta = dict()
    dict_sd = dict()

    dict_ta["UniqueId"] = ta_id
    dict_sd["UniqueId"] = sd_id

    dict_ta["Points"] = temp_df.to_dict('records')
    dict_sd["Points"] = sd_df.to_dict('records')

    # Append data
    t = session.acquisition.post("/timeseries/" + ta_id + "/append/", json=dict_ta)
    session.acquisition.post("/timeseries/" + sd_id + "/append/", json=dict_sd)
    print(t)

    logger.info("All good")

    #End session
    session.disconnect()

except Exception as e:
    logger.error(str(e))
    logger.error(traceback.format_exc())
