# -*- coding: utf-8 -*-
"""
Created on Tue Apr  7 11:14:29 2020

@author: jfraser
splitting out append functions to this module
"""

import pandas as pd
from datetime import timedelta
import pyrfc3339 as pyrfc
import time
import sys
from dotenv import load_dotenv
# local python functions
load_dotenv()
root_path = os.getenv('ROOT_PATH')
ff = root_path + 'Python_Scripts\Functions'
if ff not in sys.path:
    sys.path.insert(0, ff)
from test_aq_api_client import aq_api_client
from test_aq_api_fun import get_ts_id, api_disconnect


# create api connection
tsc = aq_api_client()
tsc.connect()


def disconnect():
    # delete session opened by aq_api_fun
    api_disconnect()
    # delete session from this module
    tsc.disconnect()


def iso_stamp(dt):
    """
    get timestamp string formatted for aq api.
    """
    return pyrfc.generate(dt, utc=False, microseconds=True)


def get_points_format(dfi, grades=None, qualifiers=None):
    """
    assemble timeseries as records for aq api.
    gradeCode - int or list of grades for each point
    qualifiers - str or list of qualifiers for each point
    """
    # drop non-numeric entries (i column is now 0)
    dfi = dfi[pd.to_numeric(dfi.iloc[:, 0], errors='coerce').notna()]
    if dfi.empty:
        return {}
    # set column names
    colNames = ['Time', 'Value']
    if grades is not None:
        dfi['GradeCode'] = grades
        colNames.append('GradeCode')
    if qualifiers is not None:
        dfi['Qualifiers'] = [[q] for q in qualifiers]
        colNames.append('Qualifiers')
    # get timestamp out from index
    dfi.reset_index(inplace=True)
    # label as required for API call
    dfi.columns = colNames
    # format as list of dicts for API call
    dfi_dict = dfi.to_dict('records')
    return dfi_dict


def get_rng_dict(df):
    """
    return dict with start/end brackets for overwrite/rerflected series
    """
    startRng = iso_stamp(df.index[0])
    # end is exclusive, so add 1 second
    endRng = iso_stamp(df.index[-1] + timedelta(seconds=1))
    # get start/end times, format to NodaTime interval
    rng_dict = {'Start': startRng,
                'End': endRng}
    return rng_dict


def check_append(response):
    """
    check that the append request was completed
    will wait until completion and return # points appended
    """
    # initial delay
    time.sleep(0.1)
    # get the queued job number
    job = response['AppendRequestIdentifier']
    # get status of append job
    status = tsc.acquisition.get('/timeseries/appendstatus/' + job).json()
    # set timeout to 300 seconds from now
    stime = time.time()
    timeout = stime + 300
    # initial delay 200 ms
    poll_delay = 0.2
    # wait for completion
    while status['AppendStatus'] == 'Pending':
        # wait
        time.sleep(poll_delay)
        # should have an exit clause?
        status = tsc.acquisition.get('/timeseries/appendstatus/' + job).json()
        # if complete
        if status['AppendStatus'] == 'Completed':
            break
        # check timeout
        if time.time() > timeout:
            print('Append job timed out!')
            break
        # increment delay
        poll_delay = poll_delay + poll_delay / 2
    # return number of points appended
    return status['NumberOfPointsAppended']


def aq_append_df(df_in, datasets,
                 grade_list=None, quali_list=None,
                 overwrite=False):
    """
    Arguments:
        Pandas dataframe with timestamp index, must have timezone
        e.g. 2018-10-11 07:54:00-08:00
        List of timeseries corresponding to each column of data
        optional list of grades (numeric code) for each column
        will call aq_overwrite_df() if overwrite == True
    Will append each column to the specified Aquarius timeseries
    Returns number of points appended for each series (list)
    """
    # check for overwrite request
    if overwrite:
        print('Overwriting changed data points...')
        return aq_overwrite_df(df_in, datasets, grade_list, quali_list)
    # create a copy of the dataframe
    df = df_in.copy()
    # encode timestamp as iso string
    df.index = df.index.map(iso_stamp)
    # track number of points appended
    status = [0] * len(datasets)
    # encode and append each series to aquarius
    for i in range(len(df.columns)):
        # get numeric id of timeseries (must exist in aquarius)
        tsid = get_ts_id(datasets[i])
        if tsid == -1:
            # warn if timeseries doesn't exist (tsid=0)
            print('Skipping: ' + datasets[i])
            # flag bad result
            status[i] = -1
            # move to next column/dataset
            continue
        # isolate column
        dfi = df.copy().iloc[:, [i]]
        # format for append
        if grade_list is not None:
            grades = grade_list[i]
        else:
            grades = None
        if quali_list is not None:
            qualifiers = quali_list[i]
        else:
            qualifiers=None
        # get api data format
        dfi_dict = get_points_format(dfi,
                                     grades=grades,
                                     qualifiers=qualifiers)
        # check for empty
        if not dfi_dict:
            print('skipping ' + datasets[i] + ' - all NaN')
            # move to next column/dataset
            continue
        # assemble payload
        json_dict = {'Points': dfi_dict}
        # make the API append call
        response = tsc.acquisition.post('/timeseries/' +
                                        tsid +
                                        '/append/',
                                        json=json_dict).json()
        # get the number of points appended
        status[i] = check_append(response)
        # some output
        print('Appended ' + str(status[i]) + ' points to ' + datasets[i])

    return status


