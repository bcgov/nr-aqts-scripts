# -*- coding: utf-8 -*-
"""
Created on Mon Apr 12 11:18:20 2021

@author: jofraser
"""

import pysftp
import paramiko
import os


def cache_sftp_host(host, usr, key_path, key_pass):
    """
    one time accept key to cache

    Parameters
    ----------
    host : str
        sftp server address.
    login : str
        username for login.
    psswd : str
        password for login.

    Returns
    -------
    None.

    """
    cnopts = pysftp.CnOpts()
    hostkeys = None
    # check for key
    if cnopts.hostkeys.lookup(host) is None:
        # backup existing keys
        hostkeys = cnopts.hostkeys
        # flag to not verify host key
        cnopts.hostkeys = None
    # connect
    with pysftp.Connection(host,
                           username=usr,
                           private_key=key_path,
                           private_key_pass=key_pass,
                           cnopts=cnopts) as sftp:
        if hostkeys is not None:
            print('Connected to ' + host + ' caching key')
            hostkeys.add(host,
                         sftp.remote_server_key.get_name(),
                         sftp.remote_server_key)
            hostkeys.save(pysftp.helpers.known_hosts())
    return


def sftp_key_pull(filt_list, server, usr, key_path, key_pass,
                  ftp_dir=None,
                  local_dir=None,
                  delete_on_success=False):
    """
    sftp transfer files

    Returns
    -------
    None.

    """
    # handle single fileter
    if not isinstance(filt_list, list):
        filt_list = [filt_list]
    # set path to known_hosts
    knwnhsts = os.getenv('KNOWN_HOSTS')
    cnopts = pysftp.CnOpts(knownhosts=knwnhsts)
    # change to local if specified
    if local_dir is not None:
        os.chdir(local_dir)
    # paramiko bug, set this to handle larger files
    paramiko.sftp_file.SFTPFile.MAX_REQUEST_SIZE = pow(2, 22)
    # connect
    with pysftp.Connection(server,
                           username=usr,
                           private_key=key_path,
                           private_key_pass=key_pass,
                           cnopts=cnopts) as sftp:
        # change to remote folder
        if ftp_dir is not None:
            sftp.chdir(ftp_dir)
        # list all files
        f_list = sftp.listdir()
        # match filepattern
        f_list = [f for f in f_list for f_filt in filt_list if f_filt in f]
        # track number of files moved
        numFiles = len(f_list)
        print(f'Found {str(numFiles)} matching files.')
        i = 0
        # get all matching files
        for f in f_list:
            sftp.get(f, preserve_mtime=True)
            print(f'Transfered {f}.')
            i = i + 1
            # delete remote if requested
            if delete_on_success:
                sftp.remove(f)
                print(f'Removed {f} from remote.')
    # some output
    print(f'{str(i)} files transfered. Disconnected from ftp server.')
    return
