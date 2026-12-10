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
from AGOL_Connect import delete_all_features, add_new_feature, get_layer, overwrite_layer

def get_info(identifier, session):
    data_source = ''
    resp = session.publish.get("/GetLocationData?LocationIdentifier=" + identifier)
    Description = ''
    for i in resp.json()['ExtendedAttributes']:
        if i['Name'] == 'DATASOURCE_GW' and 'Value' in i:
            data_source = i['Value']
    if 'Description' in resp.json(): 
        Description = resp.json()['Description']
    elev = resp.json()['Elevation']
    return data_source, Description, elev

def main():
    #Set up debugging info
    logger = logging.getLogger("Rotating Log")
    logger.setLevel(logging.DEBUG)
    handler = RotatingFileHandler(root_path + r'AQ_Logs\log_agol_gw_' + str(datetime.datetime.today().month).zfill(2) + '_' + str(datetime.datetime.today().year) + '.txt')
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
        ]

        #Create dataframe
        df_loc = pd.DataFrame.from_dict(filtered_list)
        df_loc.Tags = df_loc.Tags.astype('str')

        #Filter by PGOWN wells
        df_loc = df_loc[(df_loc['PrimaryFolder'] == "Locations.GROUNDWATER.Active Wells") | (df_loc['PrimaryFolder'] == "Locations.GROUNDWATER.Inactive Wells")]
        df_loc = df_loc[['UniqueId', 'Identifier', 'Name', 'Publish']]
        df_loc = df_loc.rename(columns={"Identifier": "LOCATION_ID", "Name": "LOCATION_NAME"})
        df_loc['info'] = df_loc['LOCATION_ID'].apply(lambda x: get_info(x, session))
        df_loc[['data_source', 'summary', 'elevation']] = pd.DataFrame(df_loc['info'].tolist(), index=df_loc.index)
        df_loc = df_loc.drop(columns='info')
        df_loc = df_loc.rename(columns={"LOCATION_NAME":"name", "data_source":"datasource"})
        df_loc = df_loc[['LOCATION_ID', 'name', 'Publish', 'datasource', 'summary', 'elevation']]

        #Read in GWELLS Active PGOWN wells
        offset_active=0
        url = "https://apps.nrs.gov.bc.ca/gwells/api/v1/wells?observation_well_status=Active"
        gwells_df_active = pd.DataFrame.from_dict(requests.get(url).json()['results'])
        gwells_df_active = gwells_df_active[['well_tag_number', 'observation_well_number', 'observation_well_status', 'latitude', 'longitude', 'ems', 'street_address']]
        while len(requests.get(url).json()["results"]) > 0:
            offset_active += 100
            url = "https://apps.nrs.gov.bc.ca/gwells/api/v1/wells?limit=100&offset=" + str(offset_active) + "&observation_well_status=Active"
            df_temp = pd.DataFrame.from_dict(requests.get(url).json()['results'])
            if len(df_temp) > 0:
                df_temp = df_temp[['well_tag_number', 'observation_well_number', 'observation_well_status', 'latitude', 'longitude', 'ems', 'street_address']]
                gwells_df_active = pd.concat([gwells_df_active, df_temp], axis=0)

        #Read in GWELLS Inactive PGOWN wells
        offset_inactive=0
        url = "https://apps.nrs.gov.bc.ca/gwells/api/v1/wells?observation_well_status=Inactive"
        gwells_df_inactive = pd.DataFrame.from_dict(requests.get(url).json()['results'])
        gwells_df_inactive = gwells_df_inactive[['well_tag_number', 'observation_well_number', 'observation_well_status', 'latitude', 'longitude', 'ems', 'street_address']]
        while len(requests.get(url).json()["results"]) > 0:
            offset_inactive += 100
            url = "https://apps.nrs.gov.bc.ca/gwells/api/v1/wells?limit=100&offset=" + str(offset_inactive) + "&observation_well_status=Inactive"
            df_temp = pd.DataFrame.from_dict(requests.get(url).json()['results'])
            if len(df_temp) > 0:
                df_temp = df_temp[['well_tag_number', 'observation_well_number', 'observation_well_status', 'latitude', 'longitude', 'ems', 'street_address']]
                gwells_df_inactive = pd.concat([gwells_df_inactive, df_temp], axis=0)

        #Concatenate GWELLS dfs
        gwells_df = pd.concat([gwells_df_active, gwells_df_inactive], axis=0)
        gwells_df['label'] = "OW" + gwells_df['observation_well_number'].astype(int).astype(str).str.zfill(3)

        #Merge GWELLS df and Location df
        df_merge = pd.merge(left=gwells_df, right=df_loc, how='left', left_on='label', right_on='LOCATION_ID')
        df_merge['no_name'] = df_merge['observation_well_number'].apply(lambda x: "OBS WELL " + str(int(x)))
        df_merge['name'] = df_merge['name'].fillna(df_merge['no_name'])
        df_merge.loc[(df_merge['Publish'] == False), 'datasource'] = np.nan
        df_merge = df_merge[df_merge['Publish'] == True]
        df_merge = df_merge.rename(columns={'observation_well_number':'uniqueID', 'observation_well_status':'status', 'ems':'emsid', 'well_tag_number':'welltagno'})
        df_merge = df_merge[['label', 'latitude', 'longitude', 'datasource', 'status', 'welltagno', 'emsid', 'uniqueID', 'elevation', 'summary', 'name']]
        df_merge['summary'] = df_merge['summary'].str.replace("RESP:PGOWN ","") 
        df_merge['summary'] = df_merge['summary'].str.replace("RESP:PGOWN","") 
        df_merge.loc[((df_merge['datasource'] == 'Telemetry') & (df_merge['status'] == 'Active')), 'datasource'] = 'Active well with real-time data'
        df_merge.loc[((df_merge['datasource'] == 'Non-Telemetry') & (df_merge['status'] == 'Active')), 'datasource'] = 'Active well without real-time data'
        df_merge.loc[(df_merge['status'] == 'Inactive'), 'datasource'] = 'Inactive well'
        df_merge['obswellcode'] = df_merge['uniqueID'].astype(str)
        df_merge['x'] = df_merge['longitude']
        df_merge['y'] = df_merge['latitude']
        #Filter two dfs for different layers
        df_merge_active = df_merge[(df_merge['status'] == "Active")] 
        df_merge_inactive = df_merge[(df_merge['status'] == "Inactive")]
        #df_merge_inactive_no_data = df_merge[(df_merge['status'] == "Inactive - No Data")]
        
        #save two layers
        df_merge.to_csv(root_path + r'Data\Temp\GW_All.csv', index = False)

        overwrite_layer('89ec1378ed9e4c9aa6495c2f21a4eece', root_path + r'Data\Temp\GW_All.csv')
  
        
        logger.info("Layer Updated")
        
    except Exception as e:
        logger.error(str(e))
        logger.error(traceback.format_exc())
 
if __name__ == "__main__":
    main()
