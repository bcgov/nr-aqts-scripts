# -*- coding: utf-8 -*-
"""
Created on Mon Mar 30 16:29:45 2020

@author: jfraser

gathering meta api functions to this script
"""

import pandas as pd
import pyrfc3339 as pyrfc
from requests.exceptions import HTTPError
import pytz
import sys
ff = r'C:\Users\Public\Documents\Python_Scripts\Functions'
if ff not in sys.path:
    sys.path.insert(0, ff)
from test_aq_api_client import aq_api_client


# create api connection
tsc = aq_api_client()
tsc.connect()


def api_disconnect():
    tsc.disconnect()


def get_location_data(loc, keys=None):
    """
    Returns meta data of given aquarius location
    Result is a dictionary
    If specified, only requested keys will be returned
    """
    # catch bad url
    try:
        # get location data api call
        locdat = tsc.publish.get('/GetLocationData',
                                 params={'LocationIdentifier': loc}).json()
    except HTTPError as e:
        tsc.disconnect()
        print(e, '\nLocation "' + loc + '" not found.')
        return {}

    # trim to keys if specified
    if keys is not None:
        locdat = {k: locdat[k] for k in keys if k in locdat}
    return(locdat)


def get_location_list(tags=[], changeToken=None):
    """
    tag: list
        list of tags to filter locations by
    Returns dataframe of aquarius location names & id
    """
    # check for single value passed as string
    if not isinstance(tags, list):
        tags = [tags]
    tags = ','.join(tags)
    params = {'TagKeys': tags}
    if changeToken is not None:
        params.update({'ChangesSinceToken': changeToken})
    # get location data api call
    locdict = tsc.publish.get('/GetLocationDescriptionList',
                              params={'TagKeys': tags}).json()
    # get descriptions
    locs = locdict['LocationDescriptions']
    # columns to keep
    loc_cols = ['Name', 'Identifier', 'UniqueId']
    # check for any found
    if not locs:
        print('No locations found, check tag(s) ->' + tags)
        return pd.DataFrame(columns=loc_cols)
    # dataframe of name, identifier unique id for each location
    loc_df = pd.DataFrame(locs)[loc_cols]
    return(loc_df)


def get_location_tz(loc):
    """
    loc: string
        location name in aquarius
    returns timezone (pytz) of location
    """
    tz_dict = get_location_data(loc, keys=['UtcOffset'])
    # check for result
    if not tz_dict:
        # this will cause subsequent code to fail
        return '-'
    utcOff = tz_dict['UtcOffset']
    if utcOff < 0:
        utcOff = '+' + str(abs(utcOff))
    else:
        utcOff = '-' + str(abs(utcOff))
    tz = pytz.timezone('Etc/GMT' + utcOff)
    return tz


def get_location_ts_list(loc, param=None):
    """
    Returns list of timeseries for given location
    Specify param(eter) to trim to parameters of interest
    e.g. param='Stage' will return all Stage series
    Returned result is dataframe
    """
    # url arguments
    payload = {'LocationIdentifier': loc}
    # check if param passed
    if param:
        payload.update({'Parameter': param})
    # catch bad url request
    try:
        # api call returns json data
        tsMeta = tsc.publish.get('/GetTimeSeriesDescriptionList',
                                 params=payload).json()
    except HTTPError as e:
        print(e, '\nLocation "' + loc + '" not found')
        return None
    # make data frame of timeseries meta data
    df = pd.DataFrame(tsMeta['TimeSeriesDescriptions'])
    # return data frame
    return(df)


