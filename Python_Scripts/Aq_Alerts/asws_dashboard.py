#!/usr/bin/env python
# coding: utf-8

# # ASWS Dashboard Development Notebook
# 
# 1) connect to the server
# 2) get a list of asws that belong to the bc gov
# 3) make a dataframe out of all these stations that includes their location identifier and name
# 4) loop through each station and request each parameter, building a dataframe for each station. derive required variables (min/max etc). Also store pc pipe height, snow depth offset
# 5) run a series of checks on data that highlight parameters that require further investigation
# 6) plot all findings in alphabetical order

import pandas as pd
import numpy as np
import os
import time
import sys
import requests
import datetime
from matplotlib import pyplot as plt
from matplotlib.patches import Rectangle
import json
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.mime.application import MIMEApplication
from dotenv import load_dotenv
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
sys.path.append('../')




# ## Loop through each station and request each parameter

def get_param(name, params, session, pstore):
    '''
    gets a raw parameter from the API, if it exists 

    Inputs 
    name e.g. "TA.Working@1A101P"

    Returns 
    None
    '''
    ts_now = pd.Timestamp.utcnow().floor("1h")
    lastweek = (ts_now - pd.Timedelta(days=7)).strftime("%Y-%m-%d %H:%M")
    now = ts_now.strftime("%Y-%m-%d %H:%M")
    local_now = pd.Timestamp.now().floor("1h").strftime("%Y-%m-%d-%H%M")
    
    if name in params:
        param = session.publish.get(f"/GetTimeSeriesRawData?TimeSeriesUniqueId={params[name]}&QueryFrom={lastweek}&QueryTo={now}").json()
        timestamp = [param["Points"][i]["Timestamp"] for i in range(len(param["Points"])) if "Numeric" in param["Points"][i]["Value"]]
        value = [param["Points"][i]["Value"]["Numeric"] for i in range(len(param["Points"])) if "Numeric" in param["Points"][i]["Value"]]
        pstore.append(pd.DataFrame({param["Parameter"]:value}, index=pd.to_datetime(timestamp, utc=True)))

    return pstore


def get_pc_height(identifier, ts_json):
    """
    extracts pc height from ts_json
    """
    pc_thres = [tsd["Thresholds"] for tsd in ts_json["TimeSeriesDescriptions"] if tsd["Identifier"] == f'PC.Working@{identifier}']
    try:
        pc_height = [thres for thres in pc_thres[0] if thres["Name"] == "PC height"][0]
    except:
        return -1
        #raise ValueError("No threshold 'PC Height' defined")

    return pc_height["Periods"][-1]["ReferenceValue"]


# ## Flag Parameters with Suspected Errors
# put these functions in their own library once sufficiently complete


def flag_complete(var, threshold=95):
    """Returns True if completeness is below threshold (%)"""
    completeness = (len(var) - var.isna().sum()) / len(var) * 100
    return completeness < threshold

def flag_transmission(var, threshold="1D"):
    """Returns True if last transmission is older than threshold"""
    ts_now = pd.Timestamp.utcnow().floor("1h")
    if len(var) == 0:
        return True
    return ts_now - var.index[-1] > pd.Timedelta(threshold)


def flag_ta(ta):
    return False

def flag_rh(rh):
    return False

def flag_pa(pa):
    return False

def flag_pc(pc):
    return False

def flag_ta(ta):
    return False

def flag_sd(sd):
    """Flag if any snow depth data are < 0"""
    return (sd < 0).any()

def flag_sw(sw):
    return False

def flag_vb(bvolt):
    """Flag if battery voltage is out of range"""
    return (bvolt < 12).any() or (bvolt > 20).any()

def flag_vs(vs):
    return False

def flag_yb(yb):
    return False

def flag_tx(tx):
    """Flag if transmission strength is out of range"""
    return (tx < 30).any() or (tx > 48).any()
    
