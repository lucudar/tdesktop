'''
This file is part of Telewhite, a fork of Telegram Desktop.

For license and copyright information please follow this link:
https://github.com/telegramdesktop/tdesktop/blob/master/LEGAL

Batch 70: what Wkn found on 12.12.2026.

"The snowfall in the chats" did nothing: with the "New chat view" option
a chat is another widget and the snow was made only for the old one.
The two snow switches are a choice now, one of them is on at a time.

"The old ones first" in the news only turned the same list upside
down. It is a feed of its own now: it is loaded from the start of the
period up and is opened at its top.

The bar of the news is a glass island as the header of a chat, the
posts go under it. In the new chat view the wallpaper was not painted
under the glass header, the island was made of the window color.
See telewhite_patch.py for the format and docs/TELEWHITE_BATCH_70.md.
'''
import os
import sys

import telewhite_patch
import telewhite_patch_batch69
from telewhite_patch_batch48 import _place

NEWS = 'Telegram/SourceFiles/telewhite/telewhite_news.cpp'
SNOWFALL = 'Telegram/SourceFiles/telewhite/telewhite_snowfall.cpp'
SNOWFALL_H = 'Telegram/SourceFiles/telewhite/telewhite_snowfall.h'
STALL_H = 'Telegram/SourceFiles/telewhite/telewhite_stall.h'
CHAT = 'Telegram/SourceFiles/history/view/history_view_chat_section.cpp'
BACK = 'Telegram/SourceFiles/profile/profile_back_button.cpp'

SNOW = []
FEED = []
BAR = []
WALL = []
HEADERS = []

# The snow of the chats for any section with a list of messages.

_place(
    SNOW,
    SNOWFALL_H,
    r'''void SetupChatSnowfall(
	not_null<Ui::RpWidget*> parent,
	rpl::producer<QRect> geometry);''',
    r'''void SetupChatSnowfall(
	not_null<Ui::RpWidget*> parent,
	rpl::producer<QRect> geometry);

// Batch 70: the same snow for a chat of the new chat view and for a
// topic, they are another widget.
void SetupChatSnowOnly(
	not_null<Ui::RpWidget*> parent,
	rpl::producer<QRect> geometry);''')

_place(
    SNOW,
    SNOWFALL,
    r'''void SetupGlassScroll(
		not_null<Ui::RpWidget*> section,
		not_null<Ui::ElasticScroll*> scroll) {''',
    r'''void SetupChatSnowOnly(
		not_null<Ui::RpWidget*> parent,
		rpl::producer<QRect> geometry) {
	const auto telewhiteArea = parent->lifetime().make_state<
		rpl::variable<QRect>>(std::move(geometry));
	// The snow doesn't fall over the glass header and bars.
	auto telewhiteInset = rpl::single(0) | rpl::then(
		GlassScrollInsetUpdates().events(
		) | rpl::filter([=](not_null<QWidget*> which) {
			return (which->parentWidget() == parent.get());
		}) | rpl::map([](not_null<QWidget*> which) {
			return GlassScrollInset(which.get());
		}));
	Ui::CreateChild<SnowOverlay>(
		parent.get(),
		rpl::combine(
			EnabledValue(Mod::SnowfallChats),
			EnabledValue(Mod::Snowfall)
		) | rpl::map([](bool chats, bool window) {
			return chats && !window;
		}),
		rpl::combine(
			telewhiteArea->value(),
			std::move(telewhiteInset)
		) | rpl::map([](QRect area, int top) {
			return area.marginsRemoved(QMargins(0, top, 0, 0));
		}));
}

void SetupGlassScroll(
		not_null<Ui::RpWidget*> section,
		not_null<Ui::ElasticScroll*> scroll) {''')

