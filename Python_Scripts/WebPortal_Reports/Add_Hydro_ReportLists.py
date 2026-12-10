#############################################################
# Created by C. Riddel, December 2025
#
# This script checks for Hydro reports in //answer 
# and creates a report list for each station
# and posts it to WebPortal
# 
##############################################################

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
from xhtml2pdf import pisa

def convert_html_to_pdf(html_string, pdf_path):
    with open(pdf_path, "wb") as pdf_file:
        pisa_status = pisa.CreatePDF(html_string, dest=pdf_file)
        
def main():

    #Set up debugging info
    logger = logging.getLogger("Rotating Log")
    logger.setLevel(logging.DEBUG)
    handler = RotatingFileHandler(root_path + r'AQ_Logs\log_hydroreports_' + str(datetime.datetime.today().month).zfill(2) + '_' + str(datetime.datetime.today().year) + '.txt')
    formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
    handler.setFormatter(formatter)
    logger.addHandler(handler)

    try:
        
        #Connect to API session
        session = aq_api_client()
        session.connect()

        #Get Location DF
        response_loc = session.publish.get("/GetLocationDescriptionList")
        json_loc = response_loc.json()
        df_loc = pd.DataFrame.from_dict(json_loc['LocationDescriptions'])
        df_loc.Tags = df_loc.Tags.astype(str)
        
        #URL points to //answer
        base_url = "https://www.nrs.gov.bc.ca/ecms/hydrometric/"
        photo_url = base_url + "British_Columbia_logo.png"
        file_dir = r'\\answer\nrswww\ecms\hydrometric'
        dir_list = [d for d in os.listdir(file_dir) if os.path.isdir(file_dir + '/' + d)]
        
        #Get reports for each station with a folder on //answer
        for loc_id in dir_list:
            loc_name = df_loc['Name'][df_loc['Identifier'] == loc_id].values[0]
            loc_uid = df_loc['UniqueId'][df_loc['Identifier'] == loc_id].values[0]
            list_files = os.listdir(path=file_dir + '/' + loc_id)
            html_text = "<html style='font-family:sans-serif;font-size:20px'><img src=" + photo_url + " width=200><b><p>" + loc_id + " - " + loc_name + "</p>" + "<p>" ' Report List' "</p></b><hr>"
            rdd_df = pd.DataFrame(columns = ['Text', 'URL', 'Date', 'Version'])
            for j in list_files:
                if "SA" in j.split("_")[2]:
                    text = "Station Analysis" + " - " + j.split("_")[1]
                    file_url = base_url + loc_id + '/' + j
                    html_text += "<a href=" + file_url + " target='_blank'>" + text + "</a><br>"
                elif "BHR" in j.split("_")[2]:
                    text = "Benchmark History" + " - " + j.split("_")[1]
                    file_url = base_url + loc_id + '/' + j
                    html_text += "<a href=" + file_url + " target='_blank'>" + text + "</a><br>"
                elif "RDD" in j.split("_")[2]:
                    rdd_df.loc[len(rdd_df)] = ["Rating Development Report" + " - " + j.split("_")[1], base_url + loc_id + '/' + j, j.split("_")[1], j.split("_")[3]]
            if len(rdd_df) > 0:
                rdd_df = rdd_df.sort_values(by=['Date', "Version"], ascending=False).reset_index(drop=True)
                print(rdd_df)
                html_text += "<p>Rating Development</p>"
                for index, row in rdd_df.iterrows():
                    if index == 0:
                        html_text += "<b><a href=" + row['URL'] + " target='_blank'>" + row['Text'] + "</a> ACTIVE </b><br>"
                    else:
                        html_text += "<a href=" + row['URL'] + " target='_blank'>" + row['Text'] + "</a> Inactive <br>"
            
            convert_html_to_pdf(html_text, root_path + "Data/Temp/" + loc_id + " Report List.pdf")
            data = {
                "Title": "Hydrometric." + loc_id + " Report List"
            }

            files= {
                "File": open(root_path + "Data/Temp/" + loc_id + " Report List.pdf", 'rb')
            }
            response_report = session.acquisition.post("/Locations/" + loc_uid + "/attachments/reports", data=data, files=files)
            
        
        else:
            logger.info("Report lists updated.") 
            session.disconnect()
        
    except Exception as e:
        logger.error(str(e))
        logger.error(traceback.format_exc())
    
if __name__ == "__main__":
    main()  
