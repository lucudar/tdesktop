'''
This file is part of Telewhite, a fork of Telegram Desktop.

For license and copyright information please follow this link:
https://github.com/telegramdesktop/tdesktop/blob/master/LEGAL

Batch 75: a chat in a window of its own does not freeze, the feed from
the old posts is shown while it is collected.

Wkn, 13.12.2026, with two screenshots: the bar of the news says
"Собираю ленту с начала: 57 из 228" and "it does not work"; "a separate
new window hangs and does not work"; "go on with the optimisation".

1. The pace of the frames (batch 59) was one for all the windows. A
   request of a window that waited for its frame was dropped when
   another window asked for a frame, Qt posts no new request while the
   old one is not handled, so the window was not painted any more.
   Every window has a pace of its own now.
2. The feed from the old posts asked every channel before the first
   post was shown: 228 requests, Telegram answers "wait" to such a
   row and the request was repeated out of sight. Now the posts are
   shown at once and the posts of the channels that answer later take
   their places, the bar counts the channels and tells about the
   pause, after a pause the channels are asked slowly. The feed lives
   while the account works: it is not collected anew on every opening.
3. The updates keep the main window: a window of one chat took its
   place and left the updates with no window when it was closed.
See telewhite_patch.py for the format and docs/TELEWHITE_BATCH_75.md.
'''
import os
import sys

import telewhite_patch
import telewhite_patch_batch74
from telewhite_patch_batch48 import _place

LIVE_H = 'Telegram/SourceFiles/telewhite/telewhite_live.h'
NEWS = 'Telegram/SourceFiles/telewhite/telewhite_news.cpp'
SETTINGS = 'Telegram/SourceFiles/telewhite/telewhite_settings.cpp'
SNOWFALL = 'Telegram/SourceFiles/telewhite/telewhite_snowfall.cpp'
STALL_H = 'Telegram/SourceFiles/telewhite/telewhite_stall.h'

PACE = []
FEED = []
UPDATES = []
HEADERS = []

# The pace of the frames: one for a window.

_place(
    PACE,
    LIVE_H,
    r'''struct PerfState {''',
    r'''// Batch 75: the pace of the frames of one window, see PaceDefer().
// With one pace for all the windows the request of a window that
// waited was dropped when another window asked for a frame: Qt posts
// no new request while the old one is not handled, so that window was
// not painted again. That is how a chat in its own window froze.
struct PerfPace {
	QPointer<QWidget> window;
	qint64 last = 0;
	qint64 due = 0;
	quint32 ticket = 0;
	bool waiting = false;
	bool force = false;
};

struct PerfState {''')

_place(
    PACE,
    LIVE_H,
    r'''	// Batch 59: the pace of the frames, see PaceDefer().
	qint64 paceLast = 0;
	qint64 paceDue = 0;
	quint32 paceTicket = 0;
	bool paceWaiting = false;
	bool paceForce = false;
	const QWidget *paceWindow = nullptr;
	int paced = 0;''',
    r'''	// Batch 59: the pace of the frames, see PaceDefer().
	// Batch 75: every window has a pace of its own, see PerfPace.
	std::vector<PerfPace> paces;
	quint32 paceTicket = 0;
	int paced = 0;''')

