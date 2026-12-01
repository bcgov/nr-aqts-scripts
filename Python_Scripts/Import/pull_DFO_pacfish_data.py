# -*- coding: utf-8 -*-
"""
Created on Wed Aug 29 13:34:17 2018

@author: jfraser
"""

import pandas as pd
import os
from datetime import datetime
from glob import glob
import sys
import requests
from bs4 import BeautifulSoup
import urllib
from dotenv import load_dotenv
# local python functions
load_dotenv()
root_path = os.getenv('ROOT_PATH')
ff = root_path + r'Python_Scripts\Functions'
if ff not in sys.path:
    sys.path.insert(0, ff)
from aq_append_fun import aq_append_df, tsc_disconnect
from splice_csv_files import splice_csv
from file_helpers import move_file_list


def last_data_update(url, tag, tagText):
    """
    Find html span with last data update time for rainfall data
    Requires url, html tags to search and specific text to locate unique tag
    """
    # read in html from passed url
    r = requests.get(url)
    rawhtml = r.text
    # parse
    html = BeautifulSoup(rawhtml, 'html.parser')
    # find all tags
    tgs = html.find_all(tag)
    # return text
    for t in tgs:
        if tagText.lower() in t.text.lower():
            print(t.text)
            # return first instance
            return(str(t.text))


# local folders and setup file
inFile = (root_path + r'Python_Scripts\Import\Config\DFO_sites.csv')

# import file folders
processPath = root_path + r'Data'
importedPath = os.path.join(processPath, r'Succeeded')
failedPath = os.path.join(processPath, r'Failed')

# read setup file into dataframe
setup_df = pd.read_csv(inFile)

# unique timestamp to add to filename
dtag = datetime.now().strftime('%Y%m%d_%H%M%S')

# each row in the setup file corresponds to table on pacfish website
# and associated locations/timeseries in Aquarius
for row in setup_df.itertuples():
    # check for active
    if row.active != 'Active':
        continue
    # get url and read table, uses a header element to find correct table
    try:
        df_row = pd.read_html(row.url, match=row.match,
                              header=0, index_col=0,
                              parse_dates=[0])[int(row.tabCol)]
    except urllib.error.HTTPError as e:
        # found issue with 1 page, just skip on error
        print(f'error for {row.url}: {e}')
        continue
    except ValueError as e:
        print(f'no data table found for {row.url}: {e}')
        continue
    # sort the data by time stamp ascending
    df_row.sort_index(inplace=True)
    # special treatment for rain table, has year to date without timestamp
    if row.fileFilter == 'rain':
        # get text with last data time
        lastDateStr = last_data_update(row.url, 'span', 'data last updated')
        # extract timestamp portion
        lastDateSegs = lastDateStr.split(':')
        lastDateStr = (lastDateSegs[1] + lastDateSegs[2][:6]).strip()
        # this gives 'mmm dd,yyyy HH:MM PM'
        lastDateTime = datetime.strptime(lastDateStr, '%b %d,%Y %I%M %p')
        # replace 2018 with timestamp
        df_row = pd.DataFrame(data=[df_row.iloc[-1, 0]],
                              index=[lastDateTime])
        df_row.index.name = 'DateTime'

    # scale baro from mbar to kpa
    if row.fileFilter == 'baro':
        df_row.iloc[:, 0] = pd.to_numeric(df_row.iloc[:, 0],
                                          errors='coerce') / 10.0
    # create unique filename
    saveName = row.locName + '_' + row.fileFilter + '_' + dtag + '.csv'
    # add folder path
    saveName = os.path.join(processPath, saveName)
    # save to csv file
    df_row.to_csv(saveName)

# recycle though setup file to import
# (run this segment to manually append files already on server
#  without re-pulling data from website)
for row in setup_df.itertuples():
    # append sites labelled Active
    if row.active == 'Active':
        # get list of files transferred
        fFilt = '*' + row.locName + '_' + row.fileFilter + '*.csv'
        fList = glob(os.path.join(processPath, fFilt))
        if not fList:
            continue
        # get time series names
        datasets = [f'{ts}@{row.site}' for ts in row.datasets.split(';')]
        col_index = [int(c) for c in row.columnIndex.split(';')]

        # splice files together
        df, blist = splice_csv(fList, indexCol=row.indexCol,
                               useCols=col_index)
        # move any bad files
        move_file_list(blist, failedPath)
        # rebuild list of files
        fList = [f for f in fList if f not in blist]
        # check no data
        if df.empty or not fList:
            continue
        # set timezone
        df.index = df.index.tz_localize('Etc/GMT+8')
        # set grade 0
        grdList = [0 for ts in datasets]

        # append to aquarius
        result = aq_append_df(df, datasets,
                              grade_list=grdList)
        # output result (# points appended, # points deleted)
        print(result)

        # if all series appended succesfully
        if min(result) >= 0:
            # move files to succeeded dir
            dst = importedPath
        else:
            # move files to failed dir
            dst = failedPath
        # move files
        move_file_list(fList, dst)

tsc_disconnect()
