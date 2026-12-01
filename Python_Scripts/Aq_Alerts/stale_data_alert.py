########################################################################
# Created by C. Riddel, July 9, 2025
# Sends an email with active telemetry which are not transmitting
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
    #print(resp.json()['ExtendedAttributes'])
    return apiresp.json()['Latitude'], apiresp.json()['Longitude'], apiresp.json()['Elevation'], apiresp.json()['LocationType'], data_source, status, resp, contact

def send_email(subject, body, sender, recipients, password):
    msg = MIMEText(body)
    msg['Subject'] = subject
    msg['From'] = sender
    msg['To'] = recipients
    #msg['CC'] = cc
    rcpt = recipients.split(",")
    with smtplib.SMTP_SSL('smtp.gmail.com', 465) as smtp_server:
       smtp_server.login(sender, password)
       smtp_server.sendmail(sender, rcpt, msg.as_string())

def main():
    aq_email = os.getenv('GMAIL_U')

    #This is where the app password is stored - the password passed to the send mail fucntion below
    app_password = os.getenv('G_TOKEN', '')

    #Set up debugging info
    logger = logging.getLogger("Rotating Log")
    logger.setLevel(logging.DEBUG)
    handler = RotatingFileHandler(root_path + r'AQ_Logs\stale_alert_' + str(datetime.datetime.today().month).zfill(2) + '_' + str(datetime.datetime.today().year) + '.txt')
    formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
    handler.setFormatter(formatter)
    logger.addHandler(handler)

    try:

        #Connect to Aquarius API client
        logger.info("Started")
        session = aq_api_client()
        session.connect()
        
        #Get list of locations to filter on Active, Telemetry
        response_loc = session.publish.get("/GetLocationDescriptionList")
        json_loc = response_loc.json()
        filtered_list = [
        dictionary for dictionary in json_loc['LocationDescriptions']
        ]
        df_loc = pd.DataFrame.from_dict(filtered_list)

        df_loc.Tags = df_loc.Tags.astype('str')
        
        #Filter dataframe to include only Active Telemetry locations
        df_loc = df_loc[(df_loc.Tags.str.contains("'Key': 'Telemetry'")) & (df_loc.Tags.str.contains("'Key': 'Active'"))]
        df_loc = df_loc[df_loc['Publish'] == True]

        df_loc['info'] = df_loc['Identifier'].apply(lambda x: get_info(x, session))
        df_loc[['Latitude', 'Longitude', 'Elevation', 'LocationType', 'DataSource', 'Status', 'OperatedBy', 'Contact']] = pd.DataFrame(df_loc['info'].tolist(), index=df_loc.index)
        df_loc = df_loc.drop(columns='info')
        df_loc_active = df_loc[df_loc['Status'] == 'Active']
        df_loc_active_telem = df_loc_active[(df_loc_active['DataSource'] == 'Telemetry') | (df_loc_active['DataSource'] == 'Cellular')]
        
        response_ts = session.publish.get("/GetTimeSeriesDescriptionList")
        json_ts = response_ts.json()
        df_ts_all = pd.DataFrame.from_dict(json_ts['TimeSeriesDescriptions'])
        df_ts_telem = df_ts_all[(df_ts_all['Label'] == 'Telemetry') | (df_ts_all['Label'] == 'Telemetry2') | (df_ts_all['Label'] == 'FTP')]
        df_ts_telem = df_ts_telem[df_ts_telem['LocationIdentifier'].isin(df_loc_active_telem['Identifier'])]
        df_ts_telem = pd.merge(df_ts_telem, df_loc_active_telem[['Identifier', 'OperatedBy']], left_on='LocationIdentifier', right_on='Identifier', how='left', suffixes=('', '_loc'))
        df_ts_telem = df_ts_telem[~((df_ts_telem['OperatedBy'] == "BC Hydro") & (df_ts_telem['Label'] == "Telemetry"))]
        df_ts_telem = df_ts_telem[~df_ts_telem['Parameter'].isin(['VS', 'YF', 'YR', 'Bvolt', 'YB'])]
        df_ts_telem['CorrectedEndTime'] = pd.to_datetime(df_ts_telem['CorrectedEndTime'], utc=True)
        date_min = (pd.Timestamp.now() - datetime.timedelta(90)).replace(tzinfo=datetime.timezone.utc)
        date_max = (pd.Timestamp.now() - datetime.timedelta(2)).replace(tzinfo=datetime.timezone.utc)
        
        df_ts_telem = df_ts_telem.rename(columns={'Identifier': 'TSIdentifier'})
        df_ts_telem = pd.merge(df_ts_telem[['LocationIdentifier', 'TSIdentifier', 'Parameter', 'Label', 'CorrectedEndTime']], df_loc_active_telem[['Identifier', 'DataSource', 'Status', 'OperatedBy', 'Contact', 'PrimaryFolder']], left_on='LocationIdentifier', right_on='Identifier')
        
        
        df_network = df_ts_telem[(df_ts_telem['OperatedBy'] == 'Provincial Hydrometric Program') | (df_ts_telem['OperatedBy'] == 'PGOWN') | ((df_ts_telem['OperatedBy'] == 'BC Env') & (df_ts_telem['PrimaryFolder'] == 'Locations.SNOW.Snow Weather Stations'))]
        #date_min_network = (pd.Timestamp.now() - datetime.timedelta(90)).replace(tzinfo=datetime.timezone.utc)
        date_max_network = (pd.Timestamp.now() - datetime.timedelta(1)).replace(tzinfo=datetime.timezone.utc)
        
        df_ts_stale_network = df_network[(df_network['CorrectedEndTime'] < date_max_network)]
        df_ts_stale_network = df_ts_stale_network.sort_values(by=["LocationIdentifier", "CorrectedEndTime"])
        
        
        df_ts_stale = df_ts_telem[(df_ts_telem['CorrectedEndTime'] >= date_min) & (df_ts_telem['CorrectedEndTime'] < date_max)]
        df_ts_stale = df_ts_stale[~df_ts_stale['LocationIdentifier'].isin(df_ts_stale_network['LocationIdentifier'])]
        #df_ts_stale = df_ts_stale.rename(columns={'Identifier': 'TSIdentifier'})
        #df_ts_stale = pd.merge(df_ts_stale[['LocationIdentifier', 'TSIdentifier', 'Parameter', 'Label', 'CorrectedEndTime']], df_loc_active_telem[['Identifier', 'DataSource', 'Status', 'OperatedBy', 'Contact']], left_on='LocationIdentifier', right_on='Identifier')
        df_ts_stale = df_ts_stale.sort_values(by=["LocationIdentifier", "CorrectedEndTime"])
        
        email_text = "Stale Data Alert \n\n"
        
        if len(df_ts_stale) > 0:
            for index, row in df_ts_stale.iterrows():
                email_text = email_text + row['TSIdentifier'] + " - Last appended " + str(row['CorrectedEndTime']) + " - " + row['OperatedBy']
                email_text += "\n\n"
        
        if len(df_ts_stale_network) > 0:
            for index, row in df_ts_stale_network.iterrows():
                email_text = email_text + row['TSIdentifier'] + " - Last appended " + str(row['CorrectedEndTime']) + " - " + row['OperatedBy']
                email_text += "\n\n"
        
        
        if len(df_ts_stale) == 0 & len(df_ts_stale_network) == 0:
           email_text += "No stale data wahooooooo!" 


        subject = "Daily BCGov AQUARIUS Stale Data Alert"
        body = email_text
        sender = aq_email
        recipients = os.getenv("AQ_REC_STALE")

        send_email(subject, body, sender, recipients, app_password)
        logger.info("Email Sent.")
        session.disconnect()
        
    except Exception as e:
        logger.error(str(e))
        logger.error(traceback.format_exc())
        
if __name__ == "__main__":
    main()