_place(
    SNOW,
    SNOWFALL,
    r'''void SetupSnowfall(not_null<Ui::RpWidget*> parent) {
	InstallCrashTrail();''',
    r'''void SetupSnowfall(not_null<Ui::RpWidget*> parent) {
	InstallCrashTrail();
	// Batch 70: one snow at a time, the two switches are a choice. With
	// both of them on the snow of the whole window hid the other one.
	if (Enabled(Mod::Snowfall) && Enabled(Mod::SnowfallChats)) {
		SetEnabled(Mod::Snowfall, false);
	}
	EnabledValue(
		Mod::SnowfallChats
	) | rpl::skip(1) | rpl::on_next([](bool enabled) {
		if (enabled && Enabled(Mod::Snowfall)) {
			SetEnabled(Mod::Snowfall, false);
		}
	}, parent->lifetime());
	EnabledValue(
		Mod::Snowfall
	) | rpl::skip(1) | rpl::on_next([](bool enabled) {
		if (enabled && Enabled(Mod::SnowfallChats)) {
			SetEnabled(Mod::SnowfallChats, false);
		}
	}, parent->lifetime());''')

_place(
    SNOW,
    CHAT,
    r'''Telewhite::SetupGlassScroll(this, _scroll.get());''',
    r'''Telewhite::SetupGlassScroll(this, _scroll.get());
	Telewhite::SetupChatSnowOnly(this, _scroll->geometryValue());''')

# The wallpaper under the glass header of the new chat view.

_place(
    WALL,
    CHAT,
    r'''const auto aboveHeight = _topBar->height();''',
    r'''// Telewhite, batch 70: the wallpaper is under the glass header as
	// well, the island was made of the window color there.
	const auto aboveHeight = (Telewhite::GlassScrollInset(_scroll.get()) > 0)
		? 0
		: _topBar->height();''')

# The feed that goes from the old posts to the new ones.

_place(
    FEED,
    NEWS,
    r'''MsgId oldestId = 0;
		TimeId oldestDate = 0;''',
    r'''MsgId oldestId = 0;
		TimeId oldestDate = 0;
		// Batch 70: the upper edge of the loaded posts, for the feed
		// that goes from the old posts to the new ones.
		MsgId newestId = 0;
		TimeId newestDate = 0;''')

_place(
    FEED,
    NEWS,
    r'''[[nodiscard]] int shownFrom() const;''',
    r'''[[nodiscard]] int shownFrom() const;
	[[nodiscard]] int shownTill() const;
	void prepare();''')

_place(
    FEED,
    NEWS,
    r'''TimeId _shownAfter = kNewsUnknownDate;''',
    r'''TimeId _shownAfter = kNewsUnknownDate;
	// Batch 70: "the old ones first" is a feed of its own. It is loaded
	// from the start of the period up, the posts below this date are
	// shown: no channel adds anything under them.
	TimeId _shownBefore = 0;
	TimeId _start = 0;
	bool _oldFirst = false;''')

_place(
    FEED,
    NEWS,
    r'''NewsSortChanges().events(
	) | rpl::on_next([=] {
		_updates.fire({});
	}, _lifetime);

	rescan();
}''',
    r'''NewsSortChanges().events(
	) | rpl::on_next([=] {
		// Batch 70: another order is another feed, and so is another
		// period of the feed that starts at the old posts.
		if ((_oldFirst != NewsSortNow().oldFirst) || _oldFirst) {
			reset();
		} else {
			_updates.fire({});
		}
	}, _lifetime);

	prepare();
	rescan();
}

void NewsFeed::prepare() {
	_oldFirst = NewsSortNow().oldFirst;
	_start = NewsPeriodStart();
	_shownBefore = 0;
}''')

_place(
    FEED,
    NEWS,
    r'''if (_channels.size() != was) {
		_updates.fire({});
	}
}''',
    r'''if (_oldFirst && !_channels.empty()) {
		// Batch 70: with no channel to ask the feed is ready at once.
		_shownBefore = std::max(_shownBefore, frontier());
	}
	if (_channels.size() != was) {
		_updates.fire({});
	}
}''')

_place(
    FEED,
    NEWS,
    r'''auto channel = Channel{ .history = history };
	const auto last = history->lastMessage();
	if (last && last->isRegular()) {''',
    r'''auto channel = Channel{ .history = history };
	const auto last = history->lastMessage();
	if (_oldFirst) {
		// Batch 70: a channel that is silent since before the period
		// has nothing for the feed, it is not asked at all.
		channel.allLoaded = last
			&& last->isRegular()
			&& (last->date() < _start);
	} else if (last && last->isRegular()) {''')

