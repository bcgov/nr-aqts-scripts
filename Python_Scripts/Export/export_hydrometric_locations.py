# -*- coding: utf-8 -*-
"""
Created on Wed Sep 25 08:34:27 2019

@author: JOFRASER

2021 Jan update NG version
"""

import pandas as pd
import os
import sys
# local python functions
from dotenv import load_dotenv
# local python functions
load_dotenv()
root_path = os.getenv('ROOT_PATH')
ff = root_path + 'Python_Scripts\Functions'
if ff not in sys.path:
    sys.path.insert(0, ff)
from aq_api_fun import get_location_data, get_location_list
from ftp_transfer import ftp_transfer_EMS_outgoing

# local folders
mainDir = root_path + 'Python_Scripts\NextGen'
outDir = os.path.join(mainDir, 'Output')
saveName = 'Hydrometric_Locations_Export.csv'

# locations subfolder on ftp site
ftpSubDir = '/Aquarius Locations'

# extended attributes to fetch
tags = ['HYDROMETRIC']

# get locations by tag
tag_loc_df = get_location_list(tags=tags)

# location attributes to fetch
keys = ['Identifier',
        'LocationName',
        'Latitude',
        'Longitude',
        'Elevation',
        'UtcOffset',
        'ExtendedAttributes']
# extended attribute values to extract
x_atts = ['WEBPORTAL_SYNC',
          'STATUS_HYDRO']

# init list for dataframe results
dfList = []
normList = []

# get location data
for loc in tag_loc_df.itertuples():
    loc_dict = get_location_data(loc.Identifier, keys)
    # extract extended attributes
    xa = loc_dict['ExtendedAttributes']
    # just the attributes requested, if they have a value
    xa_d = {d['Name']: (d['Value'] if 'Value' in d else '') for d in xa
            if d['Name'] in x_atts}
    # add to location dict
    loc_dict.update(xa_d)
    # remove full extended attribute list
    del loc_dict['ExtendedAttributes']
    # append to list of dataframes
    dfList.append(pd.DataFrame(data=loc_dict,
                               index=[loc.Index]))

# combine all locations
all_loc_df = pd.concat(dfList)

# nice names to use for file header
all_loc_df.rename({'Identifier': 'Location ID',
                   'LocationName': 'Location Name',
                   'STATUS_HYDRO': 'Status'},
                  axis='columns', inplace=True)
# save to csv
all_loc_df.to_csv(os.path.join(outDir, 'all_' + saveName),
                               index=False)

# Webportal Sync locations
ws_loc_df = all_loc_df.copy()[all_loc_df['WEBPORTAL_SYNC'] == 1]
# save to csv
ws_loc_df.to_csv(os.path.join(outDir, 'sync_' + saveName),
                              index=False)

# Active Status locations
active_loc_df = all_loc_df.copy()[all_loc_df['Status'] == 'Active']
# drop webportal sync
active_loc_df.drop('WEBPORTAL_SYNC', axis=1, inplace=True)
# write to csv file
active_loc_df.to_csv(os.path.join(outDir, 'active_' + saveName),
                     index=False)

# send to outgoing ftp site
# ftp_transfer_EMS_outgoing(saveName, ftpSubDir)
