# -*- coding: utf-8 -*-
"""
Created on Tue Sep 22 12:08:05 2020

@author: JOFRASER

for convenience functions
"""

import os
from datetime import datetime


def move_file(f, dest):
    """
    moves file (f, full path) to folder (dest)
    catches error on destination file pre-exists
    """
    # target filename
    dest_file = os.path.basename(f)
    try:
        os.rename(f, os.path.join(dest, dest_file))
        print('File ' + dest_file + ' moved to ' + dest)
    except FileExistsError as e:
        print(e)
        # prepend base filename with date tag
        dest_file = datetime.now().strftime('%Y%m%d%H%M_') + dest_file
        # add current folder
        dest_file = os.path.join(os.path.dirname(f), dest_file)
        # rename file in place
        os.rename(f, dest_file)
        print('File renamed to ' + dest_file)
        move_file(dest_file, dest)
    return


def move_file_list(fList, dest):
    """
    convenience for list of files to move
    """
    # check for list
    if not isinstance(fList, list):
        fList = [fList]
    # move each file in the list
    for f in fList:
        move_file(f, dest)
    return
   