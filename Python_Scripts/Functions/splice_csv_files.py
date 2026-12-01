# -*- coding: utf-8 -*-
"""
Created on Fri Sep 22 12:12:06 2017

@author: jfraser

Pass a list of csv files
default settings assume timestamp in first column
pandas will infer datetime format
Can specify other column for index
Pass indexCol = None to generate default index (numbered rows)

returns single data frome with duplicate indices removed
also removes rows with all NaN, empty rows
sorted to ascending datetime

2019 Nov - updating to python 3.7
"""

import pandas as pd


def splice_csv(flist,
               headerRow=0,
               indexCol=0,
               parseDates=True,
               dayFirst=False,
               useCols=None,
               skipRows=None,
               skipBlank=False,
               naValues=None,
               **kwargs):
    # create empty dataframe
    df = pd.DataFrame()
    # track files that fail
    bad_flist = []
    # check for empty file list on input
    if not flist:
        # return empty dataFrame, empty bad file list
        return df, bad_flist

    # empty list to store data from each file
    df_list = []

    for i in flist:
        # read in each file to dataframe
        try:
            dfi = pd.read_csv(i, sep=',', header=headerRow,
                              index_col=indexCol,
                              parse_dates=parseDates,
                              dayfirst=dayFirst,
                              usecols=useCols,
                              skiprows=skipRows,
                              skip_blank_lines=skipBlank,
                              na_values=naValues,
                              **kwargs)
            # drop rows which are all NaN
            dfi.dropna(how='all', inplace=True)
            print(dfi)
            # check for empty data file
            if dfi.empty:
                bad_flist.append(i)
                continue
            # add to list
            df_list.append(dfi)

        except (TypeError, ValueError, pd.errors.EmptyDataError):
            print('Bad file: ' + i)
            bad_flist.append(i)
            continue

    # check that list is not empty
    if df_list:
        # append each dataframe in the list
        df = pd.concat(df_list)
        # keep newest data if there are duplicate rows
        # e.g. 2hr data sent every hr
        df = df[~df.index.duplicated(keep='last')]
        # sort for ascending datetime
        df.sort_index(axis=0, inplace=True)

    return df, bad_flist
'''
def splice_csv_fix_date(flist,
               headerRow=0,
               index_col_date=None,
               index_col_time=None,
               parseDates=False,
               dayFirst=False,
               useCols=None,
               skipRows=None,
               skipBlank=False,
               naValues=None,
               **kwargs):
    # create empty dataframe
    df = pd.DataFrame()
    # track files that fail
    bad_flist = []
    # check for empty file list on input
    if not flist:
        # return empty dataFrame, empty bad file list
        return df, bad_flist

    # empty list to store data from each file
    df_list = []

    for i in flist:
        # read in each file to dataframe
        try:
            print(i)
            dfi = pd.read_csv(i, sep=',', header=headerRow,
                              usecols=useCols,
                              skiprows=skipRows,
                              skip_blank_lines=skipBlank,
                              na_values=naValues,
                              **kwargs)
            
            # drop rows which are all NaN
            dfi[index_col_date] = pd.to_datetime(dfi[index_col_date], format='%d/%m/%Y')
            dfi[index_col_time] = dfi[index_col_time.str.replace(" ", "")]
            dfi['timestamp'] = dfi[index_col_date].astype(str) + "T" + (df[index_col_time].astype(str))
            dfi['timestamp'] = pd.to_datetime(dfi['timestamp'])
            dfi.set_index('timestamp')
            print(dfi)
           
            dfi.dropna(how='all', inplace=True)
            # check for empty data file
            if dfi.empty:
                bad_flist.append(i)
                continue
            # add to list
            df_list.append(dfi)

        except (TypeError, ValueError, pd.errors.EmptyDataError):
            print('Bad file: ' + i)
            bad_flist.append(i)
            continue

    # check that list is not empty
    if df_list:
        # append each dataframe in the list
        df = pd.concat(df_list)
        # keep newest data if there are duplicate rows
        # e.g. 2hr data sent every hr
        # sort for ascending datetime
        df.sort_index(axis=0, inplace=True)

    return df, bad_flist
'''



def splice_excel(flist, sheetName=0,
                 headerRow=0, indexCol=0,
                 useCols=None, parseDates=True,
                 naValues=None):
    # create empty dataframe
    df = pd.DataFrame()
    # track files that fail
    bad_flist = []
    # check for empty file list on input
    if not flist:
        # return empty dataFrame, empty bad file list
        return df, bad_flist

    # empty list to store data from each file
    df_list = []

    for i in flist:
        # read in each file to dataframe
        try:
            dfi = pd.read_excel(i,
                                sheet_name=sheetName,
                                header=headerRow,
                                index_col=indexCol,
                                usecols=useCols,
                                parse_dates=parseDates,
                                na_values=naValues)
            # drop rows which are all NaN
            dfi.dropna(how='all', inplace=True)
            # add to list
            df_list.append(dfi)

        except (TypeError, ValueError, pd.errors.EmptyDataError):
            print('Bad file: ' + i)
            bad_flist.append(i)
            continue

    if df_list:
        # append each dataframe in the list
        df = df.append(df_list)
        # keep newest data if there are duplicate rows
        # e.g. 2hr data sent every hr
        df = df[~df.index.duplicated(keep='last')]
        # sort for ascending datetime
        df.sort_index(axis=0, inplace=True)

    return df, bad_flist
