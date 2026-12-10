########################################################################
# Created by C. Riddel, May 06, 2024

# This script sends email alerts to Aquarius Hyd personnel when Stage data
# fluctuates more than 1 m in a day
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

#Set up debugging info
logger = logging.getLogger("Rotating Log")
logger.setLevel(logging.DEBUG)
handler = RotatingFileHandler(root_path + r'AQ_Logs\log_alert_hyd_' + str(datetime.datetime.today().month).zfill(2) + '_' + str(datetime.datetime.today().year) + '.txt')
formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
handler.setFormatter(formatter)
logger.addHandler(handler)


try:
    #Gmail Login Info
    aq_email = os.getenv('GMAIL_U')

    #This is where the app password is stored - the password passed to the send mail function below
    app_password = os.getenv('G_TOKEN')
    
    session = aq_api_client()
    session.connect()
    response_ts = session.publish.get("/GetTimeSeriesDescriptionList")
    json_ts = response_ts.json()
    response_loc = session.publish.get("/GetLocationDescriptionList")
    json_loc = response_loc.json()
    filtered_list = [
        dictionary for dictionary in json_loc['LocationDescriptions']
        if "HYDROMETRIC" in dictionary['PrimaryFolder']
    ]
    df_loc = pd.DataFrame.from_dict(filtered_list)

    df_loc.Tags = df_loc.Tags.astype('str')
    df_loc = df_loc[(df_loc.Tags.str.contains("'Key': 'Telemetry'")) & (df_loc.Tags.str.contains("'Key': 'Active'")) & (df_loc.Tags.str.contains("'Key': 'Provincial Hydrometric Network'"))]
    
    #logger.info(df_loc)

    df_ts = pd.DataFrame.from_dict(json_ts['TimeSeriesDescriptions'])

    df_stage = df_ts[df_ts['Identifier'].str.contains('Stage.Working')]
    df_stage = df_stage[df_stage['Publish'] == True]
    df_stage = df_stage[df_stage['LocationIdentifier'].isin(df_loc['Identifier'])]

    date_now_utc = datetime.datetime.now(datetime.UTC).strftime('%Y-%m-%d %H:%M:%S')
    date_minus_one = (datetime.datetime.now(datetime.UTC) - datetime.timedelta(days=1)).strftime('%Y-%m-%d %H:%M:%S')

    date_now_utc = datetime.datetime.now(datetime.UTC).strftime('%Y-%m-%d %H:%M:%S')
    date_minus_one = (datetime.datetime.now(datetime.UTC) - datetime.timedelta(days=1)).strftime('%Y-%m-%d %H:%M:%S')

    ol = win32com.client.Dispatch('Outlook.Application')
    send = False
    email_text = "*****This is an automated message from the BCGov AQUARIUS Alert System*****\n"
    email_text += "For the last 24 hours:\n\n"

    if len(df_stage) > 0:
        stage_list = []
        for k in df_stage['UniqueId'].unique():
            response_stage = session.publish.get("/GetTimeSeriesCorrectedData?TimeSeriesUniqueId=" + k + "&QueryFrom=" + date_minus_one + "&QueryTo=" + date_now_utc)
            json_stage = response_stage.json()
            df_stage_ts = pd.DataFrame.from_dict(json_stage['Points'])
            if len(df_stage_ts) > 0:
                df_stage_ts['Value'] = df_stage_ts['Value'].astype(str)
                df_stage_ts['Value'] = df_stage_ts['Value'].str.replace("{'Numeric': ", "").str.replace("}", "").astype(float)
                stage_min = df_stage_ts['Value'].min()
                stage_max = df_stage_ts['Value'].max()
                
                stage_diff = stage_max - stage_min
                logger.info(stage_diff)
                
                
                if stage_diff >= 1:
                    stage_list.append(tuple([df_stage['LocationIdentifier'][df_stage['UniqueId'] == k].values[0], stage_diff]))
        if len(stage_list) > 0:
            logger.info(df_stage_ts)
            send = True
            email_text += "The following locations have stage variance equal to or more than 1 m:\n"
            for l in stage_list:
                email_text += l[0] + " - difference between min and max stage: " + str(l[1]) + " m\n"
            email_text += "\n"
    email_text += "******************************************"
    if send == True:
            subject = "Daily BCGov AQUARIUS Hydrometrics Notification"
            body = email_text
            sender = aq_email
            recipients = os.getenv('HYDRO_REC')
            cc = os.getenv('HYDRO_CC')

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
    else:
        logger.info("No emails to send.")
    session.disconnect()
     
except Exception as e:
    logger.error(str(e))
    logger.error(traceback.format_exc())
