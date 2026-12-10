import pandas as pd
import numpy as np
import requests
import os
import sys
from dotenv import load_dotenv
load_dotenv()
root_path = os.getenv('ROOT_PATH')
import datetime
import geopandas
import warnings
warnings.filterwarnings("ignore")
import subprocess
import logging
from logging.handlers import RotatingFileHandler
import traceback
import boto3 
from botocore.exceptions import ClientError
from botocore.config import Config
import wget

def main():

    #Set up debugging info
    logger = logging.getLogger("Rotating Log")
    logger.setLevel(logging.DEBUG)
    handler = RotatingFileHandler(root_path + r'AQ_Logs\enmods_geo_' + str(datetime.datetime.today().month).zfill(2) + '_' + str(datetime.datetime.today().year) + '.txt')
    formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
    handler.setFormatter(formatter)
    logger.addHandler(handler)

    try:
        os.environ['GDAL_DATA'] = r"C:\Users\criddel\AppData\Local\anaconda3\envs\geo\Library\share\gdal"
        file_id = "https://coms.api.gov.bc.ca/api/v1/object/cf9aa27e-e5fa-48a6-b4c8-30146e1fc95e"
        
        file_path = root_path + r'Data\Temp\sampling_locations.gpkg'
        
        print(file_path)
        wget.download(file_id, file_path)
        
        gdf_sl = geopandas.read_file(file_path)
        
        print(gdf_sl)
        
        gdf_sl.CLOSED_DATE = (pd.to_datetime(gdf_sl.CLOSED_DATE, errors='coerce')).dt.date
        gdf_sl.LATEST_FIELD_VISIT = (pd.to_datetime(gdf_sl.LATEST_FIELD_VISIT, errors='coerce')).dt.date
        gdf_sl.ESTABLISHED_DATE = (pd.to_datetime(gdf_sl.ESTABLISHED_DATE, errors='coerce')).dt.date
        
        gdf_sl['ESTABLISHED_DATE'] = gdf_sl['ESTABLISHED_DATE'].fillna(np.nan)
        gdf_sl['CLOSED_DATE'] = gdf_sl['CLOSED_DATE'].fillna(np.nan)
        gdf_sl['LATEST_FIELD_VISIT'] = gdf_sl['LATEST_FIELD_VISIT'].fillna(np.nan)
        
        gdf_sl.to_file(root_path + r'Data\Temp\sampling_locations.gpkg')
        
        s3_conf = {
          'config': Config(
            request_checksum_calculation="when_required",
            response_checksum_validation="when_required"
          )       
        }
        #boto3.set_stream_logger('boto3.resources', logger.info)
        s3 = boto3.client(
        service_name = 's3',
        aws_access_key_id=os.getenv('BCBOX_KEY_ENMODS'),
        aws_secret_access_key=os.getenv('BCBOX_SECRET_KEY_ENMODS'),
        endpoint_url=os.getenv('BCBOX_ENDPOINT'),
        config=s3_conf['config']
            )
        
        s3.upload_file(
            root_path + r'Data\Temp\sampling_locations.gpkg', 
            "enmods",
            "Data_Catalogue/sampling_locations.gpkg",
            ExtraArgs={'ACL':
            'public-read'}
            )
        
        os.remove(root_path + r'Data\Temp\sampling_locations.gpkg')
        logger.info("Location List Updated")
        
    except Exception as e:
        logger.error(str(e))
        logger.error(traceback.format_exc())
        

if __name__ == "__main__":
    main()