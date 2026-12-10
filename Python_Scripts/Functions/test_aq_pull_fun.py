# -*- coding: utf-8 -*-
"""
Created on Fri Jan 29 11:49:02 2021

@author: jfaser
"""

import pandas as pd
import pyrfc3339 as pyrfc
from requests.exceptions import HTTPError
import pytz
import sys
from dotenv import load_dotenv
# local python functions
load_dotenv()
root_path = os.getenv('ROOT_PATH')
ff = root_path + 'Python_Scripts\Functions'
if ff not in sys.path:
    sys.path.insert(0, ff)
# custom modules
from test_aq_api_client import aq_api_client
from test_aq_api_fun import (get_ts_id, get_grade,
                             get_aq_param, get_ts_meta,
                             api_disconnect)

# create api connection
tsc = aq_api_client()
tsc.connect()


def tsc_disconnect():
    # delete session opened by aq_api_fun
    api_disconnect()
    # delete session from this module
    tsc.disconnect()


def _json_to_df(json, metaCols, tsList, startDate, endDate):
    """
    Internal function to convert Aquarius' json response to a pandas dataframe
    """
    # check for any data
    if json['NumPoints'] > 0:
        # put the data into a dataframe
        df = pd.DataFrame(json['Points'])
        # get the data timezone
        tzInfo = pyrfc.parse(df['Timestamp'][0]).tzinfo
        # make datetime index
        df['Timestamp'] = pd.to_datetime(df['Timestamp'], utc=True)
        # set index to timestamp
        df.set_index('Timestamp', inplace=True)
        # convert to data timezone
        df.index = df.index.tz_convert(tzInfo)

        # drop extra columns if not requested
        if not metaCols:
            # data columns are named NumericValue1, NumericValue2 etc.
            # keep only these
            df = df[[val for val in df.columns if 'Numeric' in val]]
            # drop the prefix from column name
            df.columns = [tsList[int(nm[-1]) - 1] for nm in df.columns]
        else:
            # replace integers with timseries names in column names
            df.columns = ([nm[:-1] + '_' + tsList[int(nm[-1]) - 1] for
                           nm in df.columns])

    else:
        # if no data, print warning
        print('No data in requested time range for ' + tsList[0])
        # return empty data frame
        df = pd.DataFrame(columns=[tsList[0]])
        df.index.name = 'Timestamp'
    return df


def get_aq_df(tsList, startDate=None, endDate=None,
              metaCols=False, tz=None):
    """
    Arguments:
        tsList is list of timeseries to fetch, use [ts] for single series
        - added check for list so single timeseries string should work
        startDate, endDate are strings in python datetime format
        e.g. startDate = '2018-10-11 17:00'
        startDate and endDate can be omitted to return full timeseries
        metaCols is boolean for whether to return meta-data for series(s')
        tz is the timezone to return the data in, default is aquarius tz
    Returns pandas dataframe with time in index, datavalues in columns
        plus ApprovalLevel, ApprovalName, GradeCode, GradeName, Method if
        metaCols=True
    """
    # check for single series passed as string
    if not isinstance(tsList, list):
        # make list of single element
        tsList = [tsList]
    # check for timezone info in start/end dates
    if startDate is None or endDate is None or tz is None:
        ts_meta = get_ts_meta(tsList[0], keys=['CorrectedStartTime',
                                               'CorrectedEndTime',
                                               'UtcOffset'])
        print(ts_meta)
        if 'error' in ts_meta.keys():
            print('Check location name...')
            # return empty dataframe
            return pd.DataFrame()
    if tz is None:
        utcOff = ts_meta['UtcOffset']
        print(utcOff)
        if utcOff <= 0:
            sgn = '+'
        else:
            sgn = '-'
        tz = 'Etc/GMT' + sgn + str(int(abs(utcOff)))
    if startDate is None:
        startDate = pyrfc.parse(ts_meta['CorrectedStartTime'])
    elif startDate.tzinfo is None:
        startDate = startDate.replace(tzinfo=pytz.timezone(tz))
    if endDate is None:
        endDate = pyrfc.parse(ts_meta['CorrectedEndTime'])
    elif endDate.tzinfo is None:
        endDate = endDate.replace(tzinfo=pytz.timezone(tz))

    # get list of unique ids for each timeseries, intialize empty list
    tsIds = []
    for ts in tsList:
        tsIds.append(get_ts_id(ts))
    # check for bad timeseries name passed
    if any(i == -1 for i in tsIds):
        # get_ts_id() already prints error, just remove bad from list
        tsIds = [i[1] for i in list(zip(tsList, tsIds)) if i[1] != -1]
        tsList = [i[0] for i in list(zip(tsList, tsIds)) if i[1] != -1]
        if not tsIds:
            # return empty dataframe
            return pd.DataFrame()

    # check valid date range if only one specified (start later than end)
    if startDate > endDate:
        print('No data in requested range for ' + tsList[0])
        return pd.DataFrame()
    # get the data
    try:
        json = tsc.publish.get('/GetTimeSeriesData',
                               params=dict(TimeSeriesUniqueIds=tsIds,
                                           QueryFrom=startDate,
                                           QueryTo=endDate)).json()
    except HTTPError as e:
        print(f'Error: {e}')
        return pd.DataFrame()

    # check for any data
    if json['NumPoints'] > 0:
        # put the data into a dataframe
        df = pd.DataFrame(json['Points'])
        # get the data timezone
        tzInfo = pyrfc.parse(df['Timestamp'][0]).tzinfo
        # make datetime index
        df['Timestamp'] = pd.to_datetime(df['Timestamp'], utc=True)
        # set index to timestamp
        df.set_index('Timestamp', inplace=True)
        # convert to data timezone
        df.index = df.index.tz_convert(tzInfo)

        # drop extra columns if not requested
        if not metaCols:
            # data columns are named NumericValue1, NumericValue2 etc.
            # keep only these
            df = df[[val for val in df.columns if 'Numeric' in val]]
            # drop the prefix from column name
            df.columns = [tsList[int(nm[-1]) - 1] for nm in df.columns]
        else:
            # replace integers with timseries names in column names
            df.columns = ([nm[:-1] + '_' + tsList[int(nm[-1]) - 1] for
                           nm in df.columns])
    else:
        # if no data, print warning
        print('No data in requested time range for ' + tsList[0])
        # return empty data frame
        df = pd.DataFrame(columns=tsList)
        df.index.name = 'Timestamp'

    return df


