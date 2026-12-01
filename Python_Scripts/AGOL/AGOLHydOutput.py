import pandas as pd
import numpy as np
import requests
import os
import sys
import datetime
import pytz
from dotenv import load_dotenv
# local python functions
load_dotenv()
root_path = os.getenv('ROOT_PATH')
ff = root_path + r'Python_Scripts\Functions'

if ff not in sys.path:
    sys.path.insert(0, ff)
from aq_api_client import aq_api_client
import logging
from logging.handlers import RotatingFileHandler
import traceback
from AGOL_Connect import overwrite_layer_export_allowed

def get_info(identifier, session):
    status = ''
    lat = 0
    lon = 0
    owner = ''
    resp = session.publish.get("/GetLocationData?LocationIdentifier=" + identifier)
    #print(resp.json())
    for i in resp.json()['ExtendedAttributes']:
        if i['Name'] == 'Status':
            status = i['Value']
    lat = resp.json()['Latitude']
    lon = resp.json()['Longitude']
    elev = resp.json()['Elevation']
    desc = resp.json()['Description'].replace("RESP:BCPHN ", "").replace("RESP:BCPHN", "")
    #print(len(desc))
    #return resp.json()['ExtendedAttributes']
    return elev, status, lat, lon, desc

def get_date_min(LocationID, session):
    response_ts = session.publish.get("/GetTimeSeriesDescriptionList?LocationIdentifier=" + LocationID)
    json_ts = response_ts.json()
    filtered_list_ts = [dictionary for dictionary in json_ts['TimeSeriesDescriptions']]
    df_ts = pd.DataFrame.from_dict(filtered_list_ts)
    df_ts = df_ts[~df_ts['CorrectedStartTime'].isna()]
    return df_ts['CorrectedStartTime'].min().split("T")[0]

def main():
    #Set up debugging info
    logger = logging.getLogger("Rotating Log")
    logger.setLevel(logging.DEBUG)
    handler = RotatingFileHandler(root_path + r'AQ_Logs\log_agol_hyd_' + str(datetime.datetime.today().month).zfill(2) + '_' + str(datetime.datetime.today().year) + '.txt')
    formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
    handler.setFormatter(formatter)
    logger.addHandler(handler)
    
    try:
   
        #Create new session
        session = aq_api_client()
        session.connect()

        #Locations call
        response_loc = session.publish.get("/GetLocationDescriptionList")
        json_loc = response_loc.json()
        filtered_list = [
            dictionary for dictionary in json_loc['LocationDescriptions']
            if dictionary['PrimaryFolder'] == "Locations.HYDROMETRIC"
        ]

        df_loc = pd.DataFrame.from_dict(filtered_list)
        df_loc = df_loc[df_loc['Publish'] == True]
        df_loc.Tags = df_loc.Tags.astype('str')
        df_loc = df_loc[df_loc['Tags'].str.contains("Provincial Hydrometric Network")]
        df_loc = df_loc[['Identifier', 'Name']]
        df_loc = df_loc.rename(columns={"Identifier": "LOCATION_ID", "Name": "LOCATION_NAME"})
        df_loc['info'] = df_loc['LOCATION_ID'].apply(lambda x: get_info(x, session))
        df_loc[['ELEVATION', 'STATUS', 'LATITUDE', 'LONGITUDE', 'DESCRIPTION']] = pd.DataFrame(df_loc['info'].tolist(), index=df_loc.index)
        df_loc = df_loc.drop(columns='info')
        df_loc['ELEVATION'] = df_loc['ELEVATION'].replace({0:''})
        
        df_loc['DATE_ESTABLISHED'] = df_loc['LOCATION_ID'].apply(lambda x: get_date_min(x, session))
       
        df_loc.to_csv(root_path + r'Data\Temp\ProvHydNetLocations.csv', index = False)

        overwrite_layer_export_allowed('f9db64a40a464d588e355c636d99b041', root_path + r'Data\Temp\ProvHydNetLocations.csv')
  
        
        logger.info("Layer Updated")
        
    except Exception as e:
        logger.error(str(e))
        logger.error(traceback.format_exc())
 
if __name__ == "__main__":
    main()
