#Created by C Riddel Jan 2026
#This script updates two EnMoDS Layers in ArcGIS Online

import pandas as pd
import numpy as np
import requests
import os
import sys
import datetime
import pytz
from dotenv import load_dotenv
from AGOL_Connect import overwrite_layer_export_allowed, update_layer_title

# local python functions
load_dotenv()
root_path = os.getenv('ROOT_PATH')
ff = root_path + r'Python_Scripts\Functions'

import logging
from logging.handlers import RotatingFileHandler
import traceback


def main():
    #Set up debugging info
    logger = logging.getLogger("Rotating Log")
    logger.setLevel(logging.DEBUG)
    handler = RotatingFileHandler(root_path + r'AQ_Logs\log_agol_enmods_' + str(datetime.datetime.today().month).zfill(2) + '_' + str(datetime.datetime.today().year) + '.txt')
    formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
    handler.setFormatter(formatter)
    logger.addHandler(handler)
    
    try:
        
        #Download files from BC Box, small edits, save as CSV locally
        
        df_loc = pd.read_csv("https://coms.api.gov.bc.ca/api/v1/object/e4e1829d-c1a1-4932-b275-de6e423a6d71")
        dataurl_loc = root_path + r'Data\Temp\EnMoDS_Loc.csv'
        df_loc.to_csv(dataurl_loc, index=False)
        
        df_group = pd.read_csv("https://coms.api.gov.bc.ca/api/v1/object/c13886b1-3050-4d56-b8d8-a068feb172a8")
        df_group = df_group.rename(columns={"LOCATION_LATITUDE":"LATITUDE", "LOCATION_LONGITUDE":"LONGITUDE"})
        df_group.GROUP_NAME = df_group.GROUP_NAME.astype(str) 
        dataurl_group = root_path + r'Data\Temp\EnMoDS_Groups.csv'
        df_group.to_csv(dataurl_group, index=False)
        
        #Overwrite existing AGOL Layers
        overwrite_layer_export_allowed('5004b37d9e2a4e91bfeb5035cd5546d1', dataurl_loc)
        overwrite_layer_export_allowed('2e97b81101ba4624bd16e132c97384dc', dataurl_group)
        
        #update_layer_title('5004b37d9e2a4e91bfeb5035cd5546d1', 'Environmental Monitoring Locations from the BC Environmental Monitoring Data System')
        #update_layer_title('2e97b81101ba4624bd16e132c97384dc', 'Environmental Monitoring Location Groups from the BC Environmental Monitoring Data System')
  
        
        logger.info("Layers Updated")
        
    except Exception as e:
        logger.error(str(e))
        logger.error(traceback.format_exc())
 
if __name__ == "__main__":
    main()