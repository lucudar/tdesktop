'''
This file is part of Telegram Desktop,
the official desktop application for the Telegram messaging service.

For license and copyright information please follow this link:
https://github.com/telegramdesktop/tdesktop/blob/master/LEGAL
'''
import sys, os, re

sys.dont_write_bytecode = True
scriptPath = os.path.dirname(os.path.realpath(__file__))
sys.path.append(scriptPath + '/../cmake')
import run_cmake
sys.path.append(scriptPath + '/build')
import qt_version
import telewhite_patch
import telewhite_patch_more
import telewhite_patch_batch32
import telewhite_patch_batch33
import telewhite_patch_batch34
import telewhite_patch_batch35
import telewhite_patch_batch36
import telewhite_patch_batch37
import telewhite_patch_batch38
import telewhite_patch_batch39
import telewhite_patch_batch40
import telewhite_patch_batch41
import telewhite_patch_batch42
import telewhite_patch_batch43
import telewhite_patch_batch44
import telewhite_patch_batch45
import telewhite_patch_batch46
import telewhite_patch_batch47
import telewhite_patch_batch48
import telewhite_patch_batch49
import telewhite_patch_batch50
import telewhite_patch_batch50_profile
import telewhite_patch_batch51
import telewhite_patch_batch52
import telewhite_patch_batch53
import telewhite_patch_batch54
import telewhite_patch_batch55
import telewhite_patch_batch56
import telewhite_patch_batch57
import telewhite_patch_batch58
import telewhite_patch_batch59
import telewhite_patch_batch60
import telewhite_patch_batch61
import telewhite_patch_batch62
import telewhite_patch_batch63
import telewhite_patch_batch64
import telewhite_patch_batch65
import telewhite_patch_batch66
import telewhite_patch_batch67
import telewhite_patch_batch68
import telewhite_patch_batch69
import telewhite_patch_batch70
import telewhite_patch_batch71
import telewhite_patch_batch72
import telewhite_patch_batch73
import telewhite_patch_batch74
import telewhite_patch_batch75
import telewhite_patch_batch76
import telewhite_patch_batch78
import telewhite_patch_batch79
import telewhite_patch_batch80
import telewhite_patch_batch82
import telewhite_patch_batch83
import telewhite_patch_batch84
import telewhite_patch_batch86
import telewhite_build_cache

executePath = os.getcwd()
def finish(code):
    global executePath
    os.chdir(executePath)
    sys.exit(code)

def error(message):
    print('[ERROR] ' + message)
    finish(1)

if sys.platform == 'win32' and 'COMSPEC' not in os.environ:
    error('COMSPEC environment variable is not set.')

scriptName = os.path.basename(scriptPath)

arguments = sys.argv[1:]

officialTarget = ''
officialTargetFile = scriptPath + '/build/target'
if os.path.isfile(officialTargetFile):
    with open(officialTargetFile, 'r') as f:
        for line in f:
            officialTarget = line.strip()

arch = ''
if officialTarget in ['win', 'uwp']:
    arch = 'x86'
elif officialTarget in ['win64', 'uwp64']:
    arch = 'x64'
elif officialTarget in ['winarm', 'uwparm']:
    arch = 'arm'
if not qt_version.resolve(arch):
    error('Unsupported platform.')

if officialTarget != '':
    officialApiIdFile = scriptPath + '/../../DesktopPrivate/custom_api_id.h'
    if not os.path.isfile(officialApiIdFile):
        error('DesktopPrivate/custom_api_id.h not found.')
    with open(officialApiIdFile, 'r') as f:
        for line in f:
            apiIdMatch = re.search(r'ApiId\s+=\s+(\d+)', line)
            apiHashMatch = re.search(r'ApiHash\s+=\s+"([a-fA-F\d]+)"', line)
            if apiIdMatch:
                arguments.append('-DTDESKTOP_API_ID=' + apiIdMatch.group(1))
            elif apiHashMatch:
                arguments.append('-DTDESKTOP_API_HASH=' + apiHashMatch.group(1))
    if arch != '':
        arguments.append(arch)

# Telewhite: patches of the large upstream sources, see build/telewhite_patch.py.
telewhite_patch.apply_all(os.path.dirname(scriptPath))

# Telewhite: a cached out folder from another compiler is dropped.
telewhite_build_cache.check_compiler(os.path.dirname(scriptPath))

finish(run_cmake.run(scriptName, arguments))