def aq_overwrite_df(df_in, datasets, grade_list=None, quali_list=None):
    """
    Arguments:
        Pandas dataframe with timestamp index, must have timezone
        e.g. 2018-10-11 07:54:00-08:00
        List of timeseries corresponding to each column of data
    API overwriteappend function
    Timerange of points to delete before append is taken from
    start/end times of dataframe
    Returns number of points appended for each series (list)
    """
    # create a copy of the data
    df = df_in.copy()
    # get start/end times, format to NodaTime interval
    rng_dict = get_rng_dict(df)
    # encode index as iso string
    df.index = df.index.map(iso_stamp)
    # track number of points appended
    status = [0] * len(datasets)
    # encode and append each series to aquarius
    for i in range(len(df.columns)):
        # get numeric id of timeseries (must exist in aquarius)
        tsid = get_ts_id(datasets[i])
        if tsid == -1:
            # warn if timeseries doesn't exist (tsid=0)
            print('Skipping: ' + datasets[i])
            # flag bad result
            status[i] = -1
            # move to next column/dataset
            continue
        # isolate column
        dfi = df.iloc[:, [i]]
        # format for append
        if grade_list is not None:
            grades = grade_list[i]
        else:
            grades = None
        if quali_list is not None:
            qualifiers = quali_list[i]
        else:
            qualifiers=None
        # get api data format
        dfi_dict = get_points_format(dfi,
                                     grades=grades,
                                     qualifiers=qualifiers)
        # check for empty
        if not dfi_dict:
            print('skipping ' + datasets[i] + ' - all NaN')
            # move to next column/dataset
            continue
        json_dict = {'Points': dfi_dict,
                     'TimeRange': rng_dict}
        # make the API append 
        response = tsc.acquisition.post('/timeseries/' +
                                        tsid +
                                        '/overwriteappend/',
                                        json=json_dict).json()
        # get the number of points appended
        status[i] = check_append(response)
        # some output
        print('Appended ' + str(status[i]) + ' points to ' + datasets[i])

    return status


def append_reflected(df_in, datasets, grade_list=None, quali_list=None):
    """
    Arguments:
        Pandas dataframe with timestamp index, must have timezone
        e.g. 2018-10-11 07:54:00-08:00
        List of timeseries corresponding to each column of data
    Will append each column to the specified Aquarius timeseries
    Returns number of points appended for each series (list)
    """
    # create a copy of the data
    df = df_in.copy()
    # get the time range from first & last timestamps
    rng_dict = get_rng_dict(df)
    # encode index as iso string
    df.index = df.index.map(iso_stamp)
    # track number of points appended
    status = [0] * len(datasets)
    # encode and append each series to aquarius
    for i in range(len(df.columns)):
        # get numeric id of timeseries (must exist in aquarius)
        tsid = get_ts_id(datasets[i])
        if tsid == -1:
            # warn if timeseries doesn't exist (tsid=0)
            print('Skipping: ' + datasets[i])
            # flag bad result
            status[i] = -1
            # move to next column/dataset
            continue
        print('Appending: ' + datasets[i])
        # isolate column
        dfi = df.iloc[:, [i]]
        # drop non-numeric entries (i column is now 0)
        dfi = dfi[pd.to_numeric(dfi.iloc[:, 0], errors='coerce').notna()]
        # check for empty (all non-numeric)
        if dfi.empty:
            print('skipping ' + datasets[i] + ' - all NaN')
            # move to next column/dataset
            continue
        # isolate column
        dfi = df.iloc[:, [i]]
        # format for append
        if grade_list is not None:
            grades = grade_list[i]
        else:
            grades = None
        if quali_list is not None:
            qualifiers = quali_list[i]
        else:
            qualifiers=None
        # get api data format
        dfi_dict = get_points_format(dfi,
                                     grades=grades,
                                     qualifiers=qualifiers)
        # check for empty
        if not dfi_dict:
            print('skipping ' + datasets[i] + ' - all NaN')
            # move to next column/dataset
            continue
        # make the API append call
        response = tsc.acquisition.post('/timeseries/' +
                                        tsid +
                                        '/reflected/',
                                        json={'Points':
                                              dfi_dict,
                                              'TimeRange':
                                              rng_dict}).json()
        # get the number of points appended
        status[i] = check_append(response)
        # some output
        print('Appended ' + str(status[i]) + ' points to ' + datasets[i])

    return status