def main():
    #Set up debugging info
    logger = logging.getLogger("Rotating Log")
    logger.setLevel(logging.DEBUG)
    handler = RotatingFileHandler(root_path + r'AQ_Logs\log_asws_dash_' + str(datetime.datetime.today().month).zfill(2) + '_' + str(datetime.datetime.today().year) + '.txt')
    formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
    handler.setFormatter(formatter)
    logger.addHandler(handler)
    
    try:   
        local_now = pd.Timestamp.now().floor("1h").strftime("%Y-%m-%d-%H%M")
        aq_email = os.getenv('GMAIL_U')
        app_password = os.getenv('G_TOKEN')
        
        # show full pandas dataframes
        PCT = datetime.timezone(datetime.timedelta(hours=-7), name="PCT")
        
        pd.set_option('display.max_rows', None)
        pd.set_option('display.max_columns', None)
        
        session = aq_api_client()
        session.connect()

        # get all station descriptions
        loc_list = session.publish.get("/GetLocationDescriptionList")
        loc_json = loc_list.json()
        
        # orient in time
        ts_now = pd.Timestamp.utcnow().floor("1h")
        lastweek = (ts_now - pd.Timedelta(days=7)).strftime("%Y-%m-%d %H:%M")
        now = ts_now.strftime("%Y-%m-%d %H:%M")
        local_now = (
            pd.Timestamp.now(tz="UTC")
            .tz_convert(PCT)
            .floor("1h")
            .strftime("%Y-%m-%d-%H%M")
        )

        # Retrieve 21 days of data to identify inactive sensors
        stale_days = 21
        data_start = (ts_now - pd.Timedelta(days=stale_days)).strftime("%Y-%m-%d %H:%M")

        #change to normal session
        # initialize a session on the aquarius API


        # ## Get a List of ASWS that Belong to the BC Government
        # filter down to ASWS stations tagged with "BC Gov."
        asws_stations = [
            dictionary for dictionary in loc_json['LocationDescriptions']
            if (("BC Gov." in [tag["Key"] for tag in dictionary['Tags']]) 
                and (dictionary['PrimaryFolder'] == "Locations.SNOW.Snow Weather Stations"))
        ]

        # convert to pandas
        asws_stations = pd.DataFrame.from_dict(asws_stations)
        
        asws_data = {}
        asws_pch = {}
        
        for index, row in asws_stations.iterrows():
            print(row["Identifier"], row["Name"])
            ts_json = session.publish.get(f"/GetTimeSeriesDescriptionList?LocationIdentifier={row['Identifier']}").json()
            params = {tsd["Identifier"]:tsd["UniqueId"] for tsd in ts_json["TimeSeriesDescriptions"]}
            pstore = []

            # pick out the params we want plotted
            param_names = [
                "TA.Working", "TA2.Working", "RH.Working", "PA.Working",
                "PC.Working", "PC2.Working", "SD.Working", "SW.Working",
                "Bvolt.Telemetry", "VS.Telemetry", "YB.Telemetry", "SignalStrength.Telemetry"
            ]
            
            for pname in param_names:
                pstore = get_param(f"{pname}@{row['Identifier']}", params, session, pstore)

            # deternime the pc pipe height and save it in another dataframe
            asws_pch[row["Name"]] = get_pc_height(row["Identifier"], ts_json)

            # add the station to the list if non-empty
            if len(pstore) > 0:
                station_data = pd.concat(pstore, axis=1)
            
            station_data[station_data > 99998] = np.nan # purge 99999s
                
            for col in station_data.columns:
                last_reading = station_data[col].last_valid_index()

                if last_reading is None or last_reading < (ts_now - pd.Timedelta(days=stale_days)):
                    print(f"Removing inactive parameter: {col} - {row['Name']}")
                    station_data.drop(columns=col, inplace=True)

            # Keep only the last 7 days for dashboard calculations
            station_data = station_data.loc[station_data.index >= pd.Timestamp(lastweek, tz="UTC")]
            asws_data[row["Name"]] = station_data 
                
                
            
        plt.style.use("default")
        fig, ax = plt.subplots(len(asws_data), 1, figsize=(10, len(asws_data)* 1.3))
        fig.tight_layout(rect=(0,0,1,0.995))
        fig.text(0.05, 0.999, "BC ENV Automated Snow Weather Station Dashboard", weight="bold", fontsize=18)
        fig.text(0.05, 0.997, f"Generated {local_now}", fontsize=12)


        station_names = sorted(list(asws_data.keys())) # sort alphabetically by name
        
        def plot_param(station_data, param, offset, unit, flag, alias=False):
            """
            adds a parameter to the plot if defined
            """
            if (param in station_data.columns) and (len(station_data[param])) > 0:
                # implement the check function
                if flag(station_data[param]):
                    color = "firebrick"
                else:
                    color="black"

                # variable name or alias
                if alias:
                    name = alias
                else:
                    name = param
                ax[i].text(offset, 0.8, name, weight="bold", color=color)

                # latest
                latest = station_data[param].iloc[-1]
                if np.isnan(latest):
                   latest = station_data[param].iloc[-2]  
                ax[i].text(offset, 0.6, f"{latest} {unit}")
                
                # range
                the_range = f"{station_data[param].min()} - {station_data[param].max()}"
                ax[i].text(offset, 0.4, the_range)
                
                # completeness
                if flag_complete(station_data[param]):
                    color = "firebrick"
                else:
                    color = "black"
                completeness = f"{len(station_data) - station_data[param].isna().sum()}/{len(pd.date_range(lastweek, now, freq="h"))}"
                ax[i].text(offset, 0.2, completeness, color=color)

                offset += 0.1 # shift the next column over
                
            return offset
            
        plt.style.use("default")
        fig, ax = plt.subplots(len(asws_data), 1, figsize=(10, len(asws_data)* 1.3))
        fig.tight_layout(rect=(0,0,1,0.995))
        fig.text(0.05, 0.999, "BC ENV Automated Snow Weather Station Dashboard", weight="bold", fontsize=18)
        fig.text(0.05, 0.997, f"Generated {local_now}", fontsize=12)


        station_names = sorted(list(asws_data.keys())) # sort alphabetically by name
        
        for i, name in enumerate(station_names):

            # title etc
            ax[i].set_title(name, loc="left", weight="bold")
            ax[i].set_xticks([])
            ax[i].set_yticks([])

            # handle case where no data uploaded
            if len(asws_data[name]) == 0:
                ax[i].text(0.5, 0.5, "No Data in the Last 7 Days", ha="center", va="center", fontsize=15)
            else:
                ax[i].text(0.01, 0.6, "Latest Value")
                ax[i].text(0.01, 0.4, "7D Range")
                ax[i].text(0.01, 0.2, "7D Completeness")

                # last transmission
                if flag_transmission(asws_data[name]):
                    color = "firebrick"
                else:
                    color = "black"
                last_trans = asws_data[name].index[-1]
                last_trans_pacific = last_trans.tz_convert(PCT).strftime("%H:%M")
                ax[i].text(0.5, 1.1, f"Last Transmission: {last_trans.strftime("%Y-%m-%d %H:%M")} ({last_trans_pacific} pacific)", color=color)

                # PC graphic
                offset = 0.25
                pch = asws_pch[name]
                bgnd = Rectangle((0.147, 0.1),0.046,0.8,color="grey")
                base = Rectangle((0.14, 0.07),0.06,0.05,color="grey")
                bgnd = ax[i].add_patch(bgnd)
                bgnd = ax[i].add_patch(base)

                # extract the latest data if it is from the last 2 hours
                if "PC" in asws_data[name].columns:
                    last_pc = asws_data[name]["PC"].iloc[-1]
                    print(f" {name} -1: {last_pc}")
                    if np.isnan(last_pc):
                        last_pc = asws_data[name]["PC"].iloc[-2]
                        print(f"-2: {last_pc}")
                        
                # plot a big question mark if no data to display (i.e. no column header, no data, no pipe height defined)
                if ("PC" not in asws_data[name].columns) or (np.isnan(last_pc)) or (len(asws_data[name]["PC"]) == 0) or (pch < 0) :
                    print(f"pc in data: {("PC" in asws_data[name].columns)}")
                    if ("PC" in asws_data[name].columns):
                        print(f"last_pc is nan: {(np.isnan(last_pc))}")
                        print(f"len pc is 0: {len(asws_data[name]["PC"]) == 0}")
                        print(f"pipe height < 0: {pch < 0}")   
                    ax[i].text(0.158, 0.35, "?", fontsize=30) 
                else:
                    # pc pipe % full
                    ax[i].text(0.155, 0.44, f"{round(last_pc / pch * 100)}%", weight="bold")
                    
                    # blue of pipe is less than 80% full
                    if last_pc < pch * 0.8:
                        pc_color = "steelblue"
                    # yellow if 80 - 95% full
                    elif last_pc < pch * 0.95: 
                        pc_color = "gold"
                    # red if > 95% full
                    elif last_pc >= pch * 0.95:
                        pc_color = "firebrick"

                    pipe = Rectangle((0.15, 0.1),0.04,last_pc / pch * 0.8, color=pc_color)
                    ax[i].add_patch(pipe)
                          
                # plot each variable
                offset = plot_param(asws_data[name], "PC", 0.2, "mm", flag_pc)
                offset = plot_param(asws_data[name], "PC2", offset, "mm",flag_pc)
                offset = plot_param(asws_data[name], "TA", offset, "$^o$C", flag_ta)
                offset = plot_param(asws_data[name], "TA2", offset, "$^o$C", flag_ta)
                offset = plot_param(asws_data[name], "RH", offset, "%", flag_rh)
                offset = plot_param(asws_data[name], "PA", offset, "hPa", flag_pa)
                offset = plot_param(asws_data[name], "SD", offset, "cm", flag_sd)
                offset = plot_param(asws_data[name], "SW", offset, "mm", flag_sw)
                offset = plot_param(asws_data[name], "Bvolt", offset, "V", flag_vb, alias="VB")
                offset = plot_param(asws_data[name], "VS", offset, "V", flag_vs)
                offset = plot_param(asws_data[name], "YB", offset, "V", flag_yb)
        
        save_filename = os.path.join(f"dashboard_{local_now}.pdf")
        fig.savefig(root_path + r'Data\\ASWS_Dashboards\\' + save_filename, format="pdf", bbox_inches="tight")
        
        subject = "Automated Snow Weather Stations Dashboard - " + str(local_now)
        sender = aq_email
        recipients = os.getenv('ASWS_REC') 
        cc = os.getenv('AQ_REC') 

        def send_email(subject, sender, recipients, cc, password):
            msg = MIMEMultipart()
            msg['Subject'] = subject
            msg['From'] = sender
            msg['To'] = recipients
            msg['CC'] = cc
            path_to_pdf = root_path + r'Data\\ASWS_Dashboards\\' + save_filename
            with open(path_to_pdf, "rb") as f:
                #attach = email.mime.application.MIMEApplication(f.read(),_subtype="pdf")
                attach = MIMEApplication(f.read(),_subtype="pdf")
                attach.add_header('Content-Disposition','attachment',filename=save_filename)
                msg.attach(attach)
            rcpt = cc.split(",") + recipients.split(",")
            with smtplib.SMTP_SSL('smtp.gmail.com', 465) as smtp_server:
               smtp_server.login(sender, password)
               smtp_server.sendmail(sender, rcpt, msg.as_string())

        send_email(subject, sender, recipients, cc, app_password)
        logger.info("email sent")
        session.disconnect()
        
    except Exception as e:
        logger.error(str(e))
        logger.error(traceback.format_exc())
 
if __name__ == "__main__":
    main()
