import pandas as pd
import requests
import os
import sys
import datetime
import pytz
from dotenv import load_dotenv
# local python functions
load_dotenv()
root_path = os.getenv('ROOT_PATH')
ff = root_path + 'Python_Scripts\Functions'
if ff not in sys.path:
    sys.path.insert(0, ff)
from aq_api_client import aq_api_client
import logging
from logging.handlers import RotatingFileHandler
import traceback
from AGOL_Connect import overwrite_layer

#Function to get extra data from each loc
def get_info(identifier, session):
    status = ''
    lat = 0
    lon = 0
    owner = ''
    resp = session.publish.get("/GetLocationData?LocationIdentifier=" + identifier)
    for i in resp.json()['ExtendedAttributes']:
        if i['Name'] == 'STATUS_SNOW':
            status = i['Value']
        elif i['Name'] == 'RESPONSIBILITY_SNOW' and 'Value' in i:
            owner = i['Value']
    lat = resp.json()['Latitude']
    lon = resp.json()['Longitude']
    elev = resp.json()['Elevation']
    return elev, status, lat, lon, owner

#Function to get deg/min
def get_dm(x):
    deg = abs(int(x))
    mins = abs(round((deg - abs(x))*60))
    return deg, mins

def main():
    
    #Set up debugging info
    logger = logging.getLogger("Rotating Log")
    logger.setLevel(logging.DEBUG)
    handler = RotatingFileHandler(root_path + 'AQ_Logs\log_agol_snow_' + str(datetime.datetime.today().month).zfill(2) + '_' + str(datetime.datetime.today().year) + '.txt')
    formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
    handler.setFormatter(formatter)
    logger.addHandler(handler)

    try:
        session = aq_api_client()
        session.connect()

        #Can add to this list if there are anymore locations we do not want to show on the map
        excluded_list = ['3A23P']

        response_loc = session.publish.get("/GetLocationDescriptionList")
        json_loc = response_loc.json()
        filtered_list = [
            dictionary for dictionary in json_loc['LocationDescriptions']
            if dictionary['PrimaryFolder'] == "Locations.SNOW.Snow Weather Stations"
        ]

        df_loc = pd.DataFrame.from_dict(filtered_list)
        df_loc.Tags = df_loc.Tags.astype('str')
        df_loc = df_loc[['Identifier', 'Name']]

        df_loc = df_loc.rename(columns={"Identifier": "LOCATION_ID", "Name": "LOCATION_NAME"})
        df_loc = df_loc[~df_loc['LOCATION_ID'].isin(excluded_list)]
        df_loc['info'] = df_loc['LOCATION_ID'].apply(lambda x: get_info(x, session))
        df_loc[['ELEVATION', 'STATUS', 'LATITUDE', 'LONGITUDE', 'OWNER']] = pd.DataFrame(df_loc['info'].tolist(), index=df_loc.index)
        df_loc = df_loc.drop(columns='info')

        #Condense list of data owners
        df_loc = df_loc[df_loc['OWNER'] != 'Fort Nelson First Nation']
        df_loc['OWNER'][df_loc['OWNER'] == 'ENV/Coast Mountain Hydro'] = 'Coast Mountain Hydro'
        df_loc['OWNER'][df_loc['OWNER'] == 'BC HYDRO'] = 'BC Hydro'
        df_loc['OWNER'][df_loc['OWNER'] == 'BC ENV'] = 'Ministry of Environment and Climate Change Strategy'

        df_loc['LATITUDE_DEG_MIN'] = df_loc['LATITUDE'].apply(lambda x: get_dm(x))
        df_loc['LONGITUDE_DEG_MIN'] = df_loc['LONGITUDE'].apply(lambda x: get_dm(x))
        df_loc[['LATITUDE_DEG', 'LATITUDE_MIN']] = pd.DataFrame(df_loc['LATITUDE_DEG_MIN'].tolist(), index=df_loc.index)
        df_loc[['LONGITUDE_DEG', 'LONGITUDE_MIN']] = pd.DataFrame(df_loc['LONGITUDE_DEG_MIN'].tolist(), index=df_loc.index)
        df_loc = df_loc.drop(columns=['LATITUDE_DEG_MIN', 'LONGITUDE_DEG_MIN'])
        snow_url = "https://bcmoe-prod.aquaticinformatics.net/Report/Show/Snow."
        df_loc['AQRT_REPORT_URL'] = df_loc['LOCATION_ID'].apply(lambda x: snow_url + str(x) + ".Automated Snow Weather Station Graph/")

        #Read in csv which has the camera URLs
        df_cam = pd.read_csv(root_path + 'Python_Scripts\AGOL\SnowCameras.csv')

        #Join camera df with main df
        df_loc = pd.merge(df_loc, df_cam, how='left', on='LOCATION_ID')
        df_loc['STATUS'][(~df_loc['URL_Camera'].isna()) & (df_loc['STATUS'] == 'Active')] = "Active - Camera"

        df_loc = df_loc[['LOCATION_ID', 'LOCATION_NAME', 'ELEVATION', 'STATUS', 'LATITUDE', 'LONGITUDE', 'LATITUDE_DEG', 'LATITUDE_MIN', 'LONGITUDE_DEG','LONGITUDE_MIN', 'OWNER','AQRT_REPORT_URL', 'URL_Camera']]

        df_loc_active = df_loc[(df_loc['STATUS'] == "Active") | (df_loc['STATUS'] == "Active - Camera")] 
        df_loc_inactive = df_loc[(df_loc['STATUS'] == "Inactive")]

        df_loc_active.to_csv(root_path + 'Data\Temp\ASWS_Active.csv', index = False)
        df_loc_inactive.to_csv(root_path + 'Data\Temp\ASWS_Inactive.csv', index = False)
        
        overwrite_layer('272c220da4c046cd900423a1a0fb7674', root_path + 'Data\Temp\ASWS_Active.csv')
        overwrite_layer('cc2a7d8a837d48f8aa129da37583d722', root_path + 'Data\Temp\ASWS_Inactive.csv')
        
        logger.info("Layers Updated")
        
        session.disconnect()
    except Exception as e:
        logger.error(str(e))
        logger.error(traceback.format_exc())

if __name__ == "__main__":
    main()
