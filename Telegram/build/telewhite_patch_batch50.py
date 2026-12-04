'''
This file is part of Telewhite, a fork of Telegram Desktop.

For license and copyright information please follow this link:
https://github.com/telegramdesktop/tdesktop/blob/master/LEGAL

Batch 50: after the build 61. A reply sent "offline" through the
scheduled messages reports the chat as read. Channels are read as usual
in the ghost mode, groups may be too, a toggle for each. Channels can be
hidden from the news. "Translate" is in the menu of any message, the
translation of a chat is offered by one foreign message and leaves the
messages in the languages of the user as they are.
See telewhite_patch.py for the format and docs/TELEWHITE_BATCH_50.md.
'''
import os
import sys

import telewhite_patch
import telewhite_patch_batch49
from telewhite_patch_batch48 import _edit, _place

API_COMMON = 'Telegram/SourceFiles/api/api_common.h'
APIWRAP = 'Telegram/SourceFiles/apiwrap.cpp'
HISTORIES = 'Telegram/SourceFiles/data/data_histories.cpp'
REPLIES = 'Telegram/SourceFiles/data/data_replies_list.cpp'
MENU = 'Telegram/SourceFiles/history/view/history_view_context_menu.cpp'
TRACKER = (
    'Telegram/SourceFiles/history/view/'
    'history_view_translate_tracker.cpp')
TRANSLATE_BOX = 'Telegram/SourceFiles/boxes/translate_box.cpp'
MODS = 'Telegram/SourceFiles/telewhite/telewhite_mods.cpp'
MODS_H = 'Telegram/SourceFiles/telewhite/telewhite_mods.h'
NEWS = 'Telegram/SourceFiles/telewhite/telewhite_news.cpp'
SETTINGS = 'Telegram/SourceFiles/telewhite/telewhite_settings.cpp'
TWEAKS = 'Telegram/SourceFiles/telewhite/telewhite_tweaks.cpp'

# The mods. Groups stay unread in the ghost mode unless the toggle is
# turned on, channels are read: nobody sees who has read a post.
_edit(
    MODS_H,
    r'''ProfileTint, // The color of a profile over its whole page.''',
    r'''ProfileTint, // The color of a profile over its whole page.
	GhostReadGroups, // The ghost mode reads the groups as usual.
	GhostReadChannels, // The ghost mode reads the channels as usual.
	TranslateSmart, // "Translate" for any text, a chat by one message.''')
_edit(
    MODS,
    r'''case Mod::ProfileTint: return "telewhite-profile-tint";''',
    r'''case Mod::ProfileTint: return "telewhite-profile-tint";
	case Mod::GhostReadGroups: return "telewhite-ghost-read-groups";
	case Mod::GhostReadChannels: return "telewhite-ghost-read-channels";
	case Mod::TranslateSmart: return "telewhite-translate-smart";''')
_edit(
    MODS,
    r'''case Mod::ProfileTint:
	case Mod::UnlimitedSearch:''',
    r'''case Mod::ProfileTint:
	case Mod::GhostReadChannels:
	case Mod::TranslateSmart:
	case Mod::UnlimitedSearch:''')
_edit(
    MODS,
    r'''case Mod::ProfileTint:
	case Mod::GlassUi: return false;''',
    r'''case Mod::ProfileTint:
	case Mod::GhostReadGroups:
	case Mod::GhostReadChannels:
	case Mod::TranslateSmart:
	case Mod::GlassUi: return false;''')

