'''
This file is part of Telewhite, a fork of Telegram Desktop.

For license and copyright information please follow this link:
https://github.com/telegramdesktop/tdesktop/blob/master/LEGAL

Batch 47: the "News" tab. The posts of the channels of the chats list
in one feed, the newest on top, built on the client: no Premium, no
recommendations. The feed is a section of its own on the list of the
messages (telewhite_news.cpp), it is opened from the main menu and has
a toggle of its own, on by default.
See telewhite_patch.py for the format and docs/TELEWHITE_BATCH_47.md.
'''
import os
import sys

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

CMAKE = 'Telegram/CMakeLists.txt'
MAIN_MENU = 'Telegram/SourceFiles/window/window_main_menu.cpp'
MESSAGE = 'Telegram/SourceFiles/history/view/history_view_message.cpp'
SETTINGS = 'Telegram/SourceFiles/telewhite/telewhite_settings.cpp'


def _edit(feature_id, name, old, new):
    '''Changes the text an older piece puts into the file.'''
    for feature in telewhite_patch.FEATURES:
        if feature['id'] != feature_id:
            continue
        for piece in feature['pieces']:
            if piece['file'].endswith(name) and old in piece['replace']:
                if piece['replace'].count(old) != 1:
                    break
                piece['replace'] = piece['replace'].replace(old, new)
                return
    raise RuntimeError(
        'Telewhite batch 47: no text to edit in ' + feature_id
        + ' (' + name + '): ' + old[:60])


# The mod: the "News" tab is on by default and isn't counted in the
# banner of the mods.
_edit(
    'profile-backdrop',
    'telewhite_mods.h',
    '''	ProfileIos, // The profile as in Telegram for iOS.''',
    '''	ProfileIos, // The profile as in Telegram for iOS.
	NewsFeed, // The posts of the channels in one feed.''')
_edit(
    'profile-backdrop',
    'telewhite_mods.cpp',
    '''	case Mod::ProfileIos: return "telewhite-profile-ios";''',
    '''	case Mod::ProfileIos: return "telewhite-profile-ios";
	case Mod::NewsFeed: return "telewhite-news-feed";''')
_edit(
    'profile-backdrop',
    'telewhite_mods.cpp',
    '''	case Mod::ProfileIos:
	case Mod::UnlimitedSearch:''',
    '''	case Mod::ProfileIos:
	case Mod::NewsFeed:
	case Mod::UnlimitedSearch:''')
_edit(
    'profile-backdrop',
    'telewhite_mods.cpp',
    '''	case Mod::ProfileIos:
	case Mod::GlassUi: return false;''',
    '''	case Mod::ProfileIos:
	case Mod::NewsFeed:
	case Mod::GlassUi: return false;''')

FEATURES = [
    {
        'id': 'news-feed',
        'title': 'the "News" tab: the posts of the channels in one feed',
        'pieces': [
            {
                'file': CMAKE,
                'find': r'''    telewhite/telewhite_mods_preview.h
    telewhite/telewhite_now_playing.cpp''',
                'replace': r'''    telewhite/telewhite_mods_preview.h
    telewhite/telewhite_news.cpp
    telewhite/telewhite_news.h
    telewhite/telewhite_now_playing.cpp''',
            },
            {
                'file': MAIN_MENU,
                'find': r'''#include "window/window_main_menu.h"''',
                'replace': r'''#include "window/window_main_menu.h"

#include "telewhite/telewhite_news.h"''',
            },
            {
                'file': MAIN_MENU,
                'find': r'''		addAction(
			tr::lng_saved_messages(),
			{ &st::menuIconSavedMessages }
		)->setClickedCallback([=] {
			controller->showPeerHistory(controller->session().user());
		});''',
                'replace': r'''		addAction(
			tr::lng_saved_messages(),
			{ &st::menuIconSavedMessages }
		)->setClickedCallback([=] {
			controller->showPeerHistory(controller->session().user());
		});
		if (Telewhite::NewsShown()) {
			// Telewhite: the posts of the channels in one feed.
			addAction(
				rpl::single(u"Новости"_q),
				{ &st::menuIconArticle }
			)->setClickedCallback([=] {
				controller->showSection(
					Telewhite::MakeNewsMemento(&controller->session()));
			});
		}''',
            },
            {
                'file': MESSAGE,
                'find': r'''#include "history/view/history_view_message.h"''',
                'replace': r'''#include "history/view/history_view_message.h"

#include "telewhite/telewhite_news.h"''',
            },
            {
                'file': MESSAGE,
                'find': r'''bool Message::hasFromPhoto() const {
	if (isHidden()) {
		return false;
	}''',
                'replace': r'''bool Message::hasFromPhoto() const {
	if (isHidden()) {
		return false;
	}
	if (Telewhite::IsNewsList(delegate().get())) {
		// Telewhite: a post of the news feed has the userpic of its
		// channel, the posts of many channels are mixed there.
		return data()->isPost();
	}''',
            },
            {
                'file': SETTINGS,
                'find': r'''	case Group::Premium:
		result.push_back(ModToggleText(
			u"telewhite/premium/unlimited-search"_q,''',
                'replace': r'''	case Group::Premium:
		result.push_back(ModToggleText(
			u"telewhite/premium/news"_q,
			u"Вкладка «Новости»"_q,
			Mod::NewsFeed,
			Scene::TranslateChats,
			{ u"новости"_q, u"лента"_q, u"каналы"_q, u"news"_q, u"feed"_q }));
		result.back().preview = false;
		result.back().about = u"Посты ваших каналов одной лентой, новые сверху: пункт «Новости» в\u00A0левом меню. Premium не\u00A0нужен, лента собирается на\u00A0этом компьютере. Каналы из\u00A0архива в\u00A0ленту не\u00A0попадают, посты в\u00A0ленте не\u00A0помечаются прочитанными. Стрелка справа от\u00A0поста открывает его в\u00A0канале."_q;
		result.push_back(ModToggleText(
			u"telewhite/premium/unlimited-search"_q,''',
            },
            {
                'file': SETTINGS,
                'find': r'''	AddPinsInfo(builder);
	take(u"premium/unlimited-search"_q);''',
                'replace': r'''	AddPinsInfo(builder);
	take(u"premium/news"_q);
	take(u"premium/unlimited-search"_q);''',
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
