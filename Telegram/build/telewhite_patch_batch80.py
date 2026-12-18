'''
This file is part of Telewhite, a fork of Telegram Desktop.

For license and copyright information please follow this link:
https://github.com/telegramdesktop/tdesktop/blob/master/LEGAL

Batch 80: a group is cloned into a new group.

Wkn, 18.12.2026: a full copy of any group, in case something happens
to it. The menu of a chat gets "Клонировать в новую группу": the history
is exported by the export of Telegram Desktop into a temporary folder,
turned into the chat text of WhatsApp and imported into a new group by
the history import of Telegram, with the dates, the names of the senders
and the files. The members are not added. The code is in
telewhite/telewhite_clone.cpp, here are only the list of the sources and
the menu item.
See telewhite_patch.py for the format and docs/TELEWHITE_BATCH_80.md.
'''
import os
import sys

import telewhite_patch
import telewhite_patch_batch79

CMAKE = 'Telegram/CMakeLists.txt'
PEER_MENU = 'Telegram/SourceFiles/window/window_peer_menu.cpp'

FEATURES = [
    {
        'id': 'clone-chat',
        'title': 'a group is cloned into a new group',
        'pieces': [
            {
                'file': CMAKE,
                'find': '''telewhite/telewhite_archive.h
    telewhite/telewhite_custom_texts.cpp''',
                'replace': '''telewhite/telewhite_archive.h
    telewhite/telewhite_clone.cpp
    telewhite/telewhite_clone.h
    telewhite/telewhite_custom_texts.cpp''',
            },
            {
                'file': PEER_MENU,
                'find': '''#include "telewhite/telewhite_archive.h"''',
                'replace': '''#include "telewhite/telewhite_archive.h"
#include "telewhite/telewhite_clone.h"''',
            },
            {
                'file': PEER_MENU,
                'find': '''Telewhite::AddExcludeChatAction(_controller, _peer, _addAction);''',
                'replace': '''Telewhite::AddExcludeChatAction(_controller, _peer, _addAction);
		Telewhite::AddCloneChatAction(_controller, _peer, _addAction);''',
            },
        ],
    },
]

_known = {feature['id'] for feature in telewhite_patch.FEATURES}
telewhite_patch.FEATURES.extend(
    feature for feature in FEATURES
    if feature['pieces'] and feature['id'] not in _known)


if __name__ == '__main__':
    arguments = sys.argv[1:]
    root = os.path.dirname(os.path.dirname(os.path.dirname(
        os.path.abspath(__file__))))
    if '--root' in arguments:
        root = arguments[arguments.index('--root') + 1]
    sys.exit(0 if telewhite_patch.run(
        root,
        check=('--check' in arguments)) else 1)