_place(
    FEED,
    NEWS,
    r'''TimeId NewsFeed::frontier() const {
	auto result = TimeId(0);''',
    r'''TimeId NewsFeed::frontier() const {
	if (_oldFirst) {
		// Batch 70: the feed from the old posts is ready below the
		// channel that is loaded the least.
		auto least = kNewsUnknownDate;
		for (const auto &channel : _channels) {
			if (!channel.allLoaded) {
				least = std::min(least, channel.newestDate);
			}
		}
		return least;
	}
	auto result = TimeId(0);''')

_place(
    FEED,
    NEWS,
    r'''const auto after = std::max(_shownAfter, NewsPeriodStart() - 1);''',
    r'''const auto after = _oldFirst
		? (_start - 1)
		: std::max(_shownAfter, NewsPeriodStart() - 1);''')

_place(
    FEED,
    NEWS,
    r'''int NewsFeed::shownCount() const {
	return int(_known.size()) - shownFrom();
}''',
    r'''int NewsFeed::shownTill() const {
	if (!_oldFirst) {
		return int(_known.size());
	}
	// Batch 70: the date of the border waits, as in shownFrom().
	const auto before = _shownBefore;
	const auto i = std::partition_point(
		begin(_known),
		end(_known),
		[=](const Data::MessagePosition &position) {
			return position.date < before;
		});
	return int(i - begin(_known));
}

int NewsFeed::shownCount() const {
	return std::max(shownTill() - shownFrom(), 0);
}''')

_place(
    FEED,
    NEWS,
    r'''if (!channel.allLoaded && (channel.oldestDate >= start)) {
			return true;
		}''',
    r'''if (!channel.allLoaded
			&& (_oldFirst || (channel.oldestDate >= start))) {
			return true;
		}''')

_place(
    FEED,
    NEWS,
    r'''} else if (!shownCount() && hasMore()) {
		return u"Загружаю посты…"_q;
	}''',
    r'''} else if (!shownCount() && hasMore()) {
		if (_oldFirst) {
			// Batch 70: every channel is asked before the first post
			// is shown, the bar tells how far that is.
			auto ready = 0;
			for (const auto &channel : _channels) {
				if (channel.allLoaded || channel.newestId) {
					++ready;
				}
			}
			return u"Собираю ленту с начала: %1 из %2"_q.arg(
				ready
			).arg(int(_channels.size()));
		}
		return u"Загружаю посты…"_q;
	}''')

_place(
    FEED,
    NEWS,
    r'''if (!around || (around == Data::UnreadMessagePosition)) {
		around = Data::MaxMessagePosition;
	}
	const auto from = begin(_known) + shownFrom();
	const auto till = end(_known);''',
    r'''if (!around || (around == Data::UnreadMessagePosition)) {
		around = _oldFirst
			? Data::MinMessagePosition
			: Data::MaxMessagePosition;
	}
	const auto from = begin(_known) + shownFrom();
	const auto till = begin(_known) + std::max(shownTill(), shownFrom());''')

_place(
    FEED,
    NEWS,
    r'''result.skippedAfter = int(till - i) - after;
	result.skippedBefore = int(i - from) - before + (more ? 1 : 0);

	_demand = more && (int(i - from) < limitBefore);''',
    r'''// Batch 70: the feed from the old posts grows down, the usual one
	// grows up.
	result.skippedAfter = int(till - i)
		- after
		+ ((more && _oldFirst) ? 1 : 0);
	result.skippedBefore = int(i - from)
		- before
		+ ((more && !_oldFirst) ? 1 : 0);

	_demand = more
		&& (_oldFirst
			? (int(till - i) < limitAfter)
			: (int(i - from) < limitBefore));''')

_place(
    FEED,
    NEWS,
    r'''|| (channel.oldestDate < telewhiteStart)) {''',
    r'''|| (!_oldFirst && (channel.oldestDate < telewhiteStart))) {''')

_place(
    FEED,
    NEWS,
    r'''|| (channel.oldestDate > _channels[best].oldestDate)) {''',
    r'''|| (_oldFirst
					? (channel.newestDate < _channels[best].newestDate)
					: (channel.oldestDate > _channels[best].oldestDate))) {''')

