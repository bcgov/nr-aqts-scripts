# -*- coding: utf-8 -*-
"""
Created on Wed Jun 06 09:56:28 2018

@author: JOFRASER
"""

from ftplib import FTP
import ftplib
import os

# ftp server and creds
server = os.getenv('FTP_SERV')
usr = os.getenv('FTP_U')
pwd = os.getenv('FTP_PW')


def pull_from_ftp_env(filtList, destination):
    """
    Retrieves matching files from MoE incoming ftp site
    Saves the files to the local folder specified by destination
    fileFilter is the string pattern to match
    """
    # check for list of filters
    if not isinstance(filtList, list):
        filtList = [filtList]
    # change to destination folder
    os.chdir(destination)
    ftpDir = '/pub/incoming/AQUARIUS'
    # anonymous login
    ftp = FTP(server)
    # ftp.login()
    ftp.login(user=usr, passwd=pwd)
    ftp.cwd(ftpDir)

    # get list of files on ftp site
    ftpFiles = ftp.nlst()
    # get files matching any in list of filters
    fList = [f for f in ftpFiles for filt in filtList if filt in f]
    # loop through file list, track number of successful transfers
    numSucceeded = 0

    for f in fList:
        # transfer matching files
        try:
            with open(f, 'wb') as fo:
                msg = ftp.retrbinary('RETR ' + f, fo.write)
            if msg.startswith('226'):
                ftp.delete(f)
                numSucceeded = numSucceeded + 1
        except ftplib.error_perm as e:
            print('Error: {0}'.format(e))
    # get number of files remaining
    numLeft = len(ftp.nlst())
    # print number of files transferred and total
    print(str(numSucceeded) + ' file(s) transferred')
    print(str(numLeft) + ' file(s) remain on server')
    # logout
    ftp.quit()
    
def pull_from_ftp_env_generic(filtList, ftpDir, destination):
    """
    Retrieves matching files from MoE incoming ftp site
    Saves the files to the local folder specified by destination
    fileFilter is the string pattern to match
    """
    # check for list of filters
    if not isinstance(filtList, list):
        filtList = [filtList]
    # change to destination folder
    os.chdir(destination)
    # anonymous login
    ftp = FTP(server)
    # ftp.login()
    ftp.login(user=usr, passwd=pwd)
    ftp.cwd(ftpDir)

    # get list of files on ftp site
    ftpFiles = ftp.nlst()
    # get files matching any in list of filters
    fList = [f for f in ftpFiles for filt in filtList if filt in f]
    # loop through file list, track number of successful transfers
    numSucceeded = 0

    for f in fList:
        # transfer matching files
        try:
            with open(f, 'wb') as fo:
                msg = ftp.retrbinary('RETR ' + f, fo.write)
            if msg.startswith('226'):
                ftp.delete(f)
                numSucceeded = numSucceeded + 1
        except ftplib.error_perm as e:
            print('Error: {0}'.format(e))
    # get number of files remaining
    numLeft = len(ftp.nlst())
    # print number of files transferred and total
    print(str(numSucceeded) + ' file(s) transferred')
    print(str(numLeft) + ' file(s) remain on server')
    # logout
    ftp.quit()


def ftp_transfer_EMS_outgoing(fList, ftpSubDir):
    """
    pass in list of files, server name, remote subfolder
    optional login credentials, default is anonymous
    each file will be transferred to the remote subfolder
    """
    # check for single file
    if not isinstance(fList, list):
        # assume this is a filename
        fList = [fList]

    # connect to ftp server
    ftp = FTP(server)
    # login with creds if provided
    ftp.login(user=usr, passwd=pwd)
    # change to Aquarius subfolder
    ftp.cwd('/pub/outgoing/EMS/AQUARIUS DATA' + ftpSubDir)

    # transfer each file provided
    for f in fList:
        with open(f, 'rb') as fo:
            tx_msg = ftp.storbinary('STOR ' + os.path.basename(f), fo)
        # check for success
        if '226' in tx_msg:
            print('Transferred ' + os.path.basename(f))

    # close ftp connection
    ftp.quit()


def get_num_ftp_files():
    """
    returns the number of files in /pub/incoming/AQUARIUS
    """
    # remote incoming folder
    ftpDir = '/pub/incoming/AQUARIUS'
    # anonymous login
    ftp = FTP(server)
    # ftp.login()
    ftp.login(user=usr, passwd=pwd)
    ftp.cwd(ftpDir)

    # get list of files on ftp site
    ftpFiles = ftp.nlst()
    # return number of files
    return len(ftpFiles)