READ = []
_place(
    READ,
    MODS_H,
    r'''class HistoryItem;''',
    r'''class HistoryItem;
class PeerData;''')
_place(
    READ,
    MODS_H,
    r'''[[nodiscard]] bool SkipContentsRead(not_null<HistoryItem*> item);''',
    r'''[[nodiscard]] bool SkipContentsRead(not_null<HistoryItem*> item);

// Batch 50: whether the ghost mode keeps the chat unread for the server.
// Groups and channels may be read as usual, a toggle for each.
[[nodiscard]] bool GhostReadIn(not_null<PeerData*> peer);''')
_place(
    READ,
    MODS,
    r'''#include "data/data_media_types.h"''',
    r'''#include "data/data_media_types.h"
#include "data/data_peer.h"''')
_place(
    READ,
    MODS,
    r'''	if (!Enabled(Mod::GhostRead) || !item->isIncomingUnreadMedia()) {
		return false;
	}
	const auto media = item->media();
	return !media || !media->ttlSeconds();
}''',
    r'''	if (!item->isIncomingUnreadMedia()
		|| !GhostReadIn(item->history()->peer)) {
		return false;
	}
	const auto media = item->media();
	return !media || !media->ttlSeconds();
}

bool GhostReadIn(not_null<PeerData*> peer) {
	if (!Enabled(Mod::GhostRead)) {
		return false;
	} else if (peer->isBroadcast()) {
		return !Enabled(Mod::GhostReadChannels);
	} else if (peer->isChat() || peer->isMegagroup()) {
		return !Enabled(Mod::GhostReadGroups);
	}
	return true;
}''')
_place(
    READ,
    HISTORIES,
    r'''	if (Telewhite::Enabled(Telewhite::Mod::GhostRead)) {
		state.sentReadTill = 0;''',
    r'''	if (Telewhite::GhostReadIn(history->peer)) {
		state.sentReadTill = 0;''')
_place(
    READ,
    HISTORIES,
    r'''	if (Telewhite::Enabled(Telewhite::Mod::GhostRead)) {
		return;
	}''',
    r'''	if (Telewhite::GhostReadIn(item->history()->peer)) {
		return;
	}''')
_place(
    READ,
    REPLIES,
    r'''	if (Telewhite::Enabled(Telewhite::Mod::GhostRead)) {
		return;
	}''',
    r'''	if (Telewhite::GhostReadIn(_history->peer)) {
		return;
	}''')

# A message sent through the scheduled ones skips the block of the
# sending that reads the chat, so "read on reply" didn't work with it.
_place(
    READ,
    API_COMMON,
    r'''	bool generateLocal = true;
	MsgId replaceMediaOf = 0;''',
    r'''	bool generateLocal = true;
	MsgId replaceMediaOf = 0;

	// Telewhite, batch 50: sent through the scheduled messages by the
	// ghost mode, see Telewhite::ApplyGhostSchedule().
	bool telewhiteGhostScheduled = false;''')
_place(
    READ,
    TWEAKS,
    r'''	action.options.scheduled = base::unixtime::now()
		+ TimeId(delays[index]);''',
    r'''	action.options.scheduled = base::unixtime::now()
		+ TimeId(delays[index]);
	action.telewhiteGhostScheduled = true;''')
_place(
    READ,
    APIWRAP,
    r'''		action.history->getReadyFor(ShowAtTheEndMsgId);
	}
	_sendActions.fire_copy(action);''',
    r'''		action.history->getReadyFor(ShowAtTheEndMsgId);
	} else if (action.telewhiteGhostScheduled
		&& Telewhite::Enabled(Telewhite::Mod::GhostRead)
		&& Telewhite::Enabled(Telewhite::Mod::GhostReadOnReply)) {
		// Telewhite, batch 50: a reply sent "offline" through the
		// scheduled messages reports the chat as read as well.
		const auto topicRootId = action.replyTo.topicRootId;
		const auto topic = topicRootId
			? action.history->peer->forumTopicFor(topicRootId)
			: nullptr;
		const auto monoforumPeerId = action.replyTo.monoforumPeerId;
		const auto sublist = monoforumPeerId
			? action.history->peer->monoforumSublistFor(monoforumPeerId)
			: nullptr;
		if (topic) {
			Telewhite::SendReadReceipt(topic);
		} else if (sublist && sublist->parentChat()) {
			Telewhite::SendReadReceipt(sublist);
		} else {
			Telewhite::SendReadReceipt(action.history);
		}
	}
	_sendActions.fire_copy(action);''')