_place(
    PACE,
    LIVE_H,
    r'''[[nodiscard]] inline bool PaceDefer(QObject *receiver) {
	auto &perf = Perf();
	if (perf.paceForce && (perf.paceWindow == receiver)) {
		// The request that waited, see PaceFlush().
		perf.paceForce = false;
		return false;
	} else if ((perf.eventDepth != 1)
		|| perf.snow
		|| !receiver->isWidgetType()) {
		return false;
	}
	const auto window = static_cast<QWidget*>(receiver);
	if (!window->isWindow() || !window->property("telewhitePerf").toBool()) {
		return false;
	}
	const auto now = PerfNow();
	if (perf.paceWaiting) {
		if ((perf.paceWindow == window) && (now < perf.paceDue + kPaceLate)) {
			return true;
		}
		// The timer did not come or it is another window.
		perf.paceWaiting = false;
		++perf.paceTicket;
	}
	const auto left = perf.paceLast + PaceInterval(window) - now;
	if ((perf.paceWindow != window) || (left < 1500000)) {
		perf.paceWindow = window;
		perf.paceLast = now;
		return false;
	}
	perf.paceWaiting = true;
	perf.paceDue = now + left;
	++perf.paced;
	const auto ticket = ++perf.paceTicket;
	QTimer::singleShot(int(left / 1000000), Qt::PreciseTimer, window, [=] {
		auto &state = Perf();
		if (state.paceWaiting && (state.paceTicket == ticket)) {
			state.paceWaiting = false;
			QCoreApplication::postEvent(
				window,
				new QEvent(QEvent::UpdateRequest),
				Qt::LowEventPriority);
		}
	});
	return true;
}

// The request that waits is brought now: before the picture of the
// window is read or a step of the snow is made.
inline void PaceFlush(QWidget *window) {
	auto &perf = Perf();
	if (perf.paceWaiting && (perf.paceWindow == window)) {
		perf.paceWaiting = false;
		perf.paceForce = true;
		++perf.paceTicket;
		perf.paceLast = PerfNow();
		QCoreApplication::postEvent(
			window,
			new QEvent(QEvent::UpdateRequest),
			Qt::LowEventPriority);
	}
}''',
    r'''// Batch 75: the pace of the window. A window that is gone gives its
// place to the next one.
[[nodiscard]] inline PerfPace *PaceOf(QWidget *window, bool create) {
	auto &paces = Perf().paces;
	auto spare = static_cast<PerfPace*>(nullptr);
	for (auto &pace : paces) {
		if (pace.window.data() == window) {
			return &pace;
		} else if (!spare && pace.window.isNull()) {
			spare = &pace;
		}
	}
	if (!create) {
		return nullptr;
	} else if (spare) {
		*spare = PerfPace{ .window = window };
		return spare;
	}
	paces.push_back(PerfPace{ .window = window });
	return &paces.back();
}

[[nodiscard]] inline bool PaceDefer(QObject *receiver) {
	auto &perf = Perf();
	if (!receiver->isWidgetType()) {
		return false;
	}
	const auto window = static_cast<QWidget*>(receiver);
	if (!window->isWindow() || !window->property("telewhitePerf").toBool()) {
		return false;
	}
	const auto pace = PaceOf(window, true);
	if (pace->force) {
		// The request that waited, see PaceFlush().
		pace->force = false;
		return false;
	} else if ((perf.eventDepth != 1) || perf.snow) {
		return false;
	}
	const auto now = PerfNow();
	if (pace->waiting) {
		if (now < pace->due + kPaceLate) {
			return true;
		}
		// The timer did not come.
		pace->waiting = false;
	}
	const auto left = pace->last + PaceInterval(window) - now;
	if (!pace->last || (left < 1500000)) {
		// The first frame of a window or the time of the next one.
		pace->last = now;
		return false;
	}
	pace->waiting = true;
	pace->due = now + left;
	++perf.paced;
	const auto ticket = ++perf.paceTicket;
	pace->ticket = ticket;
	QTimer::singleShot(int(left / 1000000), Qt::PreciseTimer, window, [=] {
		const auto state = PaceOf(window, false);
		if (state && state->waiting && (state->ticket == ticket)) {
			state->waiting = false;
			QCoreApplication::postEvent(
				window,
				new QEvent(QEvent::UpdateRequest),
				Qt::LowEventPriority);
		}
	});
	return true;
}

// The request that waits is brought now: before the picture of the
// window is read or a step of the snow is made.
inline void PaceFlush(QWidget *window) {
	const auto pace = PaceOf(window, false);
	if (pace && pace->waiting) {
		pace->waiting = false;
		pace->force = true;
		pace->last = PerfNow();
		QCoreApplication::postEvent(
			window,
			new QEvent(QEvent::UpdateRequest),
			Qt::LowEventPriority);
	}
}''')

