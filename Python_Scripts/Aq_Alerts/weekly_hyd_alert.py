########################################################################
# Created by C. Riddel, May 27, 2024

# This script sends email alerts to Aquarius Hyd personnel when BVolt
# is less than 12 V.
########################################################################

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
handler = RotatingFileHandler(root_path + r'AQ_Logs\log_alert_hyd_weekly_' + str(datetime.datetime.today().month).zfill(2) + '_' + str(datetime.datetime.today().year) + '.txt')
formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
handler.setFormatter(formatter)
logger.addHandler(handler)

try:
    session = aq_api_client()
    session.connect()
    
    #Gmail Login Info
    aq_email = os.getenv('GMAIL_U')

    #This is where the app password is stored - the password passed to the send mail function below
    app_password = os.getenv('G_TOKEN')
    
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

    df_ts = pd.DataFrame.from_dict(json_ts['TimeSeriesDescriptions'])
    #df_ts = df_ts[df_ts['LocationIdentifier'].isin(df_users['location'])]

    df_stage = df_ts[df_ts['Identifier'].str.contains('Stage.Working@')]
    df_stage = df_stage[df_stage['Publish'] == True]
    df_stage = df_stage[df_stage['LocationIdentifier'].isin(df_loc['Identifier'])]
    df_stage = df_stage[~df_stage['CorrectedEndTime'].isna()]
    
    df_bvolt = df_ts[df_ts['Identifier'].str.contains('Bvolt.Telemetry')]
    df_bvolt = df_bvolt[df_bvolt['LocationIdentifier'].isin(df_loc['Identifier'])]

    if len(df_stage) > 0:
        
        df_stage['CorrectedEndTime'] = pd.to_datetime(df_stage['CorrectedEndTime'])
        df_stage['CorrectedEndTime'] = df_stage['CorrectedEndTime'].apply(lambda x: x.astimezone(pytz.UTC))
        df_stage['latest'] = df_stage['CorrectedEndTime'].apply(lambda x: pd.Timestamp.utcnow() - x)
        #df_stage.to_csv("test_df.csv")
        df_stage_gaps = df_stage[df_stage['latest'] >= '72 hours'] 
        logger.info(df_stage_gaps)
        
    today_date = datetime.datetime.now().strftime('%Y-%m-%d')
    date_minus_7 = (datetime.datetime.now() - datetime.timedelta(days=7)).strftime('%Y-%m-%d')

    send = False
    email_text = "*****This is an automated message from the BCGov AQUARIUS Alert System*****\n"
    email_text += "For period " + date_minus_7 + " to " + today_date + ":\n\n"
    if len(df_stage_gaps) > 0:
        send = True
        email_text += "The following locations have data gaps longer than 72 hours:\n"
        for j in df_stage_gaps['LocationIdentifier'].unique():
            email_text += j + "\n"
        email_text += "\n"
    bvolt_list = []
    for k in df_bvolt['UniqueId'].unique():
        response_bvolt = session.publish.get("/GetTimeSeriesCorrectedData?TimeSeriesUniqueId=" + k + "&QueryFrom=" + date_minus_7 + "&QueryTo=" + today_date)
        json_bvolt = response_bvolt.json()
        df_bvolt_ts = pd.DataFrame.from_dict(json_bvolt['Points'])
        if len(df_bvolt_ts) > 0:
            #print(df_bvolt_ts)
            df_bvolt_ts['Value'] = df_bvolt_ts['Value'].astype(str)
            df_bvolt_ts['V_stripped'] = df_bvolt_ts['Value'].str.replace("{'Numeric': ", "").str.replace("}", "").astype(float)
            df_bvolt_ts = df_bvolt_ts[df_bvolt_ts['V_stripped'] < 12]
            if len(df_bvolt_ts) > 0:
                bvolt_list.append(tuple([df_bvolt['LocationIdentifier'][df_bvolt['UniqueId'] == k].values[0], df_bvolt_ts['V_stripped'].min()]))
    if len(bvolt_list) > 0:
        send = True
        email_text += "The following locations have voltage less than 12 V:\n"
        for l in bvolt_list:
            email_text += l[0] + " - lowest voltage reached in period: " + str(l[1]) + " V\n"
        email_text += "\n"
    email_text += "******************************************"
    if send == True:
            subject = "Weekly BCGov AQUARIUS Hydrometrics Notification"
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