# The settings of the ghost mode.
_place(
    READ,
    SETTINGS,
    r'''		result.back().sub = true;
		result.back().shown = EnabledValue(Mod::GhostRead);''',
    r'''		result.back().sub = true;
		result.back().shown = EnabledValue(Mod::GhostRead);
		result.push_back(ModToggleText(
			u"telewhite/ghost/read-groups"_q,
			u"Читать группы как обычно"_q,
			Mod::GhostReadGroups,
			Scene::GhostRead,
			{ u"прочитано"_q, u"группы"_q, u"groups"_q }));
		result.back().sub = true;
		result.back().preview = false;
		result.back().shown = EnabledValue(Mod::GhostRead);
		result.back().about = u"В\u00A0группах прочтение уходит на\u00A0сервер как обычно: счётчики непрочитанного не\u00A0копятся, после перезапуска видно, где вы\u00A0остановились. «Не\u00A0читать» остаётся для личных чатов. В\u00A0небольших группах участники видят, кто прочитал сообщение."_q;
		result.push_back(ModToggleText(
			u"telewhite/ghost/read-channels"_q,
			u"Читать каналы как обычно"_q,
			Mod::GhostReadChannels,
			Scene::GhostRead,
			{ u"прочитано"_q, u"каналы"_q, u"channels"_q }));
		result.back().sub = true;
		result.back().preview = false;
		result.back().shown = EnabledValue(Mod::GhostRead);
		result.back().about = u"В\u00A0каналах прочтение уходит на\u00A0сервер как обычно, счётчики непрочитанного не\u00A0копятся. Кто именно прочитал пост, в\u00A0канале не\u00A0видит никто."_q;''')
_place(
    READ,
    SETTINGS,
    r'''	take(u"ghost/read-on-reply"_q);''',
    r'''	take(u"ghost/read-on-reply"_q);
	take(u"ghost/read-groups"_q);
	take(u"ghost/read-channels"_q);''')

# The news: the hidden channels.
NEWS_PIECES = []
_place(
    NEWS_PIECES,
    NEWS,
    r'''#include "telewhite/telewhite_mods.h"
#include "base/timer.h"''',
    r'''#include "telewhite/telewhite_mods.h"
#include "base/timer.h"
#include "core/application.h"
#include "core/core_settings.h"
#include "lang/lang_keys.h"
#include "ui/layers/generic_box.h"
#include "ui/widgets/buttons.h"
#include "ui/widgets/checkbox.h"
#include "ui/widgets/labels.h"
#include "ui/widgets/popup_menu.h"
#include "styles/style_boxes.h"
#include "styles/style_layers.h"
#include "styles/style_menu_icons.h"''')
_place(
    NEWS_PIECES,
    NEWS,
    r'''std::vector<const HistoryView::ElementDelegate*> NewsLists;''',
    r'''std::vector<const HistoryView::ElementDelegate*> NewsLists;

// Batch 50: the channels hidden from the feed, a list for each account.
[[nodiscard]] std::string HiddenKey(not_null<Main::Session*> session) {
	return "telewhite-news-hidden-"
		+ std::to_string(session->userId().bare);
}

[[nodiscard]] auto HiddenCache()
-> base::flat_map<uint64, base::flat_set<uint64>> & {
	static auto result = base::flat_map<uint64, base::flat_set<uint64>>();
	return result;
}

[[nodiscard]] rpl::event_stream<> &HiddenChanges() {
	static auto result = rpl::event_stream<>();
	return result;
}

[[nodiscard]] const base::flat_set<uint64> &Hidden(
		not_null<Main::Session*> session) {
	auto &cache = HiddenCache();
	const auto userId = session->userId().bare;
	if (const auto i = cache.find(userId); i != end(cache)) {
		return i->second;
	}
	auto ids = base::flat_set<uint64>();
	const auto serialized = Core::App().settings().readPref<QByteArray>(
		HiddenKey(session));
	for (const auto &part : serialized.split(',')) {
		auto ok = false;
		const auto id = part.toULongLong(&ok);
		if (ok && id) {
			ids.emplace(uint64(id));
		}
	}
	return cache.emplace(userId, std::move(ids)).first->second;
}

void SaveHidden(
		not_null<Main::Session*> session,
		base::flat_set<uint64> ids) {
	auto parts = QByteArrayList();
	for (const auto value : ids) {
		parts.push_back(QByteArray::number(qulonglong(value)));
	}
	Core::App().settings().writePref<QByteArray>(
		HiddenKey(session),
		parts.join(','));
	Core::App().saveSettingsDelayed();
	HiddenCache()[session->userId().bare] = std::move(ids);
	HiddenChanges().fire({});
}

[[nodiscard]] uint64 HiddenId(not_null<PeerData*> peer) {
	return uint64(SerializePeerId(peer->id));
}

[[nodiscard]] bool HiddenPeer(not_null<PeerData*> peer) {
	return Hidden(&peer->session()).contains(HiddenId(peer));
}''')
_place(
    NEWS_PIECES,
    NEWS,
    r'''	void rescan();
	[[nodiscard]] Data::MessagesSlice slice(''',
    r'''	void rescan();
	void reset();
	[[nodiscard]] Data::MessagesSlice slice(''')