# The feed from the old posts.

_place(
    FEED,
    NEWS,
    r'''constexpr auto kNewsFloodPause = crl::time(15000);''',
    r'''constexpr auto kNewsFloodPause = crl::time(15000);
// Batch 75: after Telegram asked to wait the channels are asked one by
// one and slowly: the chats of the user are opened by the same requests.
constexpr auto kNewsSlowInterval = crl::time(1100);
// The slow pace lasts this long after the last request to wait.
constexpr auto kNewsSlowTime = crl::time(5 * 60 * 1000);
// How far the start of a period may move before the feed from the old
// posts is collected anew.
constexpr auto kNewsFeedStale = TimeId(6 * 3600);''')

_place(
    FEED,
    NEWS,
    r'''	[[nodiscard]] QString status() const;''',
    r'''	[[nodiscard]] QString status() const;
	// Batch 75: the feed lives while the account works, see
	// MakeNewsMemento(). How many channels did not answer yet.
	void reopened();
	[[nodiscard]] int pending() const;''')

_place(
    FEED,
    NEWS,
    r'''	bool _demand = false;''',
    r'''	bool _demand = false;
	// Batch 75: Telegram asked to wait, till when, and till when the
	// requests go at the slow pace after that.
	crl::time _floodTill = 0;
	crl::time _slowTill = 0;''')

_place(
    FEED,
    NEWS,
    r''', _timer([=] {
	if (_demand) {
		requestMore();
	}
}) {''',
    r''', _timer([=] {
	// Batch 75: the pause that Telegram asked for is over, the bar
	// tells that. The channels that did not answer yet are asked with
	// no demand: they may have the first posts of the feed.
	if (_floodTill && (crl::now() + 50 >= _floodTill)) {
		_floodTill = 0;
		_updates.fire({});
	}
	if (_demand || pending()) {
		requestMore();
	}
}) {''')

_place(
    FEED,
    NEWS,
    r'''		auto least = kNewsUnknownDate;
		for (const auto &channel : _channels) {
			if (!channel.allLoaded) {
				least = std::min(least, channel.newestDate);
			}
		}
		return least;''',
    r'''		// Batch 75: a channel that did not answer yet does not hold
		// the feed, its posts take their places when they come. While
		// such channels are left and every channel that answered is
		// loaded whole, all that came is shown.
		auto least = kNewsUnknownDate;
		auto loaded = TimeId(0);
		auto waiting = false;
		for (const auto &channel : _channels) {
			if (channel.allLoaded) {
				loaded = std::max(loaded, channel.newestDate);
			} else if (!channel.newestId) {
				waiting = true;
			} else {
				least = std::min(least, channel.newestDate);
			}
		}
		if (waiting && (least == kNewsUnknownDate)) {
			return loaded ? (loaded + 1) : 0;
		}
		return least;''')

_place(
    FEED,
    NEWS,
    r'''	} else if (!shownCount() && hasMore()) {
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
	}''',
    r'''	} else if (const auto left = pending()) {
		// Batch 75: the posts are shown while the channels are asked
		// for the first time, the bar tells how many of them answered.
		const auto count = int(_channels.size());
		auto result = u"Собираю ленту с начала: %1 из %2"_q.arg(
			count - left
		).arg(count);
		if (_floodTill > crl::now()) {
			result.append(u", Telegram просит подождать"_q);
		}
		return result;
	} else if (!shownCount() && hasMore()) {
		return u"Загружаю посты…"_q;
	}''')

_place(
    FEED,
    NEWS,
    r'''rpl::producer<> NewsFeed::updates() const {''',
    r'''int NewsFeed::pending() const {
	auto result = 0;
	if (_oldFirst) {
		for (const auto &channel : _channels) {
			if (!channel.allLoaded && !channel.newestId) {
				++result;
			}
		}
	}
	return result;
}

void NewsFeed::reopened() {
	// The start of the period moved far since the feed was collected.
	if (_oldFirst
		&& (_start > 0)
		&& (NewsPeriodStart() - _start > kNewsFeedStale)) {
		reset();
	}
}

rpl::producer<> NewsFeed::updates() const {''')

