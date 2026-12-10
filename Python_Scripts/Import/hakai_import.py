####################################################################
# Created by C. Riddel 
# 2025-07-02
# This script pulls Hakai Institute data files from the ENV FTP 
# and ingests them into Aquarius
####################################################################

from ftplib import FTP
import ftplib
import os
import glob
import sys
from dotenv import load_dotenv
load_dotenv()
root_path = os.getenv('ROOT_PATH')
ff = root_path + r'Python_Scripts\Functions'

if ff not in sys.path:
    sys.path.insert(0, ff)
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from aq_append_fun_Hakai import aq_append_df, tsc_disconnect
from file_helpers import move_file
from ftp_transfer import pull_from_ftp_env
import logging
import traceback
from logging.handlers import RotatingFileHandler

#Function to convert Hakai QC code to Aquarius Qualifier code
def get_qualifier(hakai_qc_code):
    if hakai_qc_code != None:
        code_list = []
        dict_q = {"AV":"AV",
                "AR":"EH",
                  "BR":"EL",
                  "EV":"E",
                  "SVC":"SV",
                  "SVD":"SV",
                  "PV":"PV",
                  "MV":"MV"
                 }
        for j in hakai_qc_code.split(", "): 
            if j.split(":")[0] in dict_q:
                code_list.append(dict_q[j.split(":")[0]])
        return code_list
    else:
        return
        
        
def main():
    #Set up debugging info
    logger = logging.getLogger("Rotating Log")
    logger.setLevel(logging.DEBUG)
    handler = RotatingFileHandler(root_path + r'AQ_Logs\log_hakai' + str(datetime.today().month).zfill(2) + '_' + str(datetime.today().year) + '.txt')
    formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
    handler.setFormatter(formatter)
    logger.addHandler(handler)
    
    try: 
    
        fileFilter = 'Hakai'
        filtList = [fileFilter]
        #station_list = ['H08KC0626', 'H08KC0844']

        processPath = root_path + 'Data'
        pull_from_ftp_env(filtList, processPath)
        hakai_files = glob.glob(root_path + r'Data\*Hakai*.parquet')
        if len(hakai_files) == 0:
            logger.info("No Hakai data files to ingest.")
        else:
            for file in hakai_files:
                df_hakai_all = pd.read_parquet(file)
                #df_hakai_all = df_hakai_all[df_hakai_all['station_id'].isin(station_list)] #REMOVE THIS ONCE  ALL STATIONS FIXED
                df_hakai_all['stage_qualifier'] = df_hakai_all['stage_qc'].apply(lambda x: get_qualifier(x))
                df_hakai_all['discharge_qualifier'] = df_hakai_all['discharge_volume_qc'].apply(lambda x: get_qualifier(x))
                dst = "Failed"
                
                for i in df_hakai_all.station_id.unique():
                    logger.info(i)
                    df_hakai = df_hakai_all[df_hakai_all['station_id'] == i]
                    df_stage_raw = df_hakai[['time', 'stage', 'stage_qualifier']][df_hakai['last_updated_stage_status'] == 'raw']
                    df_stage_raw = df_stage_raw[~df_stage_raw['stage'].isna()]
                    if len(df_stage_raw) > 0:
                        dst = "Succeeded"
                        aq_append_df(df_stage_raw[['time', 'stage']], 
                                     "Stage.Telemetry@" + i, 
                                     grade_list= 100, 
                                     quali_list = df_stage_raw['stage_qualifier'].to_list(),
                                     overwrite=False)
                        logger.info("Stage.Telemetry@" + i + " Append")
                    else:
                        logger.info("Stage.Telemetry@" + i + " No data appended")
        
                    df_stage_overwrite = df_hakai[['time', 'stage', 'stage_qualifier']][df_hakai['last_updated_stage_status'] == 'updated']
                    df_stage_overwrite = df_stage_overwrite.fillna(np.nan).replace([np.nan], [None])
                    if len(df_stage_overwrite) > 0:
                        dst = "Succeeded"
                        group_stage = (df_stage_overwrite["time"] > (df_stage_overwrite["time"].shift() + timedelta(minutes=5))).cumsum()
                        stage_grouped = df_stage_overwrite.groupby(group_stage)
                        stage_list = [g for k, g in stage_grouped]
                        for j in stage_list:
                            aq_append_df(j[['time', 'stage']], 
                                         "Stage.Telemetry@" + i, 
                                         grade_list= 100,
                                         quali_list = j['stage_qualifier'].to_list(),
                                         overwrite=True)
                        logger.info("Stage.Telemetry@" + i + " Overwrite")
                    else:
                        logger.info("Stage.Telemetry@" + i + " No data overwritten")
                        
                    df_discharge_raw = df_hakai[['time', 'discharge_rate', 'discharge_qualifier']][df_hakai['last_updated_stage_status'] == 'raw']
                    df_discharge_raw = df_discharge_raw[~df_discharge_raw['discharge_rate'].isna()]
                    
                    if len(df_discharge_raw) > 0:
                        dst = "Succeeded"
                        aq_append_df(df_discharge_raw[['time', 'discharge_rate']], 
                                     "Discharge.Telemetry@" + i, 
                                     grade_list= 100, 
                                     quali_list = df_discharge_raw['discharge_qualifier'].to_list(),
                                     overwrite=False)
                        logger.info("Discharge.Telemetry@" + i + " Append")
                    else:
                        logger.info("Discharge.Telemetry@" + i + " No data appended")
                        
                    df_discharge_overwrite = df_hakai[['time', 'discharge_rate', 'discharge_qualifier']][df_hakai['last_updated_stage_status'] == 'updated']
                    df_discharge_overwrite = df_discharge_overwrite.fillna(np.nan).replace([np.nan], [None])
                    if len(df_discharge_overwrite) > 0:
                        dst = "Succeeded"
                        group_discharge = (df_discharge_overwrite["time"] > (df_discharge_overwrite["time"].shift() + timedelta(minutes=5))).cumsum()
                        discharge_grouped = df_discharge_overwrite.groupby(group_discharge)
                        discharge_list = [g for k, g in discharge_grouped]
                        for j in discharge_list:
                            aq_append_df(j[['time', 'discharge_rate']], 
                                         "Discharge.Telemetry@" + i, 
                                         grade_list= 100, 
                                         quali_list = j['discharge_qualifier'].to_list(),
                                         overwrite=True)
                        logger.info("Discharge.Telemetry@" + i + " Overwrite")
                    else:
                        logger.info("Discharge.Telemetry@" + i + " No data overwritten")
                        
                move_file(file, os.path.join(processPath, dst))

            tsc_disconnect()
        
    except Exception as e:
        logger.error(str(e))
        logger.error(traceback.format_exc())

if __name__ == "__main__":
    main()