_place(
    NEWS_PIECES,
    NEWS,
    r'''		int requests = 0;
		bool requested = false;''',
    r'''		int requests = 0;
		mtpRequestId requestId = 0;
		bool requested = false;''')
_place(
    NEWS_PIECES,
    NEWS,
    r'''		if (!folder) {
			rescan();
		}
	}, _lifetime);''',
    r'''		if (!folder) {
			rescan();
		}
	}, _lifetime);

	// Batch 50: the feed is collected again without the hidden channels.
	HiddenChanges().events(
	) | rpl::on_next([=] {
		reset();
	}, _lifetime);''')
_place(
    NEWS_PIECES,
    NEWS,
    r'''			if (history->peer->isBroadcast()) {
				addChannel(history);''',
    r'''			if (history->peer->isBroadcast()
				&& !HiddenPeer(history->peer)) {
				addChannel(history);''')
_place(
    NEWS_PIECES,
    NEWS,
    r'''	if (!peer->isBroadcast() || !item->isRegular()) {
		return;
	}''',
    r'''	if (!peer->isBroadcast() || !item->isRegular() || HiddenPeer(peer)) {
		return;
	}''')
_place(
    NEWS_PIECES,
    NEWS,
    r'''	_api.request(MTPmessages_GetHistory(
		peer->input(),''',
    r'''	channel.requestId = _api.request(MTPmessages_GetHistory(
		peer->input(),''')
_place(
    NEWS_PIECES,
    NEWS,
    r'''	object_ptr<Profile::BackButton> _back;
	bool _animatingMode = false;''',
    r'''	object_ptr<Profile::BackButton> _back;
	object_ptr<Ui::LinkButton> _channels;
	bool _animatingMode = false;''')
_place(
    NEWS_PIECES,
    NEWS,
    r'''NewsBar::NewsBar(
	QWidget *parent,
	not_null<Window::SessionController*> controller)
: RpWidget(parent)
, _controller(controller)
, _back(this) {
	_back->moveToLeft(0, 0);''',
    r'''void NewsFeed::reset() {
	for (const auto &channel : _channels) {
		if (channel.requested) {
			_api.request(channel.requestId).cancel();
		}
	}
	_timer.cancel();
	_channels.clear();
	_indices.clear();
	_known.clear();
	_shownAfter = kNewsUnknownDate;
	_requestsActive = 0;
	_nextRequestTime = 0;
	_demand = false;
	rescan();
	if (_channels.empty()) {
		// With channels the scan itself tells about the new feed.
		_updates.fire({});
	}
}

NewsBar::NewsBar(
	QWidget *parent,
	not_null<Window::SessionController*> controller)
: RpWidget(parent)
, _controller(controller)
, _back(this)
, _channels(this, u"Каналы"_q) {
	// Batch 50: the channels of the feed, any of them can be hidden.
	_channels->setClickedCallback([=] {
		_controller->show(Box(NewsChannelsBox, &_controller->session()));
	});
	_back->moveToLeft(0, 0);''')
_place(
    NEWS_PIECES,
    NEWS,
    r'''	_back->resizeToWidth(newWidth);
	_back->moveToLeft(0, 0);
	return _back->height();''',
    r'''	_back->resizeToWidth(newWidth);
	_back->moveToLeft(0, 0);
	_channels->moveToRight(
		st::boxRowPadding.right(),
		(_back->height() - _channels->height()) / 2,
		newWidth);
	return _back->height();''')
