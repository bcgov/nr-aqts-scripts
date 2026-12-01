# -*- coding: utf-8 -*-
"""
Created on Tue Mar 17 08:36:03 2020

@author: JOFRASER
"""

import pandas as pd
from datetime import datetime
import os
import sys
from dotenv import load_dotenv
# local python functions
load_dotenv()
root_path = os.getenv('ROOT_PATH')
ff = root_path + 'Python_Scripts\Functions'
if ff not in sys.path:
    sys.path.insert(0, ff)
from aq_api_fun import (get_location_list, get_location_data,
                        get_field_visit_ids, get_field_visits)

# =============================================================================
# setup
# =============================================================================
# save output to this folder
outDir = root_path + 'Python_Scripts\NextGen\Output'
locFile = os.path.join(outDir, 'mss_Location_Export.csv')
visitFile = os.path.join(outDir, 'mss_Field_Visit_Export.csv')

# get visits by date
startDate = datetime(2020, 12, 1).date()

# =============================================================================
# get locations
# =============================================================================
# specify location tags
tags = ['Manual Snow Sites', 'Active']

# get tagged locations
tag_loc_df = get_location_list(tags=tags)

# specify result elements
keys = ['Identifier', 'LocationName',
        'Latitude', 'Longitude', 'Elevation',
        'UtcOffset', 'ExtendedAttributes']

# init list for dataframe results
dfList = []
normList = []

# get location data
for loc in tag_loc_df.itertuples():
    loc_dict = get_location_data(loc.Identifier, keys)
    norms =[{d['Name']: d['Value']} for d in loc_dict['ExtendedAttributes']
            if 'NORMALS_' in d['Name'] and 'Value' in d.keys()]
    normList.append(norms)
    dfList.append(pd.DataFrame(data={k: loc_dict[k] for k in keys
                                     if k != 'ExtendedAttributes'},
                               index=[loc.Identifier]))

# combine dataframes
loc_df = pd.concat(dfList)
# name the index
# loc_df.index.name = 'LocationID'
# reindex
loc_df.reset_index(drop=True, inplace=True)
# write to file
loc_df.to_csv(locFile, index=False)

# =============================================================================
# get field visits
# =============================================================================
# init new list for dataframe results
dfList = []

# get visits for locations above
for loc in loc_df.itertuples():
    print('getting visits from ' + loc.Identifier)
    dfList.append(get_field_visits(loc.Identifier,
                                   acts=['Reading'],
                                   params=['SD', 'SW', 'SLE'],
                                   startDate=startDate))

# combine results
fv_df = pd.concat(dfList)

# write to file
fv_df.to_csv(visitFile, index=False)
