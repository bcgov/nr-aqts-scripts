########################################################################
# Created by C. Riddel, June 10, 2025
# This script exports a list of Aquarius locations and metadata to BCBox
########################################################################

import pandas as pd
import numpy as np
import sys
import os
import json
import requests
from dotenv import load_dotenv
# local python functions
load_dotenv()
root_path = os.getenv('ROOT_PATH')
ff = root_path + r'Python_Scripts\Functions'
if ff not in sys.path:
    sys.path.insert(0, ff)
from aq_api_client import aq_api_client
import os
import datetime
import pytz
import logging
from logging.handlers import RotatingFileHandler
import traceback
import warnings
warnings.filterwarnings("ignore")
import subprocess
import boto3 
from botocore.exceptions import ClientError
from botocore.config import Config


#Function to get additional attributes for each location
def get_info(identifier, session):
    data_source = ''
    status = ''
    resp = ''
    contact = ''
    apiresp = session.publish.get("/GetLocationData?LocationIdentifier=" + identifier)
    for i in apiresp.json()['ExtendedAttributes']:
        if i['Name'] == 'DATASOURCE_GW' and 'Value' in i:
            data_source = i['Value']
        elif i['Name'] == 'DATASOURCE_SNOW' and 'Value' in i:
            data_source = i['Value']
        elif i['Name'] == 'DATASOURCE_WQ' and 'Value' in i:
            data_source = i['Value']
        elif i['Name'] == 'Data Source' and 'Value' in i:
            data_source = i['Value']
        elif i['Name'] == 'DATASOURCE_HYDRO' and 'Value' in i:
            data_source = i['Value']
        if i['Name'] == 'STATUS_GW' and 'Value' in i:
            status = i['Value']
        elif i['Name'] == 'Status' and 'Value' in i:
            status = i['Value']
        elif i['Name'] == 'STATUS_SNOW' and 'Value' in i:
            status = i['Value']
        elif i['Name'] == 'STATUS_WQ' and 'Value' in i:
            status = i['Value']
        elif i['Name'] == 'STATUS_HYDRO' and 'Value' in i:
            status = i['Value']
        if i['Name'] == 'CONTACTNAME_GW' and 'Value' in i:
            contact = i['Value']
        elif i['Name'] == 'Contact Name' and 'Value' in i:
            contact = i['Value']
        elif i['Name'] == 'CONTACTNAME_SNOW' and 'Value' in i:
            contact = i['Value']
        elif i['Name'] == 'CONTACTNAME_WQ' and 'Value' in i:
            contact = i['Value']
        elif i['Name'] == 'CONTACTNAME_HYDRO' and 'Value' in i:
            contact = i['Value']
        if i['Name'] == 'RESPONSIBILITY_GW' and 'Value' in i:
            resp = i['Value']
        elif i['Name'] == 'Responsibility' and 'Value' in i:
            resp = i['Value']
        elif i['Name'] == 'RESPONSIBILITY_SNOW' and 'Value' in i:
            resp = i['Value']
        elif i['Name'] == 'RESPONSIBILITY_WQ' and 'Value' in i:
            resp = i['Value']
        elif i['Name'] == 'RESPONSIBILITY_HYDRO' and 'Value' in i:
            resp = i['Value']
    return apiresp.json()['Latitude'], apiresp.json()['Longitude'], apiresp.json()['Elevation'], apiresp.json()['LocationType'], data_source, status, resp, contact
    
def main():

    #Set up debugging info
    logger = logging.getLogger("Rotating Log")
    logger.setLevel(logging.DEBUG)
    handler = RotatingFileHandler(root_path + r'AQ_Logs\log_loc' + str(datetime.datetime.today().month).zfill(2) + '_' + str(datetime.datetime.today().year) + '.txt')
    formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
    handler.setFormatter(formatter)
    logger.addHandler(handler)

    try:
        session = aq_api_client()
        session.connect()
        response_loc = session.publish.get("/GetLocationDescriptionList")
        json_loc = response_loc.json()
        filtered_list = [
        dictionary for dictionary in json_loc['LocationDescriptions']
        ]
        
        df_loc = pd.DataFrame.from_dict(filtered_list)
        df_loc.Tags = df_loc.Tags.astype('str')
        df_loc['info'] = df_loc['Identifier'].apply(lambda x: get_info(x, session))
        df_loc[['Latitude', 'Longitude', 'Elevation', 'LocationType', 'DataSource', 'Status', 'OperatedBy', 'Contact']] = pd.DataFrame(df_loc['info'].tolist(), index=df_loc.index)
        df_loc = df_loc.drop(columns='info')
        df_loc = df_loc[df_loc['Publish'] == True]
        df_loc['OperatedBy'].replace({'PGOWN': 'Provincial Groundwater Observation Well Network',
                                                 'DFO': 'Department of Fisheries and Oceans',
                                                'BC ENV':'BC Ministry of Environment and Parks',
                                                'BC WLRS':'BC Ministry of Water, Land and Resource Stewardship'},
                                                inplace=True)
        df_loc['Elevation'].replace({0: ''},
                            inplace=True)
                            
        df_loc_desc = df_loc[['Name', 'Identifier', 'Latitude', 'Longitude', 'Elevation', 'LocationType', 'Status', 'DataSource', 'OperatedBy']]
        df_loc_desc.to_csv(root_path + r'Data\Temp\AquariusTimeSeries_Locations.csv', index=False)       
        
        
        session.disconnect()
        
        s3_conf = {
          'config': Config(
            request_checksum_calculation="when_required",
            response_checksum_validation="when_required"
          )       
        }
        
        s3 = boto3.client(
        service_name = 's3',
        aws_access_key_id=os.getenv('BCBOX_KEY'),
        aws_secret_access_key=os.getenv('BCBOX_SECRET_KEY'),
        endpoint_url=os.getenv('BCBOX_ENDPOINT'),
        config=s3_conf['config']
        )
        
        s3.upload_file(
            root_path + r'Data\Temp\AquariusTimeSeries_Locations.csv', 
            "aqtsenv", 
            "aquarius_locations/AquariusTimeSeries_Locations.csv",  
            ExtraArgs={'ACL': 
            'public-read'}
            )

        logger.info("Location List Updated")
        
    except Exception as e:
        logger.error(str(e))
        logger.error(traceback.format_exc())

if __name__ == "__main__":
    main()
                            
