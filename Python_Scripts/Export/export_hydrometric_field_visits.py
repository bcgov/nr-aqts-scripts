# -*- coding: utf-8 -*-
"""
Created on Wed Feb  3 09:57:30 2021

@author: JOFRASER
"""

import pandas as pd
import os
import sys
# local python functions
from dotenv import load_dotenv
# local python functions
load_dotenv()
root_path = os.getenv('ROOT_PATH')
ff = root_path + r'Python_Scripts\Functions'

if ff not in sys.path:
    sys.path.insert(0, ff)
from aq_pull_fun import get_field_visits
from ftp_transfer import ftp_transfer_EMS_outgoing

# local folders
mainDir = root_path + r'Data\Exports'
outDir = os.path.join(mainDir, 'Output')

# get visit data for exported locations in this file
# inFile = 'Hydrometric_Locations_Export.csv'
inFile = 'active_Hydrometric_Locations_Export.csv'
# read into dataframe
loc_df = pd.read_csv(os.path.join(outDir, inFile), index_col=0)

# base filename to save as
saveName = '_field_visit_exports.csv'

# locations subfolder on ftp site
ftpSubDir = r'/Aquarius Field Visits'

# Nice date format
dateFormat = '%Y-%m-%d %H:%M:%S'

# =============================================================================
# get field visits
# =============================================================================
# columns to include from get_field_visit_results
visitCols = ['MeasurementTime',
             'ParameterID',
             'Value',
             'Units',
             'Grade']

# combine with meta data columns for output
allCols = (['Location ID', 'Location Name',
            'Status', 'Latitude', 'Longitude', 'UtcOffset'] +
           visitCols)

# init new list for dataframe results
dfList = []
# get visits for locations above
for loc in loc_df.itertuples():
    print('getting visits from ' + loc.Index)
    dfi = get_field_visits(loc.Index,
                           acts=['DischargeSummary', 'Reading'],
                           params=['HG'])
    # skip locations without field visits
    if dfi.empty:
        continue
    # subset to visit columns
    dfi = dfi[visitCols]
    # add location data
    dfi['Location ID'] = loc.Index
    dfi['Location Name'] = loc[1]
    dfi['Status'] = loc.Status
    dfi['Latitude'] = loc.Latitude
    dfi['Longitude'] = loc.Longitude
    dfi['Elevation'] = loc.Elevation
    dfi['UtcOffset'] = loc.UtcOffset
    # append to list
    dfList.append(dfi[allCols])

# combine dataframes for each location into one
df_all = pd.concat(dfList)
# rename columns
df_all.rename({'MeasurementTime': 'DateTime',
               'ParameterID': 'Parameter'},
              axis='columns', inplace=True)
# split for separate exports by parameter
df_hg = df_all[df_all['Parameter'] == 'HG']
df_qr = df_all[df_all['Parameter'] == 'QR']

# write to file - stage
hg_file = os.path.join(outDir, 'Stage' + saveName)
df_hg.to_csv(hg_file, date_format=dateFormat, index=False)

# write to file - discharge
qr_file = os.path.join(outDir, 'Discharge' + saveName)
df_qr.to_csv(qr_file, date_format=dateFormat, index=False)

# files to send to ftp server
fList = [hg_file, qr_file]

# transfer files
ftp_transfer_EMS_outgoing(fList, ftpSubDir)