def get_aq_df_raw(ts, startDate=None, endDate=None,
                  getParts='PointsOnly'):
    """
    Arguments:
        ts is timeseries to fetch
        startDate and endDate can be omitted to return full timeseries
        getParts can be 'All', 'MetadataOnly' or default 'PointsOnly'
    Returns pandas dataframe with time in index, datavalues in columns
        plus ApprovalLevel, ApprovalName, GradeCode, GradeName, Method if
        set by getParts
    """
    # get list of unique ids for each timeseries, intialize empty list
    tsId = get_ts_id(ts)
    # check for bad timeseries name passed
    if tsId == -1:
        # return empty dataframe
        return pd.DataFrame()
    # set query params
    paramDict = {'TimeSeriesUniqueId': tsId}
    if startDate is not None:
        paramDict.update({'QueryFrom': startDate})
    if endDate is not None:
        paramDict.update({'QueryTo': endDate})
    paramDict.update({'GetParts': getParts})

    try:
        # get the data
        json = tsc.publish.get('/GetTimeSeriesRawData',
                               params=paramDict).json()
    except HTTPError as e:
        print(f'Error: {e}')
        return pd.DataFrame()

    # check for data
    if json['Points'] > 0:
        # put the data into a dataframe
        df = pd.DataFrame(json['Points'])
        # get numeric values out of sub dict
        df['RawValue_' + ts] = pd.json_normalize(df['Value'])
        df.drop('Value', axis=1, inplace=True)
        # make datetime index
        df['Timestamp'] = pd.to_datetime(df['Timestamp'])
        # set index to timestamp
        df.set_index('Timestamp', inplace=True)
        # add meta columns if requested
        if getParts != 'PointsOnly':
            # init grade/approval columns
            df['RawGradeCode_' + ts] = -1
            df['RawApprovalLevel_' + ts] = 800
            # get list of grades/approvals & timerange for each
            for g_dict in json['Grades']:
                dt1 = pd.to_datetime(g_dict['StartTime'])
                dt2 = pd.to_datetime(g_dict['EndTime'])
                g = g_dict['GradeCode']
                df[dt1:dt2]['RawGradeCode_' + ts] = g
            for a_dict in json['Approvals']:
                dt1 = pd.to_datetime(g_dict['StartTime'])
                dt2 = pd.to_datetime(g_dict['EndTime'])
                a = a_dict['ApprovalLevel']
                df[dt1:dt2]['RawApprovalLevel_' + ts] = a
    else:
        # if no data, print warning
        print('No data in requested time range for ' + ts)
        # return empty data frame
        df = pd.DataFrame(columns=[ts])
        df.index.name = 'Timestamp'
    # return as is
    return df


def get_pId(param):
    """
    small helper to get ParameterId
    """
    return get_aq_param(param)['ParameterId'].iloc[0]