_place(
    FEED,
    NEWS,
    r'''channel.requestId = _api.request(MTPmessages_GetHistory(
		peer->input(),
		MTP_int(int(channel.oldestId.bare)), // offset_id
		MTP_int(0), // offset_date
		MTP_int(0), // add_offset''',
    r'''// Batch 70: the feed from the old posts is asked up, from the
	// start of the period and then from the last loaded post. A
	// negative shift gives the posts above the place, the server takes
	// the place below the date, so the date is a second earlier.
	const auto telewhiteByDate = _oldFirst
		&& !channel.newestId
		&& (_start > 0);
	const auto telewhiteOffsetId = !_oldFirst
		? int(channel.oldestId.bare)
		: telewhiteByDate
		? 0
		: (int(channel.newestId.bare) + 1);
	channel.requestId = _api.request(MTPmessages_GetHistory(
		peer->input(),
		MTP_int(telewhiteOffsetId), // offset_id
		MTP_int(telewhiteByDate ? (_start - 1) : 0), // offset_date
		MTP_int(_oldFirst ? -limit : 0), // add_offset''')

_place(
    FEED,
    NEWS,
    r'''auto count = 0;
	auto oldestId = wasId;
	auto oldestDate = _channels[index].oldestDate;''',
    r'''auto count = 0;
	auto oldestId = wasId;
	auto oldestDate = _channels[index].oldestDate;
	// Batch 70: the same for the feed that is loaded up.
	const auto telewhiteTopWas = _channels[index].newestId;
	const auto telewhiteAsked = (_channels[index].requests > 1)
		? kNewsNextLimit
		: kNewsFirstLimit;
	auto telewhiteAbove = 0;
	auto telewhiteNewestId = telewhiteTopWas;
	auto telewhiteNewestDate = _channels[index].newestDate;''')

_place(
    FEED,
    NEWS,
    r'''if ((date > 0) && (date < oldestDate)) {
				oldestDate = date;
			}
			const auto item = owner->message(peerId, id);''',
    r'''if ((date > 0) && (date < oldestDate)) {
				oldestDate = date;
			}
			if (_oldFirst) {
				// The server fills the answer with the posts below the
				// place when there are few posts above it.
				if ((id <= telewhiteTopWas) || (date < _start)) {
					continue;
				}
				++telewhiteAbove;
				if (id > telewhiteNewestId) {
					telewhiteNewestId = id;
				}
				if (date > telewhiteNewestDate) {
					telewhiteNewestDate = date;
				}
			}
			const auto item = owner->message(peerId, id);''')

_place(
    FEED,
    NEWS,
    r'''--_requestsActive;
	channel.oldestId = oldestId;
	channel.oldestDate = oldestDate;''',
    r'''--_requestsActive;
	if (_oldFirst) {
		// Batch 70: less than was asked, the channel is loaded till
		// its last post.
		channel.newestId = telewhiteNewestId;
		channel.newestDate = telewhiteNewestDate;
		if (telewhiteAbove < telewhiteAsked) {
			channel.allLoaded = true;
		}
		finished(shownWas, moreWas);
		return;
	}
	channel.oldestId = oldestId;
	channel.oldestDate = oldestDate;''')

_place(
    FEED,
    NEWS,
    r'''if (!_channels.empty()) {
		_shownAfter = std::min(_shownAfter, frontier());
	}
	if ((shownCount() != shownWas) || (hasMore() != moreWas)) {''',
    r'''if (_channels.empty()) {
	} else if (_oldFirst) {
		_shownBefore = std::max(_shownBefore, frontier());
	} else {
		_shownAfter = std::min(_shownAfter, frontier());
	}
	// Batch 70: the bar counts the channels while the feed from the
	// old posts has nothing to show yet.
	if ((shownCount() != shownWas)
		|| (hasMore() != moreWas)
		|| (_oldFirst && !shownCount())) {''')

_place(
    FEED,
    NEWS,
    r'''_demand = false;
	rescan();''',
    r'''_demand = false;
	prepare();
	rescan();''')

