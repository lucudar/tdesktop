'''
This file is part of Telewhite, a fork of Telegram Desktop.

For license and copyright information please follow this link:
https://github.com/telegramdesktop/tdesktop/blob/master/LEGAL

Batch 43: the version resource of Telewhite.exe names Telewhite, not the
official app and its company: Explorer, the Task Manager and the
"Programs and Features" list show it. Kept as a build time patch, because
upstream rewrites the neighbouring version lines in every release and a
direct edit would conflict on each upstream merge.
See telewhite_patch.py for the format.
'''
import os
import sys

import telewhite_patch

RC = 'Telegram/Resources/winrc/Telegram.rc'

FEATURES = [
    {
        'id': 'branding-rc',
        'title': 'Telewhite in the version resource of the exe',
        'pieces': [
            {
                'file': RC,
                'find': r'''VALUE "CompanyName", "Telegram FZ-LLC"''',
                'replace': r'''VALUE "CompanyName", "Telewhite (unofficial fork of Telegram Desktop)"''',
            },
            {
                'file': RC,
                'find': r'''VALUE "FileDescription", "Telegram Desktop"''',
                'replace': r'''VALUE "FileDescription", "Telewhite"''',
            },
            {
                'file': RC,
                'find': r'''VALUE "ProductName", "Telegram Desktop"''',
                'replace': r'''VALUE "ProductName", "Telewhite"
            VALUE "OriginalFilename", "Telewhite.exe"
            VALUE "InternalName", "Telewhite"
            VALUE "Comments", "Unofficial client based on Telegram Desktop. GNU GPL v3. Source: https://github.com/lucudar/tdesktop"''',
            },
        ],
    },
]

_known = {feature['id'] for feature in telewhite_patch.FEATURES}
telewhite_patch.FEATURES.extend(
    feature for feature in FEATURES if feature['id'] not in _known)


if __name__ == '__main__':
    arguments = sys.argv[1:]
    root = os.path.dirname(os.path.dirname(os.path.dirname(
        os.path.abspath(__file__))))
    if '--root' in arguments:
        root = arguments[arguments.index('--root') + 1]
    ok = telewhite_patch.run(root, check=('--check' in arguments))
    sys.exit(0 if ok else 1)
