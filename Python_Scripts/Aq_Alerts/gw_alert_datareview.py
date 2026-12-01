########################################################################
# Created by C. Riddel, December 2, 2025
# Check for In Review data 
########################################################################

import pandas as pd
import win32com.client
import requests
import os
import sys
import datetime
from dateutil.relativedelta import relativedelta
import pytz
from dotenv import load_dotenv
# local python functions
load_dotenv()
root_path = os.getenv('ROOT_PATH')
ff = root_path + r'\Python_Scripts\Functions'

if ff not in sys.path:
    sys.path.insert(0, ff)
from aq_api_client import aq_api_client
import logging
from logging.handlers import RotatingFileHandler
import traceback
import smtplib
from email.mime.text import MIMEText


def main():

    aq_email = os.getenv('GMAIL_U')

    #This is where the app password is stored - the password passed to the send mail fucntion below
    app_password = os.getenv('G_TOKEN')

    #Set up debugging info
    logger = logging.getLogger("Rotating Log")
    logger.setLevel(logging.DEBUG)
    handler = RotatingFileHandler(root_path + r'\AQ_Logs\log_datarev_alert_' + str(datetime.datetime.today().month).zfill(2) + '_' + str(datetime.datetime.today().year) + '.txt')
    formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
    handler.setFormatter(formatter)
    logger.addHandler(handler)

    try:

        #Connect to Aquarius API client
        session = aq_api_client()
        session.connect()

        #Get list of time series to find those alert-worthy
        response_ts = session.publish.get("/GetTimeSeriesDescriptionList")
        json_ts = response_ts.json()
        df_ts = pd.DataFrame.from_dict(json_ts['TimeSeriesDescriptions'])
        
        df_regions = pd.read_csv(root_path + r'\Python_Scripts\Aq_Alerts\pgown_regions.csv')
        df_regions['Obs Well #'] = df_regions['Obs Well #'].astype(str).apply(lambda x: x.zfill(3))
        df_regions['Obs Well #'] = df_regions['Obs Well #'].apply(lambda x: "OW" + x)
        
        #Filter and Merge with Regions
        df_rev = df_ts[df_ts['Identifier'].str.contains('SGWL.Working')]
        df_rev = df_rev[df_rev['LocationIdentifier'].str.startswith('OW')]
        df_rev = pd.merge(df_rev, df_regions, left_on='LocationIdentifier', right_on='Obs Well #', how='left')
        df_rev = df_rev.sort_values(by=["Region", "LocationIdentifier"])
        
        today_date = datetime.datetime.now().strftime('%Y-%m-%d')
        date_minus_7 = (datetime.datetime.now() - relativedelta(months=7)).strftime('%Y-%m-%d')
        date_minus_1yr = (datetime.datetime.now() - relativedelta(years=1)).strftime('%Y-%m-%d')
        
        response_loc = session.publish.get("/GetLocationDescriptionList")
        json_loc = response_loc.json()
        df_loc = pd.DataFrame.from_dict(json_loc['LocationDescriptions'])
        df_loc = df_loc[df_loc['PrimaryFolder'] == 'Locations.GROUNDWATER.Active Wells']
        
        df_rev = df_rev[df_rev['LocationIdentifier'].isin(df_loc['Identifier'])]
        
        df_rev_to_send_ir = pd.DataFrame(columns=['Well', 'StartDate', 'EndDate', 'Region'])
        
        for index, row in df_rev.iterrows():
            print(row['LocationIdentifier'])
            response_rev = session.publish.get("/GetTimeSeriesData?TimeSeriesUniqueIds=" + row['UniqueId'] + "&QueryFrom=" + date_minus_1yr + "&QueryTo=" + today_date)
            json_rev = response_rev.json()
            #print(json_rev)
            df_rev_temp = pd.DataFrame.from_dict(json_rev['Points'])
            if len(df_rev_temp) > 0:
                df_rev_temp['Timestamp'] = pd.to_datetime(df_rev_temp['Timestamp'])
                df_rev_temp_ir = df_rev_temp[df_rev_temp['ApprovalLevel1'] == 900]
                if len(df_rev_temp_ir) > 0:
                    group_samples = (df_rev_temp_ir["Timestamp"] > (df_rev_temp_ir["Timestamp"].shift() + datetime.timedelta(hours=48))).cumsum()
                    grouped = df_rev_temp_ir["Timestamp"].groupby(group_samples)
                    group_list = [g for k,g in grouped]
                    for p in group_list:
                        len_df_ir = len(df_rev_to_send_ir)
                        df_rev_to_send_ir.loc[len_df_ir] = [row["LocationIdentifier"], p.min().date(), p.max().date(), row["Region"]]

        email_text ='Wells with In Review Data:' + "\n"
        if len(df_rev_to_send_ir) > 0:
            for index, row in df_rev_to_send_ir.iterrows():
                email_text += str(row["Well"]) + ": " + str(row["StartDate"]) + " - " + str(row["EndDate"]) + " - " + str(row["Region"]) + "\n"
        else:
            email_text += 'None\n'
            
        #Set up Outlook client for sending emails
        subject = "BCGov AQUARIUS Groundwater Well Notification - Wells in Review"
        body = email_text
        sender = aq_email
        recipients = os.getenv('GW_IR')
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
        session.disconnect()
    
    except Exception as e:
        logger.error(str(e))
        logger.error(traceback.format_exc())

if __name__ == "__main__":
    main()