def get_ts_meta(ts, keys=[]):
    """
    Parameters
    ts : string
        timeseries name, e.g. 'Param.Label@Location'.
    keys: list
        list of keys to return. must match api returned keys.
    Returns
    dictionary with timeseries meta data.
    can be restricted to list of provided keys
    """
    # parse out parameter (display id), label, location
    param = ts.split('.')[0]
    label = ts[ts.find('.') + 1:ts.find('@')]
    loc = ts.split('@')[1]
    # make sure we have param
    param_df = get_aq_param(param)
    # check parameter exists
    if param_df.empty:
        return {'error': 'Parameter not found.'}
    # paramId = param_df.loc[0, 'ParameterId']
    paramDsply = param_df.loc[0, 'Identifier']
    if param != paramDsply:
        ts = paramDsply + '.' + label + '@' + loc
    # get timeseries as dataframe
    ts_df = get_location_ts_list(loc, param=paramDsply)
    # check for success
    if ts_df is None:
        return {'error': 'Location not found.'}
    # check ts is found
    if ts_df.empty:
        # return empty dict
        return {k: None for k in keys if k in ts_df.columns}
    # get row for this timeseries
    ts_df = ts_df.loc[ts_df.Identifier == ts, :]
    if ts_df.empty:
        # return empty dict
        return {k: None for k in keys if k in ts_df.columns}
    # as dictionary
    ts_dict = ts_df.iloc[0, :].to_dict()
    # keep only requested keys
    if keys:
        ts_dict = {k: ts_dict[k] for k in keys if k in ts_dict}
    # return dict
    return ts_dict


def get_ts_id(ts):
    """
    ts : string
        timeseries name e.g. Param.Label@Location.
    Returns the unique id for this timeseries.
    """
    # get unique id
    tsid = get_ts_meta(ts, keys=['UniqueId'])
    # check for success
    if tsid == {}:
        # location found, but no timeseries with this param
        return -1
    if 'UniqueId' in tsid.keys():
        if tsid['UniqueId'] is None:
            # location found, but not timeseries
            return -1
        else:
            # return the unique id
            return tsid['UniqueId']
    else:
        # return -1 for param not found
        return -1


def get_aq_unit(ts):
    param = ts.split('.')[0]
    param_df = get_aq_param(param)
    return param_df.loc[0, 'UnitIdentifier']


def get_ts_unit(ts):
    """
    get unit for particular timeseries
    returns unit as string
    """
    ts_meta = get_ts_meta(ts, keys=['Unit'])
    if 'error' in ts_meta.keys():
        print(ts_meta['error'])
        return None
    return ts_meta['Unit']


def assemble_for_create(ts, unit, gap, utcOff, pub,
                        interp, subLoc, method):
    """
    common for create_ts functions
    """
    # parse out parameter (display id), label, location
    param = ts.split('.')[0]
    label = ts[ts.find('.') + 1:ts.find('@')]
    loc = ts.split('@')[1]
    # make sure we have param
    param_df = get_aq_param(param)
    if param_df.empty:
        # return error dict
        return {'error': 'Parameter not found'}
    paramId = param_df.loc[0, 'ParameterId']
    paramDsply = param_df.loc[0, 'Identifier']
    # ensure parameter is display name
    if param != paramDsply:
        ts = paramDsply + '.' + label + '@' + loc
    # check if timeseries exists
    ts_id = get_ts_id(ts)
    # check for location error
    if ts_id is None:
        return {'error': 'Location not found'}
    # check that timeseries doesn't already exist
    if ts_id != -1:
        # return error dict
        return {'error': 'Timeseries already exists'}
    else:
        # get unique location info
        locDict = get_location_data(loc, keys=['UniqueId', 'UtcOffset'])
        # location unique numeric id
        locId = locDict['UniqueId']
        # get default unit if not specified
        if unit is None:
            unit = param_df.loc[0, 'UnitIdentifier']
        # get the location utc offset
        if utcOff is None:
            utcOff = locDict['UtcOffset']
        # format utc offset as per API
        if utcOff < 0:
            s = '-'
        else:
            s = ''
        utcOff = s + 'PT' + str(abs(utcOff)) + 'H'
        # format gap as per API
        gap = 'PT' + str(gap) + 'M'
        # set publish
        pub = str(pub).lower()
        # set up requirements for creating series
        json_dict = {'GapTolerance': gap,
                     'LocationUniqueId': locId,
                     'Label': label,
                     'Parameter': paramId,
                     'Unit': unit,
                     'InterpolationType': interp,
                     'UtcOffset': utcOff,
                     'Publish': pub,
                     'Method': method}
        # set sublocation
        if subLoc is not None:
            json_dict.update({'SubLocationIdentifier': subLoc})
        return json_dict