_place(
    FEED,
    NEWS,
    r'''	if (_demand) {
		requestMore();
	}
	return result;''',
    r'''	if (_demand || pending()) {
		requestMore();
	}
	return result;''')

_place(
    FEED,
    NEWS,
    r'''	while (_requestsActive < kNewsParallel) {''',
    r'''	while (_requestsActive
		< ((crl::now() < _slowTill) ? 1 : kNewsParallel)) {''')

_place(
    FEED,
    NEWS,
    r'''				|| (!_oldFirst && (channel.oldestDate < telewhiteStart))) {
				continue;''',
    r'''				|| (!_oldFirst && (channel.oldestDate < telewhiteStart))
				// Batch 75: with no demand only the channels that did
				// not answer yet are asked.
				|| (_oldFirst && !_demand && channel.newestId)) {
				continue;''')

_place(
    FEED,
    NEWS,
    r'''		_nextRequestTime = now + kNewsRequestInterval;''',
    r'''		_nextRequestTime = now
			+ ((now < _slowTill)
				? kNewsSlowInterval
				: kNewsRequestInterval);''')

_place(
    FEED,
    NEWS,
    r'''	}).fail([=](const MTP::Error &error) {
		failed(peerId, error);
	}).send();''',
    r'''	}).fail([=](const MTP::Error &error) {
		failed(peerId, error);
	// Batch 75: a request to wait comes to failed(): it was repeated
	// out of sight before and the feed stood with no word about it.
	}).handleFloodErrors().send();''')

_place(
    FEED,
    NEWS,
    r'''		// The server asks to wait: the channel stays, the feed pauses.
		_nextRequestTime = crl::now() + kNewsFloodPause;
		_timer.callOnce(kNewsFloodPause);
		return;''',
    r'''		// The server asks to wait: the channel stays, the feed pauses.
		// Batch 75: for as long as it asks, then the channels are
		// asked slowly for a while. The bar tells about the pause.
		const auto &type = error.type();
		const auto seconds = type.mid(
			type.lastIndexOf(QChar(u'_')) + 1).toInt();
		const auto pause = (seconds > 0)
			? (crl::time(std::min(seconds, 900)) * 1000 + 500)
			: kNewsFloodPause;
		_floodTill = crl::now() + pause;
		_slowTill = _floodTill + kNewsSlowTime;
		_nextRequestTime = _floodTill;
		_timer.callOnce(pause);
		_updates.fire({});
		return;''')

_place(
    FEED,
    NEWS,
    r'''	if ((shownCount() != shownWas)
		|| (hasMore() != moreWas)
		|| (_oldFirst && !shownCount())) {''',
    r'''	// Batch 75: nobody looks at the feed: only the channels that did
	// not answer yet are asked, the rest waits for a look.
	if (!_updates.has_consumers()) {
		_demand = false;
	}
	if ((shownCount() != shownWas)
		|| (hasMore() != moreWas)
		|| (_oldFirst && !shownCount())
		|| pending()) {''')

_place(
    FEED,
    NEWS,
    r'''		_updates.fire({});
	} else if (_demand) {
		requestMore();
	}''',
    r'''		_updates.fire({});
	}
	// Batch 75: the channels that did not answer yet are asked with no
	// demand, see requestMore().
	if (_demand || pending()) {
		requestMore();
	}''')