def get_field_visits(loc, acts=[], params=[], startDate=None, endDate=None):
    """
    Returns all field visits for a given location
    Can subset activities by specifying acts - list of activities
    Can limit results to date range from startDate/endDate
    """
    # make list of activities into comma separated string (null list -> '')
    acts_str = ','.join(acts)
    # make list of parameters into comma separated string
    params_str = ','.join(params)
    # get field visits for location - api call
    fvmeta = tsc.publish.get('/GetFieldVisitDataByLocation',
                             params={'LocationIdentifier': loc,
                                     'Activities': acts_str,
                                     'Parameters': params_str}).json()

    # keep certain results only
    keyList = ['Time', 'Value', 'Uncertainty',
               'Parameter', 'Unit', 'Comments']

    # column names for output
    colNames = ['Location', 'Date', 'MeasurementTime',
                'ParameterID', 'ParameterName',
                'Value', 'Units',
                'MeanGaugeHeight',
                'Uncertainty', 'Grade',
                'Approval', 'Party',
                'MeasurementRemarks', 'VisitRemarks']

    # return empty if no field visits for this location
    if not fvmeta['FieldVisitData']:
        print(f'No visits found for {loc}')
        return pd.DataFrame(columns=colNames)

    # store result in list of dataframes
    df_list = []
    # index for each result
    idx = 0
    # loop through list of visits
    for fv in fvmeta['FieldVisitData']:
        # get date, party, comment, approval from summary level
        approv = fv['Approval']['LevelDescription']
        dt = pd.to_datetime(fv['StartTime']).date()
        try:
            party = fv['Party']
        except KeyError:
            party = None
        try:
            remarks = fv['Remarks']
        except KeyError:
            remarks = None

        # check if no measurements:
        if not any(i in fv.keys() for i in ['InspectionActivity',
                                            'DischargeActivities']):
            dfi = pd.DataFrame(columns=colNames, index=[idx])
            # add meta
            dfi['Location'] = loc
            dfi['Date'] = dt
            dfi['Party'] = party
            dfi['VisitRemarks'] = remarks
            dfi['Approval'] = approv
            df_list.append(dfi)
            idx = idx + 1
            continue

        # get any readings
        if 'InspectionActivity' in fv.keys():
            for r in fv['InspectionActivity']['Readings']:
                # check for 'Publish' flag
                if not r['Publish']:
                    # skip if Publish == False
                    continue
                # create dataframe
                dfi = pd.DataFrame(columns=colNames, index=[idx])
                # dictionary of keys we want
                d = {key: (r[key] if key in r.keys() else {})
                     for key in keyList}
                # check for uncertainty value
                if d['Uncertainty'] == {}:
                    dfi['Uncertainty'] = None
                elif 'Numeric' in d['Uncertainty'].keys():
                    dfi['Uncertainty'] = d['Uncertainty']['Numeric']
                else:
                    # not likely other keys, but just in case
                    dfi['Uncertainty'] = None

                # get numeric value
                if d['Value'] == {}:
                    dfi['Value'] = None
                elif 'Numeric' in d['Value'].keys():
                    dfi['Value'] = d['Value']['Numeric']
                else:
                    # not likely other keys, but
                    dfi['Value'] = None
                # format timestamp
                dfi['MeasurementTime'] = pd.to_datetime(d['Time'])
                # add units, param, comments
                dfi['Units'] = d['Unit']
                dfi['ParameterID'] = get_pId(d['Parameter'])
                dfi['ParameterName'] = d['Parameter']
                # catch missing comments
                if d['Comments'] == {}:
                    dfi['MeasurementRemarks'] = None
                else:
                    dfi['MeasurementRemarks'] = d['Comments']

                # add meta
                dfi['Location'] = loc
                dfi['Date'] = pd.to_datetime(dt).date()
                dfi['Party'] = party
                dfi['VisitRemarks'] = remarks
                # hopefully this will get populated next version
                if 'GradeCode' in d.keys():
                    dfi['Grade'] = get_grade(d['GradeCode'])['DisplayName']
                else:
                    dfi['Grade'] = None
                dfi['Approval'] = approv
                df_list.append(dfi[colNames])
                idx = idx + 1

        # get all discharge
        if ('DischargeActivities' in fv.keys() and 'DischargeSummary' in acts):
            for qList in fv['DischargeActivities']:
                q = qList['DischargeSummary']
                # check for published
                if not q['Publish']:
                    # skip if Publish is False
                    continue
                # create dataframe
                dfi = pd.DataFrame(columns=colNames, index=[idx])
                dfi['MeasurementTime'] = pd.to_datetime(q['MeasurementTime'])
                dfi['Value'] = q['Discharge'].get('Numeric')
                dfi['MeanGaugeHeight'] = q['MeanGageHeight'].get('Numeric')
                unc = q['DischargeUncertainty']['QuantitativeUncertainty']
                if unc:
                    dfi['Uncertainty'] = unc['Numeric']
                else:
                    dfi['Uncertainty'] = None
                dfi['ParameterID'] = 'QR'
                dfi['ParameterName'] = 'Discharge'
                dfi['Units'] = q['Discharge']['Unit']
                dfi['MeasurementRemarks'] = q['Comments']

                # add meta
                dfi['Location'] = loc
                dfi['Date'] = pd.to_datetime(dt).date()
                dfi['Party'] = party
                dfi['VisitRemarks'] = remarks
                # hopefully Grade descriptor will get populated next version
                if 'GradeCode' in q.keys():
                    dfi['Grade'] = get_grade(q['GradeCode'])['DisplayName']
                else:
                    dfi['Grade'] = None
                dfi['Approval'] = approv
                df_list.append(dfi[colNames])
                idx = idx + 1

    # combine readings into single dataframe
    df = pd.concat(df_list, axis='index', ignore_index=True, sort=False)

    # return dataframe
    return(df)