_place(
    NEWS_PIECES,
    NEWS,
    r'''bool IsNewsList(const HistoryView::ElementDelegate *delegate) {
	return ranges::contains(NewsLists, delegate);
}''',
    r'''bool IsNewsList(const HistoryView::ElementDelegate *delegate) {
	return ranges::contains(NewsLists, delegate);
}

rpl::producer<> NewsHiddenChanges() {
	return HiddenChanges().events();
}

QString NewsChannelsText(not_null<Main::Session*> session) {
	const auto count = int(Hidden(session).size());
	return count
		? u"Скрыто: %1"_q.arg(count)
		: u"Все каналы"_q;
}

void NewsChannelsBox(
		not_null<Ui::GenericBox*> box,
		not_null<Main::Session*> session) {
	box->setTitle(rpl::single(u"Каналы в\u00A0ленте"_q));
	auto channels = std::vector<not_null<PeerData*>>();
	const auto list = session->data().chatsList();
	for (const auto &row : list->indexed()->all()) {
		if (const auto history = row->history()) {
			if (history->peer->isBroadcast()) {
				channels.push_back(history->peer);
			}
		}
	}
	if (channels.empty()) {
		box->addRow(object_ptr<Ui::FlatLabel>(
			box,
			u"В\u00A0списке чатов нет каналов."_q,
			st::boxLabel));
		box->addButton(tr::lng_box_ok(), [=] { box->closeBox(); });
		return;
	}
	box->addRow(
		object_ptr<Ui::FlatLabel>(
			box,
			u"Посты отмеченных каналов идут в\u00A0«Новости». Снимите галочку, чтобы убрать канал из\u00A0ленты: в\u00A0списке чатов он\u00A0останется."_q,
			st::boxLabel),
		st::boxRowPadding + style::margins(
			0,
			0,
			0,
			st::boxOptionListSkip));
	const auto &hidden = Hidden(session);
	const auto checks = box->lifetime().make_state<
		std::vector<std::pair<not_null<PeerData*>, not_null<Ui::Checkbox*>>>>();
	for (const auto &peer : channels) {
		const auto checkbox = box->addRow(
			object_ptr<Ui::Checkbox>(
				box,
				peer->name(),
				!hidden.contains(HiddenId(peer)),
				st::defaultBoxCheckbox),
			st::boxRowPadding + style::margins(
				0,
				0,
				0,
				st::boxOptionListSkip));
		checks->emplace_back(peer, checkbox);
	}
	box->addButton(tr::lng_settings_save(), [=] {
		// A hidden channel that is not in the chats list now stays hidden.
		auto ids = Hidden(session);
		auto changed = false;
		for (const auto &[peer, checkbox] : *checks) {
			const auto id = HiddenId(peer);
			const auto was = ids.contains(id);
			const auto now = !checkbox->checked();
			if (was == now) {
				continue;
			}
			changed = true;
			if (now) {
				ids.emplace(id);
			} else {
				ids.remove(id);
			}
		}
		if (changed) {
			SaveHidden(session, std::move(ids));
		}
		box->closeBox();
	});
	box->addButton(tr::lng_cancel(), [=] { box->closeBox(); });
}

void AddNewsChannelAction(
		not_null<Ui::PopupMenu*> menu,
		const HistoryView::ElementDelegate *delegate,
		not_null<Window::SessionController*> controller,
		not_null<HistoryItem*> item) {
	const auto peer = item->history()->peer;
	if (!IsNewsList(delegate) || !peer->isBroadcast()) {
		return;
	}
	const auto window = base::make_weak(controller);
	menu->addAction(u"Убрать канал из\u00A0новостей"_q, [=] {
		const auto session = &peer->session();
		auto ids = Hidden(session);
		ids.emplace(HiddenId(peer));
		SaveHidden(session, std::move(ids));
		if (const auto strong = window.get()) {
			strong->showToast(
				u"Канал убран из\u00A0новостей. Вернуть: «Каналы» в\u00A0шапке ленты."_q);
		}
	}, &st::menuIconRemove);
}''')
_place(
    NEWS_PIECES,
    MENU,
    r'''#include "telewhite/telewhite_message_details.h"''',
    r'''#include "telewhite/telewhite_message_details.h"
#include "telewhite/telewhite_news.h"''')
_place(
    NEWS_PIECES,
    MENU,
    r'''		Telewhite::AddEditHistoryAction(result, list->controller(), item);''',
    r'''		Telewhite::AddNewsChannelAction(
			result,
			list.get(),
			list->controller(),
			item);
		Telewhite::AddEditHistoryAction(result, list->controller(), item);''')
