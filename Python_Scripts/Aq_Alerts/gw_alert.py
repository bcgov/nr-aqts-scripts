########################################################################
# Created by C. Riddel, May 11, 2023
# Updated April 9, 2025, to include flatline check
# This script sends email alerts to Aquarius GW personnel when their 
# locations are low voltage, data gaps have occurred, or data has flatlined. 
########################################################################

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
from aq_api_client import aq_api_client
import logging
from logging.handlers import RotatingFileHandler
import traceback
import smtplib
from email.mime.text import MIMEText

aq_email = os.getenv('GMAIL_U')

#This is where the app password is stored - the password passed to the send mail fucntion below
app_password = os.getenv('G_TOKEN')

#Set up debugging info
logger = logging.getLogger("Rotating Log")
logger.setLevel(logging.DEBUG)
handler = RotatingFileHandler(root_path + r'AQ_Logs\log_alert_' + str(datetime.datetime.today().month).zfill(2) + '_' + str(datetime.datetime.today().year) + '.txt')
formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
handler.setFormatter(formatter)
logger.addHandler(handler)

try:
    
    #Read in list of contacts - check with PGOWN lead to ensure up-to-date
    df_users = pd.read_csv(root_path + r'Python_Scripts\Aq_Alerts\gw_contacts.csv')
    df_users['location'] = df_users['location'].astype(str).apply(lambda x: x.zfill(3))
    df_users['location'] = df_users['location'].apply(lambda x: "OW" + x)

    #Connect to Aquarius API client
    session = aq_api_client()
    session.connect()
    
    #Get list of locations to filter on Active, Telemetry
    response_loc = session.publish.get("/GetLocationDescriptionList")
    json_loc = response_loc.json()
    filtered_list = [
    dictionary for dictionary in json_loc['LocationDescriptions']
    if "GROUNDWATER" in dictionary['PrimaryFolder']
    ]
    df_loc = pd.DataFrame.from_dict(filtered_list)

    df_loc.Tags = df_loc.Tags.astype('str')
    
    #Filter dataframe to include only Active Telemetry locations
    df_loc = df_loc[(df_loc.Tags.str.contains("'Key': 'Telemetry'")) & (df_loc.Tags.str.contains("'Key': 'Active'"))]
    df_users = df_users[df_users['location'].isin(df_loc['Identifier'])]

    #Get list of time series to find those alert-worthy
    response_ts = session.publish.get("/GetTimeSeriesDescriptionList")
    json_ts = response_ts.json()
    
    df_ts = pd.DataFrame.from_dict(json_ts['TimeSeriesDescriptions'])
    
    #Filter only those locations which are in the Users List
    df_ts = df_ts[df_ts['LocationIdentifier'].isin(df_users['location'])]
    
    #Filter only those locations which have a SGWL.Working dataset
    df_sgwl_all = df_ts[df_ts['Identifier'].str.contains('SGWL.Working')]
    df_sgwl_all = df_sgwl_all[df_sgwl_all['Publish'] == True]
    
    #Get BVolt datasets
    df_bvolt = df_ts[df_ts['Identifier'].str.contains('Bvolt.Telemetry')]
    
    #Check for data gaps longer than 72 hours in SGWL.Working
    if len(df_sgwl_all) > 0:
        df_sgwl_all['CorrectedEndTime'] = pd.to_datetime(df_sgwl_all['CorrectedEndTime'])
        print("ONE")
        df_sgwl_all['CorrectedEndTime'] = df_sgwl_all['CorrectedEndTime'].apply(lambda x: x.astimezone(pytz.UTC))
        df_sgwl_all['latest'] = df_sgwl_all['CorrectedEndTime'].apply(lambda x: pd.Timestamp.utcnow() - x)
        df_sgwl = df_sgwl_all[df_sgwl_all['latest'] >= '72 hours'] 

    today_date = datetime.datetime.now().strftime('%Y-%m-%d')
    date_minus_7 = (datetime.datetime.now() - datetime.timedelta(days=7)).strftime('%Y-%m-%d')
    #Set up Outlook client for sending emails
    print("TWO")
    #ol = win32com.client.Dispatch('Outlook.Application')
    print("THREE")
    for i in df_users['email'].unique():
        send = False
        email_text = "*****This is an automated message from the BCGov AQUARIUS Notification System*****\n"
        email_text += "For period " + date_minus_7 + " to " + today_date + ":\n\n"
        df_sgwl_temp = df_sgwl[df_sgwl['LocationIdentifier'].isin(df_users['location'][df_users['email'] == i])]
        if len(df_sgwl_temp) > 0:
            send = True
            email_text += "The following locations have data gaps longer than 72 hours:\n"
            for j in df_sgwl_temp['LocationIdentifier'].unique():
                email_text += j + "\n"
            email_text += "\n"
        df_bvolt_temp = df_bvolt[df_bvolt['LocationIdentifier'].isin(df_users['location'][df_users['email'] == i])]
        if len(df_bvolt_temp) > 0:
            bvolt_list = []
            for k in df_bvolt_temp['UniqueId'].unique():
                response_bvolt = session.publish.get("/GetTimeSeriesCorrectedData?TimeSeriesUniqueId=" + k + "&QueryFrom=" + date_minus_7 + "&QueryTo=" + today_date)
                json_bvolt = response_bvolt.json()
                df_bvolt_ts = pd.DataFrame.from_dict(json_bvolt['Points'])
                if len(df_bvolt_ts) > 0:
                    df_bvolt_ts['Value'] = df_bvolt_ts['Value'].astype(str)
                    df_bvolt_ts['V_stripped'] = df_bvolt_ts['Value'].str.replace("{'Numeric': ", "").str.replace("}", "").astype(float)
                    
                    #Get BVolt values less than 12 V
                    df_bvolt_ts = df_bvolt_ts[df_bvolt_ts['V_stripped'] < 12]
                    if len(df_bvolt_ts) > 0:
                        bvolt_list.append(tuple([df_bvolt['LocationIdentifier'][df_bvolt['UniqueId'] == k].values[0], df_bvolt_ts['V_stripped'].min()]))
            if len(bvolt_list) > 0:
                send = True
                email_text += "The following locations have voltage less than 12 V:\n"
                for l in bvolt_list:
                    email_text += l[0] + " - lowest voltage reached in period: " + str(l[1]) + " V\n"
                email_text += "\n"
        #Check for flat-lined data
        df_sgwl_flat = df_sgwl_all[df_sgwl_all['LocationIdentifier'].isin(df_users['location'][df_users['email'] == i])]
        if len(df_sgwl_flat) > 0:
            df_flat_list = []
            for m in df_sgwl_flat['UniqueId'].unique():
                response_flat = session.publish.get("/GetTimeSeriesRawData?TimeSeriesUniqueId=" + m + "&QueryFrom=" + date_minus_7 + "&QueryTo=" + today_date)
                json_flat = response_flat.json()
                df_flat_ts = pd.DataFrame.from_dict(json_flat['Points'])
                if len(df_flat_ts) > 0:
                    df_flat_ts['Value'] = df_flat_ts['Value'].astype(str)
                    df_flat_ts['V_stripped'] = df_flat_ts['Value'].str.replace("{'Numeric': ", "").str.replace("}", "").str.replace(" ", "").astype(float)*100
                    df_flat_ts['Timestamp'] = pd.to_datetime(df_flat_ts['Timestamp'], utc=True)
                    df_flat_ts = df_flat_ts[['Timestamp', 'V_stripped']]
                    df_flat_ts = df_flat_ts.set_index('Timestamp')
                    df_flat_ts_count = df_flat_ts.rolling(window='96h', center=False).count().reset_index()
                    df_flat_ts_mm = df_flat_ts.rolling(window='96h', center=False).apply(lambda x: max(x) - min(x)).reset_index()  
                    df_flat_ts_mm = df_flat_ts_mm.rename(columns={'V_stripped': 'diff'})
                    df_flat_ts_count = df_flat_ts_count.rename(columns={'V_stripped' : 'count'})
                    df_flat_ts = pd.merge(df_flat_ts_mm, df_flat_ts_count, on='Timestamp')
                    df_flat_ts = df_flat_ts[df_flat_ts['count'] == 96]
                    #df_flat_ts = df_flat_ts[df_flat_ts['Timestamp'] >= df_flat_ts['Timestamp'].min() + datetime.timedelta(hours=72)]
                    df_flat_ts = df_flat_ts[df_flat_ts['diff'] < 0.3]
                    if len(df_flat_ts) > 0:
                        #logger.info(df_sgwl_flat['LocationIdentifier'][df_sgwl_flat['UniqueId'] == m].values[0])
                        #logger.info(df_flat_ts)
                        df_flat_list.append(df_sgwl_flat['LocationIdentifier'][df_sgwl_flat['UniqueId'] == m].values[0])
                    
            if len(df_flat_list) > 0:
                send = True
                email_text += "The following locations have groundwater level data with a difference of less than 3 mm for a minimum of 96 hours and *MAY* be flatlining:\n"
                for n in df_flat_list:
                    email_text += n + "\n"
        
        
        email_text += "******************************************"
        if send == True:

            subject = "Weekly BCGov AQUARIUS Groundwater Well Notification"
            body = email_text
            sender = aq_email
            recipients = i
            cc = os.getenv('GW_CC')

            def send_email(subject, body, sender, recipients, cc, password):
                msg = MIMEText(body)
                msg['Subject'] = subject
                msg['From'] = sender
                msg['To'] = recipients
                msg['CC'] = cc
                rcpt = cc.split(",") + recipients.split(",")
                with smtplib.SMTP_SSL('smtp.gmail.com', 465) as smtp_server:
                   smtp_server.login(sender, password)
                   smtp_server.sendmail(sender, rcpt, msg.as_string())

            send_email(subject, body, sender, recipients, cc, app_password)
            logger.info("email sent to " + str(i))
        else:
            logger.info("No email for " + str(i))
    session.disconnect()
    
except Exception as e:
    logger.error(str(e))
    logger.error(traceback.format_exc())
