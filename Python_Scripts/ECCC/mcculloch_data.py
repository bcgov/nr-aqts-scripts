####################################################################################################
# Created by Carmen Riddel
# Dec 4, 2024                        
# To ingest data from Fire Weather and ECCC DataMart into Aquarius - FOR INTERNAL QA/QC ONLY 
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
print(root_path)
ff = root_path + 'Python_Scripts\Functions'
if ff not in sys.path:
    sys.path.insert(0, ff)
from aq_api_client import aq_api_client
import json
from datetime import datetime, timedelta
import requests
import re
import warnings
warnings.filterwarnings("ignore")
from bs4 import BeautifulSoup
import xml.dom.minidom

#Set up debugging info
logger = logging.getLogger("Rotating Log")
logger.setLevel(logging.DEBUG)
handler = RotatingFileHandler(r'C:\AQUARIUS\AQ_Logs\log_mcculloch_' + str(datetime.today().month).zfill(2) + '_' + str(datetime.today().year) + '.txt')
formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
handler.setFormatter(formatter)
logger.addHandler(handler)


try:
    def format_time(x):
        return x.isoformat() + "Z"
        
    #Function to get data from Fire Weather
    def find_ta_files(ta_url):
        soup = BeautifulSoup(requests.get(ta_url).text)
        hrefs = []
        for a in soup.find_all('a'):
            hrefs.append(a['href'])
        return hrefs
        
    #Function to get data from datamart
    def get_dm_data(url, param):
        dataval = None
        date = None
        response = requests.get(url)
        if response.status_code == 200:
            dom = xml.dom.minidom.parseString(response.content)
            urlset = dom.getElementsByTagName("elements")[0]
            for url in urlset.getElementsByTagName("element"):
                if url.attributes['name'].value == param and url.attributes['value'].value != "MSNG":
                    dataval = int(url.attributes['value'].value)
            date = dom.getElementsByTagName("gml:timePosition")[0].firstChild.nodeValue
        return date, dataval
  
    #url for TA dataset
    ta_url_base = "https://www.for.gov.bc.ca/ftp/HPR/external/!publish/BCWS_DATA_MART/"
    
    #base of url for datamart
    sd_url_base = "https://dd.weather.gc.ca/observations/swob-ml/partners/bc-tran/"

    #AQ time-series IDs
    ta_id = '2868b919415845569ae8aef966621bb5'
    sd_id = 'dc49fb2419bd497c9341c4ff61e7e1b8'
    pc_id = 'b03c5e45318e4bb1a547e3876f228fbe'

    session = aq_api_client()
    session.connect()

    mcculloch_ts = session.publish.get("/GetTimeSeriesDescriptionList?LocationIdentifier=2F03AP")
    mcculloch_json = mcculloch_ts.json()

    ta_dict_json = [
        dictionary for dictionary in mcculloch_json['TimeSeriesDescriptions']
        if dictionary['UniqueId'] == ta_id
    ]

    sd_dict_json = [
        dictionary for dictionary in mcculloch_json['TimeSeriesDescriptions']
        if dictionary['UniqueId'] == sd_id
    ]
    print(1)
    #2025-01-08 - turning off ingest to TA time-series as the same data is now being collected via GOES and the for.gov.bc.ca site was causing issues.
    '''
    ############TA Data############

    #Start date of data to pull is the last day of data in the time-series already (with one day of buffer)
    start_date_ta = (datetime.strptime(ta_dict_json[0]['CorrectedEndTime'][:10], '%Y-%m-%d') - timedelta(days=1)).strftime('%Y-%m-%d')
    end_date_ta = datetime.today() - timedelta(days=3)
    #logger.info(start_date_ta)
    #accounting for data over two calendar years
    year_list = []
    year_list.append(start_date_ta[:4])
    
    if (datetime.today() + timedelta(days=1)).strftime("%Y") != start_date_ta[0:4]:
        year_list.append((datetime.today() + timedelta(days=1)).strftime("%Y"))
    #logger.info(year_list)    
    #end date is today (with one day of buffer) 
    date_list_ta = pd.date_range(start=start_date_ta, end=end_date_ta)
    date_list_ta = [date_obj.strftime('%Y-%m-%d') for date_obj in date_list_ta]
    #logger.info(date_list_ta)
    df_ta = pd.DataFrame(columns=['DATE_TIME', 'HOURLY_TEMPERATURE'])
    for year in year_list:
        #get list of files to download based on start/end time
        list_of_links = find_ta_files(ta_url_base + year + "/")

        for link in list_of_links:
            #logger.info(link)
            for j in date_list_ta:
                #logger.info(j)
                if j in link and ".csv" in link:
                    logger.info(link)
                    df_temp_ta = pd.read_csv("https://www.for.gov.bc.ca" + link)
                    df_temp_ta = df_temp_ta[['DATE_TIME', 'HOURLY_TEMPERATURE']][df_temp_ta['STATION_NAME'] == 'IDABEL LAKE 3']
                    df_ta = pd.concat([df_ta, df_temp_ta], axis=0)

    df_ta['DATE_TIME'] = df_ta['DATE_TIME'].astype(str)
    df_ta['datefix'] = df_ta['DATE_TIME'].apply(lambda x: x[:4] + "-" + x[4:6] + "-" + x[6:8] + " " + x[8:10] + ":00:00") 

    df_ta['Time'] = pd.to_datetime(df_ta['datefix']) + timedelta(hours=8)
    df_ta['Time'] = df_ta['Time'].apply(lambda x: format_time(x))

    df_ta = df_ta.rename(columns={"HOURLY_TEMPERATURE": "Value"})
    df_ta = df_ta[['Time', 'Value']]
    df_ta = df_ta[~df_ta['Value'].isna()]

    #Create JSON from dataframe
    dict_ta = dict()
    dict_ta["UniqueId"] = ta_id
    dict_ta["Points"] = df_ta.to_dict('records')

    #Post data
    ta_req = session.acquisition.post("/timeseries/" + ta_id + "/append/", json=dict_ta)
    '''
    ################# PC and SD Data ##############################

    df_sd = pd.DataFrame(columns=['Time', 'Value'])
    df_pc = pd.DataFrame(columns=['Time', 'Value'])
    #Get start date for SD (and same used for PC) based on time-series end datetime in AQ
    start_date_sd = '2025-12-08'#(datetime.strptime(sd_dict_json[0]['CorrectedEndTime'][:10], '%Y-%m-%d') - timedelta(days=1)).strftime('%Y-%m-%d')
    date_list_sd = pd.date_range(start=start_date_sd, end=datetime.today() + timedelta(days=1))
    date_list_sd = [date_obj.strftime('%Y-%m-%d') for date_obj in date_list_sd]
    #Nested loop necessary for way XML files are named
    for i in date_list_sd:
        print(i)
        for j in range(24):
            hours = str(j).zfill(2) + "00"
            date = i.replace("-", "")
            sd_url = sd_url_base + date + "/33099/" + i + "-" + hours + "-bc-tran-33099-AUTO-swob.xml"
            sd_val = get_dm_data(sd_url, 'snw_dpth')
            pc_val = get_dm_data(sd_url, 'pcpn_snc_last_reset')
            df_temp_sd = pd.DataFrame.from_records([sd_val], columns = ['Time', 'Value'])
            df_sd = pd.concat([df_sd, df_temp_sd], axis=0)
            df_temp_pc = pd.DataFrame.from_records([pc_val], columns = ['Time', 'Value'])
            df_pc = pd.concat([df_pc, df_temp_pc], axis=0)
    # Remove None/NA vales from dataframes    
    df_sd = df_sd[(~df_sd['Time'].isna()) & (~df_sd['Value'].isna())]
    df_pc = df_pc[(~df_pc['Time'].isna()) & (~df_pc['Value'].isna())]
    #Convert to JSON
    
    if len(df_sd) > 0:
        dict_sd = dict()
        dict_sd["UniqueId"] = sd_id
        dict_sd["Points"] = df_sd.to_dict('records')
        session.acquisition.post("/timeseries/" + sd_id + "/append/", json=dict_sd)
    if len(df_pc) > 0:
        dict_pc = dict()
        dict_pc["UniqueId"] = pc_id
        dict_pc["Points"] = df_pc.to_dict('records')
        #Post data
        session.acquisition.post("/timeseries/" + pc_id + "/append/", json=dict_pc)


    session.disconnect()

except Exception as e:
    logger.error(str(e))
    logger.error(traceback.format_exc())
