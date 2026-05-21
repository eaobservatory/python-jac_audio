# Copyright (C) 2026 East Asian Observatory
# All Rights Reserved.
#
# This program is free software; you can redistribute it and/or modify it under
# the terms of the GNU General Public License as published by the Free Software
# Foundation; either version 2 of the License, or (at your option) any later
# version.
#
# This program is distributed in the hope that it will be useful,but WITHOUT
# ANY WARRANTY; without even the implied warranty of MERCHANTABILITY or FITNESS
# FOR A PARTICULAR PURPOSE. See the GNU General Public License for more
# details.
#
# You should have received a copy of the GNU General Public License along with
# this program; if not, write to the Free Software Foundation, Inc.,51 Franklin
# Street, Fifth Floor, Boston, MA  02110-1301, USA

from __future__ import absolute_import, print_function, unicode_literals

from codecs import utf_8_decode
import itertools
import os
import logging
import shutil
import subprocess

have_redis = False
try:
    import redis
    have_redis = True
except ImportError:
    pass

logger = logging.getLogger(__name__)
_log_function = None
_play_command = ()


def play(filename):
    '''
    Attempt to play the given audio file.

    `filename` should be the complete path name to the file to play.
    '''

    if not os.path.exists(filename):
        return

    if have_redis:
        try:
            r = redis.Redis(host='redis', port=6379)
            r.publish('jac:audio:play', filename)
            r.quit()

            _log_message('Played sound via Redis: {}'.format(filename))

        except:
            _log_message('Failed to play sound via Redis')

    cmd = None
    try:
        cmd = _determine_play_command()

    except:
        _log_message('Error determining sound player')

    if cmd:
        p = subprocess.Popen(
            list(itertools.chain(cmd, [filename])),
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            shell=False)

        (out, err) = p.communicate()

        # All output should be in "out" since we requested Popen merge stderr
        # into stdout.  Send each line to the logging function.
        for line in utf_8_decode(out, 'replace')[0].splitlines():
            if line:
                _log_message(line)


def register_log_function(function):
    '''
    Logging information will be sent to the standard `logging`
    module unless a function is registered with this routine
    to be called with a string for each message to log.

    Using `None` will revert to the default `logging` module.
    '''

    global _log_function

    _log_function = function


def _log_message(message):
    if _log_function is None:
        logger.info(message)

    else:
        _log_function(message)


def _determine_play_command():
    '''
    Returns the command that should be used to play an audio command. The value
    will be cached assuming that the value of $REMOTEHOST will not
    change between invocations.

    Returns a list for use with subprocess functions.
    '''

    global _play_command

    if _play_command != ():
        return _play_command

    paplay = shutil.which('paplay')

    cmd = None

    if 'PULSE_SERVER' in os.environ:
        # If PULSE_SERVER has been defined, we can probably assume that
        # the user wishes to use paplay.  We don't need to pass the -s option
        # as paplay should see the environment variable.

        if paplay is not None:
            cmd = [paplay]

        else:
            _log_message(
                'PULSE_SERVER is {} but "paplay" does not exist'.format(
                    os.environ['PULSE_SERVER']))

    elif 'REMOTEHOST' in os.environ:
        # If REMOTEHOST exists in the environment, then we will probably
        # use paplay and send the audio to the remote machine.

        if paplay is not None:
            cmd = [paplay, '-s', os.environ['REMOTEHOST']]

        else:
            _log_message(
                'REMOTEHOST is {} but "paplay" does not exist'.format(
                    os.environ['REMOTEHOST']))

    else:
        # REMOTEHOST does not exist, so we will be playing on the local
        # machine. First, check to make sure sound modules are installed.
        have_sound = False
        try:
            mods = subprocess.check_output(['/sbin/lsmod'], shell=False)

            if 'snd' in utf_8_decode(mods, 'replace')[0]:
                have_sound = True

            else:
                _log_message('Sound modules do not appear to be loaded')

        except:
            _log_message('Unable to run lsmod')

        if have_sound:
            have_pulseaudio = False

            if paplay is not None:
                pulseaudio = shutil.which('pulseaudio')

                if pulseaudio is not None:
                    try:
                        subprocess.check_call([pulseaudio, '--check'])
                        have_pulseaudio = True

                    except:
                        _log_message('Pulse audio is not running')

            if have_pulseaudio:
                cmd = [paplay]

            else:
                play = shutil.which('play')

                if play is not None:
                    cmd = [play]

                else:
                    _log_message('Cound not find an audio player')

    if cmd is not None:
        _log_message('Determined play command: {}'.format(' '.join(cmd)))

    _play_command = cmd

    return cmd