_place(
    NEWS_PIECES,
    SETTINGS,
    r'''#include "telewhite/telewhite_mods_preview.h"''',
    r'''#include "telewhite/telewhite_mods_preview.h"
#include "telewhite/telewhite_news.h"''')
_place(
    NEWS_PIECES,
    SETTINGS,
    r'''	take(u"premium/news"_q);''',
    r'''	take(u"premium/news"_q);
	{
		// Batch 50: the channels hidden from the feed.
		const auto controller = builder.controller();
		const auto session = builder.session();
		const auto title = u"Каналы в\u00A0ленте"_q;
		const auto &rowSt = HelpRowStyle(true);
		const auto channels = builder.addButton({
			.id = u"telewhite/premium/news-channels"_q,
			.title = rpl::single(title),
			.st = &rowSt,
			.label = rpl::single(rpl::empty) | rpl::then(
				NewsHiddenChanges()
			) | rpl::map([=] {
				return NewsChannelsText(session);
			}),
			.onClick = [=] {
				controller->show(Box(NewsChannelsBox, session));
			},
			.keywords = { u"новости"_q, u"каналы"_q, u"лента"_q },
			.shown = EnabledValue(Mod::NewsFeed),
		});
		if (channels) {
			AddNestedRail(channels);
		}
		AttachLabelHelp(channels, rowSt, [=] {
			ShowHelp(
				controller,
				rpl::single(title),
				u"Какие каналы попадают в\u00A0«Новости». Снимите галочку у\u00A0магазинов и\u00A0прочих каналов, которые забивают ленту: в\u00A0списке чатов они останутся. То\u00A0же делает «Убрать канал из\u00A0новостей» в\u00A0меню поста и\u00A0ссылка «Каналы» в\u00A0шапке ленты."_q);
		});
	}''')

# The translation.
TRANSLATE = []
_place(
    TRANSLATE,
    TRANSLATE_BOX,
    r'''#include "boxes/translate_box_content.h"''',
    r'''#include "boxes/translate_box_content.h"
#include "telewhite/telewhite_mods.h"''')
_place(
    TRANSLATE,
    TRANSLATE_BOX,
    r'''	if (!Core::App().settings().translateButtonEnabled()) {
		return true;
	}
	constexpr auto kFirstChunk = size_t(100);''',
    r'''	// Telewhite, batch 50: "Translate" is in the menu of any message
	// with a text, whatever its language is recognized as.
	const auto telewhiteAlways = Telewhite::Enabled(
		Telewhite::Mod::TranslateSmart);
	if (!telewhiteAlways
		&& !Core::App().settings().translateButtonEnabled()) {
		return true;
	}
	constexpr auto kFirstChunk = size_t(100);''')
_place(
    TRANSLATE,
    TRANSLATE_BOX,
    r'''	if (!hasLetters) {
		return true;
	}
#ifndef TDESKTOP_DISABLE_SPELLCHECK''',
    r'''	if (!hasLetters) {
		return true;
	} else if (telewhiteAlways) {
		return false;
	}
#ifndef TDESKTOP_DISABLE_SPELLCHECK''')
_place(
    TRANSLATE,
    TRACKER,
    r'''#include "telewhite/telewhite_mods.h"''',
    r'''#include "telewhite/telewhite_mods.h"
#include "telewhite/telewhite_translate_smart.h"''')
_place(
    TRANSLATE,
    TRACKER,
    r'''constexpr auto kRequestCountLimit = 20;''',
    r'''constexpr auto kRequestCountLimit = 20;

// Telewhite, batch 50: the language of a text for the translation of
// the chat, see telewhite_translate_smart.h.
[[nodiscard]] LanguageId TelewhiteRecognize(const QString &text) {
	const auto recognized = Platform::Language::Recognize(text);
	return Telewhite::Enabled(Telewhite::Mod::TranslateSmart)
		? Telewhite::TranslateLanguage(
			text,
			recognized,
			Core::App().settings().skipTranslationLanguages())
		: recognized;
}''')
_place(
    TRANSLATE,
    TRACKER,
    r'''	if (item->translationShowRequiresCheck(_bunchTranslatedTo)) {
		_switchTranslations[item] = _bunchTranslatedTo;
	}
	if (!skipDependencies) {''',
    r'''	if (!skipDependencies) {''')