def create_basic_ts(ts, unit=None, gap=60, utcOff=None,
                    pub=True, interp='InstantaneousValues',
                    subLoc=None, method='DefaultNone'):
    """
    Creates a reflected time series in the given aquarius location
    Required: ts
    -loc is aquarius location name, derived from ts
    -unit is the timeseries unit
    -gap is required gap tolerance in minutes, default 60 minutes
    -utcOff is the offset to utc in hours (PST=-8), default is same as location
    -interp is the interpolation type, default Instantaneous.
    Specify subloc if the timeseries is to be created in a sub location
    method is the monitoring method code, not really sure what these are yet
    Returns boolean whether series was created and the identifier if True
    """
    # assemble the required api payload
    json_dict = assemble_for_create(ts, unit, gap, utcOff,
                                    pub, interp, subLoc, method)
    # check if series already exists
    if 'error' in json_dict.keys():
        # return error
        return(False, json_dict['error'])
    else:
        # make the API call
        response = tsc.provisioning.post('/locations/' +
                                         json_dict['LocationUniqueId'] +
                                         '/timeseries/basic/',
                                         json=json_dict).json()
        # get the full timeseries identifier
        print('Created: ' + str(response['Identifier']))

    return (True, response)


def create_reflected_ts(ts, gap=60, unit=None, utcOff=None,
                        pub=True, interp='InstantaneousValues',
                        subLoc=None, method='DefaultNone'):
    """
    Creates a reflected time series in the given aquarius location
    Required:
    -loc is aquarius location name
    -gap is required gap tolerance in minutes
    -unit is the timeseries unit
    -utcOff is the timezone offset to utc in hours
    -interp is the interpolation type. Must be set on series creation.
    Specify subloc if the timeseries is to be created in a sub location
    method is the monitoring method code, not really sure what these are yet
    """
    # assemble the required api payload
    json_dict = assemble_for_create(ts, unit, gap, utcOff,
                                    pub, interp, subLoc, method)
    # check if series already exists
    if 'error' in json_dict.keys():
        # warn
        response = json_dict['error']
        created = False
    else:
        # make the API call
        response = tsc.provisioning.post('/locations/' +
                                         json_dict['LocationUniqueId'] +
                                         '/timeseries/reflected/',
                                         json=json_dict).json()
        # get the full timeseries identifier
        print('Created: ' + str(response['Indentifier']))
        created = True

    return (created, response)


def create_calculated_ts(ts, tsVarList, formula, unit=None, utcOff=None,
                         pub=True, interp='InstantaneousValues',
                         subLoc='', method='DefaultNone'):
    """
    Creates a calculated time series in the given aquarius location
    Required:
    -ts timeseries name Param.Label@Location
    -loc is aquarius location name, unique id will be fetched
    -unit is the timeseries unit
    -tsVarList is list of timeseries required in the calculation
    -formula is the calculation in proper format
    -gap is required gap tolerance in minutes - should inherit from tsList
    -utcOff is the timezone offset to utc in hours - should inherit
    -interp is the interpolation type. Must be set on series creation.

    Specify subloc if the timeseries is to be created in a sub location
    method is the monitoring method code, not sure what the options are
    other than 'DefaultNone'
    """
    # assemble the required api payload
    # need pass dummy for gap
    gap = 60
    json_dict = assemble_for_create(ts, unit, gap, utcOff,
                                    pub, interp, subLoc, method)
    # get ids of timeseries inputs to calc, store in comma separated string
    tsids = []
    for ts_v in tsVarList:
        tsids.append(str(get_ts_id(ts_v)))
    tsids = ','.join(tsids)
    # ensure series to be create does not exist
    if 'error' in json_dict.keys():
        response = json_dict['error']
        created = False
    # ensure feeder series all exist
    if any(-1 for i in tsids):
        # warn
        response = 'Input timeseries not found'
        created = False
    else:
        # drop gap from api payload
        json_dict.pop('GapTolerance', None)
        # update payload
        json_dict.update({'TimeSeriesUniqueIds': tsids,
                          'Formula': formula})
        # make the API call
        response = tsc.provisioning.post('/locations/' +
                                         json_dict['LocationUniqueId'] +
                                         '/timeseries/calculated/',
                                         json=json_dict).json()
        # get the full timeseries identifier
        print('Created: ' + str(response['Identifier']))
        created = True

    return (created, response)