_place(
    FEED,
    NEWS,
    r'''const auto period = [=](int value, const QString &text) {
		_sortMenu->addAction(mark(now.period == value, text), [=] {
			if (NewsSortNow().period != value) {
				SaveNewsSort(value, NewsSortNow().oldFirst);
			}
		});
	};''',
    r'''const auto period = [=](int value, const QString &text) {
		_sortMenu->addAction(mark(now.period == value, text), [=] {
			if (NewsSortNow().period == value) {
				return;
			}
			SaveNewsSort(value, NewsSortNow().oldFirst);
			// Batch 70: the feed from the old posts starts at another
			// place, its list is made again.
			if (!NewsSortNow().oldFirst) {
				return;
			}
			if (const auto reopen = _reopen) {
				InvokeQueued(this, [=] {
					reopen();
				});
			}
		});
	};''')

_place(
    FEED,
    NEWS,
    r''': _feed(std::move(feed))
, _list(Data::MaxMessagePosition) {''',
    r''': _feed(std::move(feed))
, _list(NewsSortNow().oldFirst
	? Data::MinMessagePosition
	: Data::MaxMessagePosition) {''')

_place(
    FEED,
    NEWS,
    r'''const bool _oldFirst = NewsSortNow().oldFirst;''',
    r'''const bool _oldFirst = NewsSortNow().oldFirst;
	// Batch 70: and the period, for the feed from the old posts.
	const int _period = NewsSortNow().period;''')

_place(
    FEED,
    NEWS,
    r'''return (dynamic_cast<NewsMemento*>(memento.get()) != nullptr)
		&& (_oldFirst == NewsSortNow().oldFirst);''',
    r'''return (dynamic_cast<NewsMemento*>(memento.get()) != nullptr)
		&& (_oldFirst == NewsSortNow().oldFirst)
		&& (!_oldFirst || (_period == NewsSortNow().period));''')

_place(
    FEED,
    NEWS,
    r'''Ui::SendPendingMoveResizeEvents(this);
	_inner->restoreState(memento->list());''',
    r'''Ui::SendPendingMoveResizeEvents(this);
	// Batch 70: a list of messages opens at its bottom, the feed from
	// the old posts starts at its top.
	if (_oldFirst && !memento->list()->scrollTopState().item) {
		_inner->overrideInitialScroll([=] {
			_scroll->scrollToY(0);
			return true;
		});
	}
	_inner->restoreState(memento->list());''')

# The bar of the news is a glass island.

_place(
    BAR,
    NEWS,
    r'''#include "telewhite/telewhite_mods.h"
#include "base/invoke_queued.h"''',
    r'''#include "telewhite/telewhite_mods.h"
#include "telewhite/telewhite_glass.h"
#include "telewhite/telewhite_glass_backdrop.h"
#include "telewhite/telewhite_glass_scroll.h"
#include "telewhite/telewhite_snowfall.h"
#include "base/invoke_queued.h"
#include <QtCore/QVariant>''')

_place(
    BAR,
    NEWS,
    r'''Fn<void()> _reopen;
	bool _animatingMode = false;''',
    r'''Fn<void()> _reopen;
	// Batch 70: the glass of the bar.
	std::unique_ptr<GlassBackdropCache> _glass;
	bool _animatingMode = false;''')

_place(
    BAR,
    NEWS,
    r'''const auto spacer = new Ui::RpWidget(_back.data());
	spacer->resize(0, 0);
	_back->setWidget(spacer);''',
    r'''const auto spacer = new Ui::RpWidget(_back.data());
	spacer->resize(0, 0);
	_back->setWidget(spacer);
	// Batch 70: over the glass the button with the title has no fill
	// of its own.
	EnabledValue(
		Mod::GlassUi
	) | rpl::on_next([=](bool enabled) {
		_back->setProperty("telewhiteGlassBack", enabled);
		if (!_animatingMode) {
			setAttribute(Qt::WA_OpaquePaintEvent, !enabled);
		}
		_back->update();
		update();
	}, lifetime());''')

