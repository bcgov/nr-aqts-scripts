####################################################################################################
# Created by Carmen Riddel
# Sept 24, 2026                        
# To ingest snow data from Fire Weather DataMart into Aquarius 
####################################################################################################

import logging
from logging.handlers import RotatingFileHandler
import traceback
import pandas as pd
import numpy as np
import os
import sys
#import ssl
#ssl._create_default_https_context = ssl._create_unverified_context
from dotenv import load_dotenv
# local python functions
load_dotenv()
root_path = os.getenv('ROOT_PATH')
ff = root_path + r'Python_Scripts\Functions'
if ff not in sys.path:
    sys.path.insert(0, ff)
from aq_api_client import aq_api_client
import json
from datetime import datetime, timedelta, time, timezone
import requests
import re
import warnings
warnings.filterwarnings("ignore")
import xml.dom.minidom

#Set up debugging info
logger = logging.getLogger("Rotating Log")
logger.setLevel(logging.DEBUG)
handler = RotatingFileHandler(r'C:\AQUARIUS\AQ_Logs\log_fireweather_' + str(datetime.today().month).zfill(2) + '_' + str(datetime.today().year) + '.txt')
formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
handler.setFormatter(formatter)
logger.addHandler(handler)
       

#Function to get data from datamart
def get_dm_data(url):
    #pc_val = None
    sd_val = None
    ta_val = None
    date = None
    response = requests.get(url)
    if response.status_code == 200:
        dom = xml.dom.minidom.parseString(response.content)
        urlset = dom.getElementsByTagName("elements")[0]
        for url in urlset.getElementsByTagName("element"):
            #if url.attributes['name'].value == 'pcpn_amt_pst1hr' and url.attributes['value'].value != "MSNG":
                #pc_val = float(url.attributes['value'].value)
            if url.attributes['name'].value == 'snw_dpth' and url.attributes['value'].value != "MSNG":
                sd_val = float(url.attributes['value'].value)
            if url.attributes['name'].value == 'air_temp' and url.attributes['value'].value != "MSNG":
                ta_val = float(url.attributes['value'].value)
        date = dom.getElementsByTagName("gml:timePosition")[0].firstChild.nodeValue
    return [[date, sd_val, ta_val]] #add pc_val to this list and uncomment above if adding precip


def main():
    try:
        
        #base url
        url_base = "https://dd.weather.gc.ca/today/observations/swob-ml/partners/bc-forestry/"
        
        snow_loc_df = pd.read_csv(root_path + r'Python_Scripts\Import\Config\bcws_snow.csv')
        param_dict = {'SD':'snw_dpth', 
                      'TA':'air_temp'}
        print(snow_loc_df)
        session = aq_api_client()
        session.connect()
        
        response_ts = session.publish.get("/GetTimeSeriesDescriptionList")
        json_ts = response_ts.json()
        df_ts = pd.DataFrame.from_dict(json_ts['TimeSeriesDescriptions'])
        #Filter time-series list by station codes in config
        df_ts = df_ts[df_ts['LocationIdentifier'].isin(snow_loc_df['new station code'])]
        print(df_ts)
        

        date_now = datetime.now(timezone.utc) 
        
        for index, row in snow_loc_df.iterrows():
            station_id = row['new station code']
            station_name = row['Name']
            station_code = row['STATION.CODE']
            df_ts['CorrectedEndTime'] = pd.to_datetime(df_ts['CorrectedEndTime'], utc=True)
        
            date_min = df_ts['CorrectedEndTime'][df_ts['LocationIdentifier'] == station_id].min()
            #print(date_now)
            if pd.isna(date_min):
                date_min = pd.to_datetime(datetime.combine(datetime.now().date(), time.min, tzinfo=timezone.utc))
          
            df_data = pd.DataFrame()
            print(date_min)
        
            date_iter = date_min
            #XML files on web are split by hour - so need to iterate through
            while date_iter <= date_now:
                url_date_str = datetime.strftime(date_iter, '%Y%m%d')
                xml_date_str = datetime.strftime(date_iter, '%Y-%m-%d-%H%M')
                df_array = get_dm_data(url_base + url_date_str + '/' + str(station_code) + '/' + xml_date_str + '-bc-wmb-' + str(station_code) + '-AUTO-swob.xml')
                #print(url_base + url_date_str + '/' + str(station_code) + '/' + xml_date_str + '-bc-wmb-' + str(station_code) + '-AUTO-swob.xml')
                #print(df_array)
                col = ['Time'] + list(param_dict.values())
                df_temp = pd.DataFrame(df_array, columns=col)
                if len(df_data) == 0:
                    df_data = df_temp
                else:
                    df_data = pd.concat([df_data, df_temp], ignore_index=True)
                date_iter += timedelta(hours=1)
            
            #print(df_data)
            
            for param in param_dict.keys():
                try:
                    print(param)
                    unique_id = df_ts['UniqueId'][(df_ts['LocationIdentifier'] == station_id) & (df_ts['ParameterId'] == param)].values[0]
                    df_param = df_data.rename(columns={param_dict[param]: "Value"})
                    df_param = df_param[['Time', 'Value']]
                    df_param = df_param[~df_param['Value'].isna()]
                    
                    if len(df_param) > 0:
                        #Create JSON from dataframe
                        data_dict = dict()
                        data_dict["UniqueId"] = unique_id
                        data_dict["Points"] = df_param.to_dict('records')
                        #print(data_dict)
                        #Post data
                        data_req = session.acquisition.post("/timeseries/" + unique_id + "/append/", json=data_dict)
                        #logger.info("Data added for " + station_id + " - " + param)
                    else:
                        logger.info("No data for " + station_id + " " + param)
                except Exception as e:
                    logger.info("No data for " + station_id + " " + param)

      
        session.disconnect()

    except Exception as e:
        logger.error(str(e))
        logger.error(traceback.format_exc())


if __name__ == "__main__":
    main()