_place(
    TRANSLATE,
    TRACKER,
    r'''	const auto id = item->fullId();
	const auto i = _itemsForRecognize.find(id);
	if (i != end(_itemsForRecognize)) {
		i->second.generation = _generation;
		return true;
	}
	const auto &text = item->originalText().text;
	_itemsForRecognize.emplace(id, ItemForRecognize{
		.generation = _generation,
		.id = (_trackingLanguage.current()
			? Platform::Language::Recognize(text)
			: MaybeLanguageId{ text }),
	});
	++_addedInBunch;
	return true;''',
    r'''	// Telewhite, batch 50: the language is known before the message is
	// switched to its translation: in a translated chat the messages in
	// the languages of the user stay as they are.
	const auto id = item->fullId();
	auto i = _itemsForRecognize.find(id);
	if (i != end(_itemsForRecognize)) {
		i->second.generation = _generation;
	} else {
		const auto &text = item->originalText().text;
		i = _itemsForRecognize.emplace(id, ItemForRecognize{
			.generation = _generation,
			.id = (_trackingLanguage.current()
				? TelewhiteRecognize(text)
				: MaybeLanguageId{ text }),
		}).first;
		++_addedInBunch;
	}
	const auto telewhiteLanguage = std::get_if<LanguageId>(&i->second.id);
	const auto telewhiteOwn = _bunchTranslatedTo
		&& telewhiteLanguage
		&& Telewhite::Enabled(Telewhite::Mod::TranslateSmart)
		&& Telewhite::TranslateOwn(
			*telewhiteLanguage,
			Core::App().settings().skipTranslationLanguages());
	if (!telewhiteOwn
		&& item->translationShowRequiresCheck(_bunchTranslatedTo)) {
		_switchTranslations[item] = _bunchTranslatedTo;
	}
	return true;''')
_place(
    TRANSLATE,
    TRACKER,
    r'''			entry.id = Platform::Language::Recognize(*text);''',
    r'''			entry.id = TelewhiteRecognize(*text);''')
_place(
    TRANSLATE,
    TRACKER,
    r'''	if (count < kEnoughForTranslation) {
		// Don't change offer by small amount of messages.''',
    r'''	if (Telewhite::Enabled(Telewhite::Mod::TranslateSmart)) {
		// Telewhite, batch 50: one message in a foreign language is
		// enough to offer the translation. The offer stays while the
		// chat is open, so the bar doesn't jump on scrolling, it goes
		// only when its language becomes one of the user.
		const auto offered = _history->translateOfferedFrom();
		if (translatable > 0) {
			_history->translateOfferFrom(
				ranges::max_element(languages, ranges::less(), p)->first);
		} else if (offered && ranges::contains(skip, offered)) {
			_history->translateOfferFrom({});
		}
	} else if (count < kEnoughForTranslation) {
		// Don't change offer by small amount of messages.''')