def get_grade_list():
    """
    Gets list of grades defined in Aquarius
    Returns as sorted dataframe
    """
    # api call returns data as dict
    gl = tsc.publish.get('/GetGradeList').json()
    # make a dataframe of grades
    gl_df = pd.DataFrame(gl['Grades'])
    # sort by numeric grade value
    gl_df['Identifier'] = gl_df['Identifier'].apply(pd.to_numeric)
    gl_df.sort_values(by='Identifier', ascending=False, inplace=True)
    # reset index
    gl_df.reset_index(drop=True, inplace=True)
    # return sorted dataframe
    return(gl_df)


def get_grade(gcode):
    """
    gcode: the numeric grade code
    returns dict with code, dispaly name, description & colour
    """
    gdict = tsc.provisioning.get('/grades' + '/' + str(gcode)).json()
    return gdict


def get_approval_list():
    """
    Gets list of approvals defined in Aquarius
    Returns as sorted dataframe
    """
    # get list of approvals api call
    al = tsc.publish.get('/GetApprovalList').json()
    # make a dataframe of grades
    al_df = pd.DataFrame(al['Approvals'])
    # sort by numeric grade value
    al_df['Identifier'] = al_df['Identifier'].apply(pd.to_numeric)
    al_df.sort_values(by='Identifier', ascending=False, inplace=True)
    # reset the index
    al_df.reset_index(drop=True, inplace=True)
    # return sorted dataframe
    return(al_df)


def get_aq_param(inParam, partial=False):
    """
    returns list of parameters in aquarius as a dataframe
    partial=True will return partial matches
    """
    # get full list of parameters - api call
    meta = tsc.provisioning.get('/parameters').json()
    # get into dataframe
    pl_df = pd.DataFrame(data=meta['Results'],
                         columns=meta['Results'][0].keys())

    # search Parameter, DisplayId and Name columns for input
    if partial:
        # all partial matches will be returned
        id_df = pl_df[pl_df.ParameterId.str.contains(inParam,
                                                     na=False)]
        id_df = id_df.append(pl_df[pl_df.DisplayName.str.contains(inParam,
                                                                  na=False)])
        id_df = id_df.append(pl_df[pl_df.Identifier.str.contains(inParam,
                                                                 na=False)])
    else:
        # return exact matches
        id_df = pl_df[pl_df.ParameterId == inParam]
        id_df = id_df.append(pl_df[pl_df.DisplayName == inParam])
        id_df = id_df.append(pl_df[pl_df.Identifier == inParam])

    # drop duplicate rows (Name & DisplayId may be the same)
    id_df.drop_duplicates(inplace=True)
    # reset index to get first row index as 0
    id_df.reset_index(inplace=True)
    # warn if no match for input
    if id_df.empty:
        print('Parameter "' + inParam + '" not found!')
    # no match will return empty dataframe
    return id_df


def get_pId(param):
    """
    small helper to get ParameterId
    """
    return get_aq_param(param)['ParameterId'].iloc[0]