_place(
    FEED,
    NEWS,
    r'''	return std::make_shared<NewsMemento>(
		std::make_shared<NewsFeed>(session));''',
    r'''	// Batch 75: one feed for an account while it works. Every opening
	// of the news made a new feed and asked all the channels again.
	// The map is never destroyed, as the other states of Telewhite.
	static const auto Feeds = new base::flat_map<
		not_null<Main::Session*>,
		std::shared_ptr<NewsFeed>>();
	const auto i = Feeds->find(session);
	if (i != end(*Feeds)) {
		i->second->reopened();
		return std::make_shared<NewsMemento>(i->second);
	}
	auto feed = std::make_shared<NewsFeed>(session);
	Feeds->emplace(session, feed);
	session->lifetime().add([=] {
		Feeds->remove(session);
	});
	return std::make_shared<NewsMemento>(std::move(feed));''')

_place(
    FEED,
    NEWS,
    r'''	const int _period = NewsSortNow().period;''',
    r'''	const int _period = NewsSortNow().period;
	// Batch 75: the list holds its start while the feed from the old
	// posts is collected and nobody scrolled it: the posts of the
	// channels that answer later come above the shown ones. A scroll
	// made by the list is not a scroll made by hand.
	bool _stayAtStart = false;
	bool _listScroll = false;''')

_place(
    FEED,
    NEWS,
    r'''	if (_oldFirst && !memento->list()->scrollTopState().item) {
		_inner->overrideInitialScroll([=] {''',
    r'''	if (_oldFirst && !memento->list()->scrollTopState().item) {
		// Batch 75: and holds it while the feed is collected.
		_stayAtStart = true;
		_inner->overrideInitialScroll([=] {''')

_place(
    FEED,
    NEWS,
    r'''	_scroll->scrollToY(top);
	return true;''',
    r'''	// Batch 75: a scroll made by the list, see onScroll().
	_listScroll = true;
	_scroll->scrollToY(top);
	_listScroll = false;
	return true;''')

_place(
    FEED,
    NEWS,
    r'''void NewsWidget::onScroll() {
	if (_skipScrollEvent) {
		return;
	}''',
    r'''void NewsWidget::onScroll() {
	if (_skipScrollEvent) {
		return;
	}
	// Batch 75: scrolled by hand, the list no longer holds its start.
	if (!_listScroll && (_scroll->scrollTop() > 0)) {
		_stayAtStart = false;
	}''')

_place(
    FEED,
    NEWS,
    r'''void NewsWidget::listContentRefreshed() {
}''',
    r'''void NewsWidget::listContentRefreshed() {
	// Batch 75: see _stayAtStart.
	if (_stayAtStart
		&& _oldFirst
		&& (_feed->pending() > 0)
		&& (_scroll->scrollTop() > 0)) {
		_listScroll = true;
		_scroll->scrollToY(0);
		_listScroll = false;
	}
}''')

# The updates keep the main window.

_place(
    UPDATES,
    SETTINGS,
    r'''	updates.controller = base::make_weak(controller);''',
    r'''	// Batch 75: a window of one chat does not take the place of the
	// main one: when it was closed the updates had no window at all.
	if (controller->isPrimary() || !updates.controller.get()) {
		updates.controller = base::make_weak(controller);
	}''')

# The headers of the logs.

_place(
    HEADERS,
    SNOWFALL,
    r'''perf.header = u"batch 74, scale %1, ratio %2"_q.arg(''',
    r'''perf.header = u"batch 75, scale %1, ratio %2"_q.arg(''')

_place(
    HEADERS,
    STALL_H,
    r'''"# Telewhite, the stacks of the long events: batch 74."''',
    r'''"# Telewhite, the stacks of the long events: batch 75."''')

FEATURES = [
    {
        'id': 'pace-per-window',
        'title': 'the pace of the frames: one for a window, a chat in '
            'its own window does not freeze',
        'pieces': PACE,
    },
    {
        'id': 'news-old-first-live',
        'title': 'the news from the old posts are shown while they are '
            'collected, one feed for an account',
        'pieces': FEED,
    },
    {
        'id': 'updates-main-window',
        'title': 'the updates keep the main window',
        'pieces': UPDATES,
    },
    {
        'id': 'log-headers-75',
        'title': 'the headers of the logs: batch 75',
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
