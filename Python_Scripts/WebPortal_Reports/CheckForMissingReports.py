##############################################################################################
# Created by C. Riddel, April 9, 2024

# This script checks for Automated Snow Weather Station Graph reports and 
# Groundwater Level Statistics Chart reports which have failed within the Aquatic Informatics
# Recurring Reports tool. The tool does not work properly and 1-2 reports commonly
# fail each morning.
# This script is Step 1 of 2: Determine if there are any failed reports and rerun them.
# This script also checks for new stations and adds them to the Recurring Reports list.  
#############################################################################################

import pandas as pd
import win32com.client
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
from aq_api_client_admin import aq_api_client
import logging
from logging.handlers import RotatingFileHandler
import traceback
import json
import smtplib
from email.mime.text import MIMEText

#Set up debugging info
logger = logging.getLogger("Rotating Log")
logger.setLevel(logging.DEBUG)
handler = RotatingFileHandler(root_path + r'AQ_Logs\log_failedreports_' + str(datetime.datetime.today().month).zfill(2) + '_' + str(datetime.datetime.today().year) + '.txt')
formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
handler.setFormatter(formatter)
logger.addHandler(handler)


try:
    
    #Connect to API session
    session = aq_api_client()
    session.connect()

    today = datetime.datetime.today().strftime('%Y-%m-%d')

    #Get list of reports created this calendar day (in UTC)
    response_rep = session.publish.get("/GetReportList?CreatedFrom=" + today)
    json_rep = response_rep.json()

    filtered_list = [
        dictionary for dictionary in json_rep['Reports']
        if dictionary['IsTransient'] == False
    ]
    df_rep = pd.DataFrame.from_dict(filtered_list)
    
    #Only want those reports created by the system (Recurring Reports)
    df_rep = df_rep[df_rep['UserName'] == 'system'] 
    df_rep['SourceTimeSeriesUniqueIds'] = df_rep['SourceTimeSeriesUniqueIds'].apply(lambda x: x[0])

    #Get list of PGOWN and ASWS locations
    response_loc = session.publish.get("/GetLocationDescriptionList")
    json_loc = response_loc.json()
    filtered_list_loc = [
        dictionary for dictionary in json_loc['LocationDescriptions']
        if (dictionary['PrimaryFolder'] == "Locations.GROUNDWATER.Active Wells") or (dictionary['PrimaryFolder'] == "Locations.SNOW.Snow Weather Stations") 
    ]
    df_loc = pd.DataFrame.from_dict(filtered_list_loc)
    df_loc = df_loc[df_loc.Publish == True]
    df_loc.Tags = df_loc.Tags.astype('str')
    df_loc = df_loc[((df_loc['Tags'].str.contains("'Key': 'Active'")) & (df_loc['PrimaryFolder'] == "Locations.SNOW.Snow Weather Stations")) | (df_loc['PrimaryFolder'] == "Locations.GROUNDWATER.Active Wells")]

    #Get time-series list (filter to include SGWL.Working and SW.Daily)
    response_ts = session.publish.get("/GetTimeSeriesDescriptionList")
    json_ts = response_ts.json()

    filtered_list_ts = [
        dictionary for dictionary in json_ts['TimeSeriesDescriptions']
    ]
    df_ts = pd.DataFrame.from_dict(filtered_list_ts)
    df_ts = df_ts[(df_ts['Identifier'].str.contains('SGWL.Working@')) | (df_ts['Identifier'].str.contains('SW.Daily@'))]
    df_ts = df_ts[df_ts['LocationIdentifier'].isin(df_loc['Identifier'])]


    #df_missing is the dataframe of missing reports - either newly added to Aquarius or the report failed last night/this morning.
    df_missing = df_ts[~df_ts['UniqueId'].isin(df_rep['SourceTimeSeriesUniqueIds'])]
    
    #If there are any missing 
    if len(df_missing) > 0:
        for i in df_missing['LocationIdentifier'].unique():
            unique_id = df_missing['UniqueId'][df_missing['LocationIdentifier'] == i].values[0]
            
            #PGOWN locations
            if i.startswith("OW"):
                date_tomorrow = (datetime.datetime.today() + datetime.timedelta(days=1)).strftime('%Y-%m-%d') + "T13:40:00Z"
                JSON_Script = {"ReportUniqueId":"88e0e4dd5c4341b19d92c6fd27168fd5",
                                    "ReportName":"Groundwater Level Statistics Chart",
                                    "RequestedTimeRange":{"Type":"MostRecent",
                                          "Unit":"Days",
                                          "Value":"1"},
                                    "Parameters":{"ReportTitle":
                                          {"Name":"ReportTitle",
                                           "Value":"Groundwater." + i + ".Groundwater Level Statistics Chart"},
                                          "Description":{"Name":"Description","Value":""},
                                                  "Comment":{"Name":"Comment","Value":""}},
                                    "UtcOffset":"PT0S","RequestingUserLocale":"en",
                                    "IsTransient":False,
                                    "OutputType":"PDF",
                                    "TimeSeriesInputs":[{"Name":"GroundwaterLevelTimeSeries",
                                                         "UniqueId": unique_id}],
                                    "Tags":[]}

                
            else :
                #Snow locations (not super robust - should improve upon this)
                date_tomorrow = (datetime.datetime.today() + datetime.timedelta(days=1)).strftime('%Y-%m-%d') + "T08:40:00Z"
                JSON_Script = {"ReportUniqueId":"32bcf80758154de580bd071b903a7507",
                                "ReportName":"Automated Snow Weather Station Graph",
                                "RequestedTimeRange":{"Type":"MostRecent",
                                  "Unit":"Days",
                                  "Value":"1"},
                                "Parameters":{"ReportTitle":
                                              {"Name":"ReportTitle",
                                               "Value":"Snow." + i + ".Automated Snow Weather Station Graph"},
                                              "Description":{"Name":"Description","Value":""},
                                              "Comment":{"Name":"Comment","Value":""}},
                                "UtcOffset":"PT0S","RequestingUserLocale":"en",
                                "IsTransient":False,
                                "OutputType":"PDF",
                                "TimeSeriesInputs":[{"Name":"DailySnowWaterEquivalentTimeSeries",
                                                     "UniqueId": unique_id}],
                                "Tags":[]}
            JSON_to_send = {}
            JSON_to_send['JsonTemplate'] = json.dumps(JSON_Script)
            JSON_to_send['NextGenerationDate'] = date_tomorrow
            JSON_to_send['RecurrencePeriod'] = "P1D"
            session.provisioning.post("/recurringreports/", json=JSON_to_send)
            logger.info(i + " was missing from RR and added.") 
    else:
        logger.info("No reports missing today. Yay!") 
        session.disconnect()
    
except Exception as e:
    logger.error(str(e))
    logger.error(traceback.format_exc())