def get_last_data_time(ts, raw=True):
    """
    ts: string
        full timeseries name (e.g. 'Stage.Active@LocationIdentifier')
    raw: boolean
        whether to get end time for raw or corrected series
    default is 'RawEndTime', otherwise will return 'CorrectedEndTime'
    returns datetime
    """
    # key for raw or corrected endTime
    if raw:
        k = 'RawEndTime'
    else:
        k = 'CorrectedEndTime'
    # get parameter and location from full timeseries name
    ts_meta = get_ts_meta(ts, keys=[k])
    # check timeseries is found
    if 'error' in ts_meta.keys():
        # warn & return Null
        print(ts + ' not found')
        return None
    if ts_meta == {}:
        print(ts + ' does not have an end time (no data)')
        return None
    # parse timestamp, catch no data in series
    try:
        lastTimeStamp = pyrfc.parse(ts_meta[k])
    except TypeError:
        print('No data for ' + ts)
        return None
    # return datetime
    return(lastTimeStamp)


def get_last_loc_time(loc, param, raw=True, returnAll=False):
    """
    loc: string
        location name (LocationIdentifer)
    raw: boolean
        whether to get end time for raw or corrected series
    returnAll: boolean
        whether to return list of all series & their last timestamp
    returns datetime for single series
    returns dataframe if all series requested df[series, end time]
    """
    # get dataframe of timeseries at this location
    ts_df = get_location_ts_list(loc, param)
    # check for success
    if ts_df is None:
        print('Location not found.')
        return None
    # key for raw or corrected endTime
    if raw:
        k = 'RawEndTime'
    else:
        k = 'CorrectedEndTime'
    cols = ['Identifier', k]
    # check no timeseries
    if ts_df.empty:
        lst_df = pd.DataFrame(columns=cols)
    else:
        # get all end times
        lst_df = ts_df.copy()[cols]
        # drop series with no data
        lst_df.dropna(subset=[k], inplace=True)
        if not lst_df.empty:
            # parse to datetime
            lst_df[k] = lst_df[k].apply(pyrfc.parse)
    if returnAll:
        # dataframe with identifier and last timestamp
        return lst_df
    else:
        # just the most recent timestamp
        return lst_df[k].max()


def get_field_visit_ids(loc, startDate='', endDate=''):
    """
    Returns field visit IDs for the given location and date range
    startDate and endDate need not be specified, datetime format if so
    """
    # get field visit ids api call
    fvdata = tsc.publish.get('/GetFieldVisitDescriptionList',
                             params={'LocationIdentifier': loc,
                                     'QueryFrom': startDate,
                                     'QueryTo': endDate}).json()
    # get field visit identifer for each visit
    fv = fvdata['FieldVisitDescriptions']
    fv_ids = [str(i['Identifier']) for i in fv]
    # return list of field visit identifiers
    return(fv_ids)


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
    colNames = ['Location', 'Date',
                'MeasurementTime', 'ParameterID',
                'Value', 'Units',
                'Uncertainty', 'Grade',
                'Approval', 'Party',
                'MeasurementRemarks', 'VisitRemarks']

    # return empty if no field visits for this location
    if not fvmeta['FieldVisitData']:
        print('No visits found for ' + loc)
        return pd.DataFrame()

    # store result in list of dataframes
    df_list = []
    # index for each result
    idx = 0
    # loop through list of visits
    for fv in fvmeta['FieldVisitData']:
        # get date, party, comment, approval from summary level
        approv = fv['Approval']['LevelDescription']
        dt = pd.to_datetime(fv['StartTime']).date()
        if ((startDate is not None and dt < startDate) or
            (endDate is not None and dt > endDate)):
            continue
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
                if 'GradeCode' in d.keys:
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
                dfi['Value'] = q['Discharge']['Numeric']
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
    if df_list:
        df = pd.concat(df_list, axis='index', ignore_index=True, sort=False)
    else:
        df = pd.DataFrame(columns=colNames)

    # return dataframe
    return(df)