_place(
    TRANSLATE,
    SETTINGS,
    r'''#include "ui/boxes/choose_font_box.h"''',
    r'''#include "boxes/translate_box.h"
#include "ui/boxes/choose_font_box.h"
#include "ui/boxes/choose_language_box.h"''')
_place(
    TRANSLATE,
    SETTINGS,
    r'''			.keywords = { u"перевод"_q, u"перевести"_q, u"translate"_q },
		});''',
    r'''			.keywords = { u"перевод"_q, u"перевести"_q, u"translate"_q },
		});
		result.push_back(ModToggleText(
			u"telewhite/premium/translate-smart"_q,
			u"Перевод всегда под рукой"_q,
			Mod::TranslateSmart,
			Scene::TranslateChats,
			{ u"перевод"_q, u"перевести"_q, u"язык"_q, u"translate"_q }));
		result.back().preview = false;
		result.back().about = u"«Перевести» есть в\u00A0меню любого сообщения с\u00A0текстом, даже если язык распознан как ваш. Панель «Перевести» над чатом появляется, когда в\u00A0нём встретилось хотя\u00A0бы одно сообщение на\u00A0чужом языке, и\u00A0остаётся, пока чат открыт. В\u00A0переведённом чате сообщения на\u00A0ваших языках остаются как есть. Чужой язык определяется по\u00A0алфавиту: короткие реплики вроде «ok», ссылки и\u00A0названия панель не\u00A0вызывают. Свои языки и\u00A0язык перевода выбираются двумя строками ниже."_q;''')
_place(
    TRANSLATE,
    SETTINGS,
    r'''	take(u"premium/translate"_q);''',
    r'''	take(u"premium/translate"_q);
	take(u"premium/translate-smart"_q);
	{
		// Batch 50: the language to translate to and the languages of
		// the user, the same settings as in the language settings.
		const auto controller = builder.controller();
		const auto &rowSt = HelpRowStyle(false);
		const auto toTitle = u"Переводить на"_q;
		const auto to = builder.addButton({
			.id = u"telewhite/premium/translate-to"_q,
			.title = rpl::single(toTitle),
			.st = &rowSt,
			.label = Core::App().settings().translateToValue(
			) | rpl::map([](LanguageId id) {
				return Ui::LanguageName(id);
			}),
			.onClick = [=] {
				controller->show(Ui::ChooseTranslateToBox(
					Core::App().settings().translateTo(),
					[](LanguageId) {}));
			},
			.keywords = { u"перевод"_q, u"язык"_q, u"language"_q },
		});
		AttachLabelHelp(to, rowSt, [=] {
			ShowHelp(
				controller,
				rpl::single(toTitle),
				u"Язык, на\u00A0который переводятся сообщения и\u00A0чаты. По\u00A0умолчанию это язык интерфейса: если интерфейс английский, а\u00A0читаете вы\u00A0по-русски, выберите здесь русский."_q);
		});
		const auto ownTitle = u"Мои языки, их\u00A0не\u00A0переводить"_q;
		const auto own = builder.addButton({
			.id = u"telewhite/premium/translate-own"_q,
			.title = rpl::single(ownTitle),
			.st = &rowSt,
			.label = Core::App().settings().skipTranslationLanguagesValue(
			) | rpl::map([](const std::vector<LanguageId> &list) {
				auto names = QStringList();
				for (const auto &id : list) {
					names.push_back(Ui::LanguageName(id));
				}
				return names.join(u", "_q);
			}),
			.onClick = [=] {
				controller->show(Ui::EditSkipTranslationLanguages());
			},
			.keywords = { u"перевод"_q, u"язык"_q, u"language"_q },
		});
		AttachLabelHelp(own, rowSt, [=] {
			ShowHelp(
				controller,
				rpl::single(ownTitle),
				u"Сообщения на\u00A0этих языках считаются понятными: панель перевода из-за них не\u00A0появляется, в\u00A0переведённом чате они остаются как есть. По\u00A0умолчанию здесь язык интерфейса и\u00A0язык системы. Чтобы переводился английский, уберите его из\u00A0списка."_q);
		});
	}''')

FEATURES = [
    {
        'id': 'ghost-read-scope',
        'title': 'read on an offline reply, groups and channels apart',
        'pieces': READ,
    },
    {
        'id': 'news-channels',
        'title': 'channels can be hidden from the news',
        'pieces': NEWS_PIECES,
    },
    {
        'id': 'translate-smart',
        'title': 'translate any text, a chat by one foreign message',
        'pieces': TRANSLATE,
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
    ok = telewhite_patch.run(root, check=('--check' in arguments))
    sys.exit(0 if ok else 1)
