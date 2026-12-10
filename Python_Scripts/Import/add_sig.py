########################################################################
# Created by C. Riddel, May 21, 2025
# This script adds Signal Strength data from NOAA DADDS to the 
# Snow Stations in Aquarius
# 
########################################################################

import pandas as pd
import requests
import os
from dotenv import load_dotenv

load_dotenv()

import sys
import json
from datetime import datetime, timezone, UTC
import dateutil.relativedelta
from requests import Session
import re
import time as time
from datetime import datetime, timezone, timedelta

root_path = os.getenv('ROOT_PATH')
ff = root_path + r'Python_Scripts\Functions'

if ff not in sys.path:
    sys.path.insert(0, ff)
from aq_api_client import aq_api_client
import logging
from logging.handlers import RotatingFileHandler
import traceback
import smtplib
from email.mime.text import MIMEText

import warnings
warnings.filterwarnings("ignore")

#Set up debugging info
logger = logging.getLogger("Rotating Log")
logger.setLevel(logging.DEBUG)
handler = RotatingFileHandler(root_path + r'AQ_Logs\signalstrength_alert_' + str(datetime.today().month).zfill(2) + '_' + str(datetime.today().year) + '.txt')
formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
handler.setFormatter(formatter)
logger.addHandler(handler)

#function for formatting timestamp from DADDS
def get_datetime(x):
    sr_regex = re.compile(r"[\s'\"]")
    num_regex = re.compile(r"\d+")
    ts = int(num_regex.search(x).group(0))/1000
    #print(ts)
    date_str = datetime.fromtimestamp(ts, UTC).strftime("%Y-%m-%d %H:00:00Z")
    return(date_str)

#function for getting extended attributes responsibility and NESDIS ID   
def get_info(session, x):
    resp = ''
    nesdis = ''
    status = ''
    response = session.publish.get("/GetLocationData?LocationIdentifier=" + x)
    for i in response.json()['ExtendedAttributes']:
        if i['Name'] == 'NESDIS_ID_SNOW' and 'Value' in i:
            nesdis = i['Value']
        elif i['Name'] == 'RESPONSIBILITY_SNOW' and 'Value' in i:
            resp = i['Value']
        elif i['Name'] == 'STATUS_SNOW' and 'Value' in i:
            status = i['Value']
    return status, resp, nesdis
    
def main():
    try:
        #Connect to Aquarius API client
        session = aq_api_client()
        session.connect()
        
        #Get Location data and create dataframe
        response_loc = session.publish.get("/GetLocationDescriptionList")
        json_loc = response_loc.json()
        filtered_list = [
        dictionary for dictionary in json_loc['LocationDescriptions']
        ]
          
        df_loc = pd.DataFrame.from_dict(filtered_list)

        df_loc = df_loc[(df_loc['PrimaryFolder'] == "Locations.SNOW.Snow Weather Stations")]
        
        df_loc['info'] = df_loc['Identifier'].apply(lambda x: get_info(session, x))
        df_loc[['status', 'resp', 'nesdis']] = pd.DataFrame(df_loc['info'].tolist(), index=df_loc.index)
        df_loc = df_loc.drop(columns='info')
        df_loc = df_loc[(df_loc['status'] == 'Active') & (df_loc['resp'] == 'BC ENV')]
        
        #Iterrate through and append Signal Strength data
        
        token = os.getenv("DADDS_TOKEN")
                
        payload = {'Authorization': token}
        headers = {"Accept":"application/json",
                            "Accept-Language":"en-US,en"
                }
                
        date_now = datetime.utcnow()
        datestrfrom = datetime.strftime(date_now - timedelta(days = 1), format='%Y-%m-%dT%H:%m:%S')
        datestrto = datetime.strftime(date_now, format='%Y-%m-%dT%H:%m:%S')
        for index, row in df_loc.iterrows():
            print(row['Identifier'])
            try:
                nesid = row['nesdis']
                dict_sig = dict()
                page = 1
                url = "https://dadds-dcs-api.data.nesdis.noaa.gov/rest/messages?platforms=" + nesid
                r = requests.request("GET", url, headers=payload)
                filtered_list = [
                    dictionary for dictionary in r.json()['data']
                    ]
                df_sig = pd.DataFrame.from_dict(filtered_list)
                if len(df_sig) > 0:
                    df_sig['time'] = pd.to_datetime(df_sig['time'])
                    df_sig['Time'] = (df_sig['time'].dt.floor('h')).astype(str)
                    df_sig = df_sig.rename(columns={'sigStrength':'Value'})
                    df_sig = df_sig[['Time', 'Value']]
                    df_sig = df_sig[~(df_sig.Time.isna()) & ~(df_sig.Value.isna())]
                    
                    if len(df_sig) > 0:
                        #print(df_sig)
                        response_ts = session.publish.get("/GetTimeSeriesDescriptionList?LocationIdentifier=" + row['Identifier'])
                        json_ts = response_ts.json()
                        filtered_list_ts = [
                            dictionary for dictionary in json_ts['TimeSeriesDescriptions']
                        ]
                        df_temp_ts = pd.DataFrame.from_dict(filtered_list_ts)
                        #print(df_temp_ts)
                        df_temp_ts = df_temp_ts[df_temp_ts['Identifier'].str.contains("SignalStrength.Telemetry@")]
                        if len(df_temp_ts) > 0:
                            unique_id = df_temp_ts['UniqueId'].values[0]
                            #print(unique_id)
                            dict_sig["Points"] = df_sig.to_dict('records')
                            #print(unique_id)
                            s = session.acquisition.post("/timeseries/" + unique_id + "/append/", json=dict_sig)
                            #print(s)
                    
            except Exception as e:
                logger.error(str(e))
                logger.error(traceback.format_exc())
            
        session.disconnect()
        logger.info("Success")
    except Exception as e:
        logger.error(str(e))
        logger.error(traceback.format_exc())
        
if __name__ == "__main__":
    main()   