_place(
    BAR,
    NEWS,
    r'''} else {
			setAttribute(Qt::WA_OpaquePaintEvent);
			showChildren();
		}''',
    r'''} else {
			setAttribute(
				Qt::WA_OpaquePaintEvent,
				!Enabled(Mod::GlassUi));
			showChildren();
		}''')

_place(
    BAR,
    NEWS,
    r'''void NewsBar::paintEvent(QPaintEvent *e) {
	if (!_animatingMode) {
		auto p = QPainter(this);
		p.fillRect(e->rect(), st::topBarBg);
	}
}''',
    r'''void NewsBar::paintEvent(QPaintEvent *e) {
	if (_animatingMode) {
		return;
	}
	auto p = QPainter(this);
	// Batch 70: a glass island as the header of a chat, the posts of
	// the feed go under it.
	if (Enabled(Mod::GlassUi)) {
		if (!_glass) {
			_glass = std::make_unique<GlassBackdropCache>();
		}
		InstallGlassBackdrop();
		if (PaintGlassBar(
				p,
				this,
				rect(),
				*_glass,
				st::topBarBg->c,
				true)) {
			return;
		}
	}
	p.fillRect(e->rect(), st::topBarBg);
}''')

_place(
    BAR,
    NEWS,
    r'''_scroll->setOverscrollBg(QColor(0, 0, 0, 0));
	_scroll->setOverscrollEdges([=] {''',
    r'''_scroll->setOverscrollBg(QColor(0, 0, 0, 0));
	// Batch 70: the posts go under the glass bar.
	SetupGlassScroll(this, _scroll.get());
	_scroll->setOverscrollEdges([=] {''')

_place(
    BAR,
    NEWS,
    r'''const auto top = _bar->height();
	const auto scrollSize = QSize(contentWidth, height() - top);
	if (_scroll->size() != scrollSize) {''',
    r'''// Batch 70: with the glass the list starts at the top of the
	// section and the bar floats over it.
	const auto telewhiteInsetWas = GlassScrollInset(_scroll.get());
	const auto top = GlassScrollTop(_scroll.get(), _bar->height(), true);
	const auto scrollSize = QSize(contentWidth, height() - top);
	if ((_scroll->size() != scrollSize)
		|| (telewhiteInsetWas != GlassScrollInset(_scroll.get()))) {''')

_place(
    BAR,
    NEWS,
    r'''const auto aboveHeight = _bar->height();''',
    r'''// Batch 70: the wallpaper is under the glass bar as well.
	const auto aboveHeight = (GlassScrollInset(_scroll.get()) > 0)
		? 0
		: _bar->height();''')

_place(
    BAR,
    BACK,
    r'''#include <QGraphicsOpacityEffect>''',
    r'''#include <QGraphicsOpacityEffect>
#include <QtCore/QVariant>''')

_place(
    BAR,
    BACK,
    r'''p.fillRect(e->rect(), st::profileBg);''',
    r'''// Telewhite, batch 70: over a glass bar the button has no fill.
	if (!property("telewhiteGlassBack").toBool()) {
		p.fillRect(e->rect(), st::profileBg);
	}''')

# The headers of the logs.

_place(
    HEADERS,
    SNOWFALL,
    r'''perf.header = u"batch 69, scale %1, ratio %2"_q.arg(''',
    r'''perf.header = u"batch 70, scale %1, ratio %2"_q.arg(''')

_place(
    HEADERS,
    STALL_H,
    r'''"# Telewhite, the stacks of the long events: batch 69."''',
    r'''"# Telewhite, the stacks of the long events: batch 70."''')

FEATURES = [
    {
        'id': 'snow-chats-new-view',
        'title': 'the snow of the chats in the new chat view',
        'pieces': SNOW,
    },
    {
        'id': 'chat-wallpaper-under-header',
        'title': 'the wallpaper under the glass header of the new chat view',
        'pieces': WALL,
    },
    {
        'id': 'news-old-first',
        'title': 'the news from the old posts are a feed of their own',
        'pieces': FEED,
    },
    {
        'id': 'news-bar-glass',
        'title': 'the bar of the news is a glass island',
        'pieces': BAR,
    },
    {
        'id': 'log-headers-70',
        'title': 'the headers of the logs: batch 70',
        'pieces': HEADERS,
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
