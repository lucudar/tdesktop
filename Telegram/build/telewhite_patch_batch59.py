'''
This file is part of Telewhite, a fork of Telegram Desktop.

For license and copyright information please follow this link:
https://github.com/telegramdesktop/tdesktop/blob/master/LEGAL

Batch 59, by the numbers of telewhite_perf.txt of the build b71 (38
minutes): the snow is fast, the glass takes 0.4 ms of a frame, and what
is left is the work before something opens and the frames that the
screen never shows.

The main menu took 22-27 ms before it opened and as much before it
closed: the window was painted again into a picture (10 ms), the frost
of that picture was made (5-7 ms) and the glass of the menu (7 ms).
Now the picture is a copy of what the window shows with the flakes of
the snow taken out of it, the frost is stretched in several threads and
is kept while the menu is shown.

The chats list and a chat were painted 150-400 times a second on a
screen of 120 Hz. An update request that the loop of events brings
sooner than a frame of the screen after the last one waits now.

The file of the frames counted a pause between two actions of the user
as a hitch: a hitch is when the events between two frames took long.
The time of all the grabs of widgets is written as "grabs".
See telewhite_patch.py for the format and docs/TELEWHITE_BATCH_59.md.
'''
import os
import sys

import telewhite_patch
import telewhite_patch_batch58
from telewhite_patch_batch48 import _place

LIVE_H = 'Telegram/SourceFiles/telewhite/telewhite_live.h'
FAST_H = 'Telegram/SourceFiles/telewhite/telewhite_liquid_fast.h'
SHEET_H = 'Telegram/SourceFiles/telewhite/telewhite_sheet.h'
SNOWFALL = 'Telegram/SourceFiles/telewhite/telewhite_snowfall.cpp'
SANDBOX = 'Telegram/SourceFiles/core/sandbox.cpp'
LAYER = 'Telegram/lib_ui/ui/layers/layer_widget.cpp'
UTILITY = 'Telegram/lib_ui/ui/ui_utility.cpp'

PERF = []

_place(
    PERF,
    LIVE_H,
    r'''	int eventDepth = 0;''',
    r'''	int eventDepth = 0;
	// Batch 59: how long the events that go one after another took
	// since the last frame, and when the last of them ended.
	qint64 busy = 0;
	qint64 busyTill = 0;
	// Batch 59: the pace of the frames, see PaceDefer().
	qint64 paceLast = 0;
	qint64 paceDue = 0;
	quint32 paceTicket = 0;
	bool paceWaiting = false;
	bool paceForce = false;
	const QWidget *paceWindow = nullptr;
	int paced = 0;''')
_place(
    PERF,
    LIVE_H,
    r'''		const auto spent = PerfNow() - _started;
		if ((spent < kPerfSlowEvent) || (spent > kPerfSlowEventMax)) {
			return;
		}''',
    r'''		const auto spent = PerfNow() - _started;
		if ((spent >= 4000000) && (spent <= kPerfSlowEventMax)) {
			// Batch 59: the work between two frames. An event that is
			// alone after a long rest starts the count again.
			if (_started - perf.busyTill > 100000000) {
				perf.busy = 0;
			}
			perf.busy += spent;
			perf.busyTill = _started + spent;
		}
		if ((spent < kPerfSlowEvent) || (spent > kPerfSlowEventMax)) {
			return;
		}''')
_place(
    PERF,
    LIVE_H,
    r'''		// A hitch: the frames went one by one and the next one is late.
		const auto gap = start - perf.lastStart;
		if ((perf.lastGap > 0)
			&& (perf.lastGap < 25000000)
			&& (gap > 50000000)
			&& (gap < 1000000000)) {
			++perf.hitches;
			perf.hitchMax = std::max(perf.hitchMax, gap);
		}
		perf.lastGap = gap;''',
    r'''		// Batch 59: a hitch is when the events between two frames took
		// long. A pause with nothing to paint was counted before, and
		// with the fast snow there are many of them.
		if (perf.busy > 50000000) {
			++perf.hitches;
			perf.hitchMax = std::max(perf.hitchMax, perf.busy);
		}
		perf.busy = 0;
		perf.lastGap = start - perf.lastStart;''')
_place(
    PERF,
    LIVE_H,
    r'''	add(" hitch ", QByteArray::number(perf.hitches));
	add(" ", PerfMs(perf.hitchMax, 1));''',
    r'''	add(" hitch ", QByteArray::number(perf.hitches));
	add(" ", PerfMs(perf.hitchMax, 1));
	add(" paced ", QByteArray::number(perf.paced));''')
_place(
    PERF,
    LIVE_H,
    r'''	perf.hitches = 0;
	perf.hitchMax = 0;''',
    r'''	perf.hitches = 0;
	perf.hitchMax = 0;
	perf.paced = 0;''')
_place(
    PERF,
    SNOWFALL,
    r'''perf.header = u"batch 58, scale %1, ratio %2"_q.arg(''',
    r'''perf.header = u"batch 59, scale %1, ratio %2"_q.arg(''')
PERF.append({
    'file': UTILITY,
    'find': r'''#include "ui/style/style_core.h"

#include <QtWidgets/QApplication>''',
    'replace': r'''#include "ui/style/style_core.h"
// Telewhite: the time of the grabs, see telewhite_patch_batch59.py.
#include "../../SourceFiles/telewhite/telewhite_live.h"

#include <QtWidgets/QApplication>''',
})
PERF.append({
    'file': UTILITY,
    'find': r'''	const auto visible = source->isVisible();
	source->render(&painter, targetOffset, sourceRegion, renderFlags);''',
    'replace': r'''	const auto visible = source->isVisible();
	// Telewhite, batch 59: how long all the grabs of widgets take.
	const auto telewhiteStarted = Telewhite::PerfNow();
	source->render(&painter, targetOffset, sourceRegion, renderFlags);
	Telewhite::PerfAdd("grabs", Telewhite::PerfNow() - telewhiteStarted);''',
})

PACE = []

_place(
    PACE,
    LIVE_H,
    r'''// Sees every paint event of the application, changes nothing.''',
    r'''// Batch 59: the frames are not painted more often than the screen
// shows them. An update request that the loop of events brings sooner
// than a frame of the screen after the last one waits for its time,
// the widgets that ask for a repaint meanwhile are painted with it. A
// request made from inside of an event (a repaint right now, a step of
// the snow, the picture of the window for a glass) is never put off.
inline constexpr auto kPaceLate = qint64(40000000);

[[nodiscard]] inline qint64 PaceInterval(const QWidget *window) {
	const auto screen = window->screen();
	const auto rate = screen ? double(screen->refreshRate()) : 60.;
	return qint64(1000000000. / std::clamp(rate, 30., 360.));
}

[[nodiscard]] inline bool PaceDefer(QObject *receiver) {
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
}

// Sees every paint event of the application, changes nothing.''')
_place(
    PACE,
    LIVE_H,
    r'''		|| !widget->isVisible()) {
		return QImage();
	}
	QCoreApplication::sendPostedEvents(window, QEvent::UpdateRequest);
	return LiveStoreView(widget, rect);''',
    r'''		|| !widget->isVisible()) {
		return QImage();
	}
	PaceFlush(window);
	QCoreApplication::sendPostedEvents(window, QEvent::UpdateRequest);
	return LiveStoreView(widget, rect);''')
_place(
    PACE,
    LIVE_H,
    r'''	auto clean = false;
	for (auto i = 0; i != 3; ++i) {
		const auto before = perf.updates;''',
    r'''	auto clean = false;
	PaceFlush(window);
	for (auto i = 0; i != 3; ++i) {
		const auto before = perf.updates;''')
_place(
    PACE,
    SANDBOX,
    r'''	// Telewhite, batch 58: a fast step of the snow paints the snow alone,''',
    r'''	// Telewhite, batch 59: the frames go at the pace of the screen.
	if ((e->type() == QEvent::UpdateRequest)
		&& Telewhite::PaceDefer(receiver)) {
		return true;
	}
	// Telewhite, batch 58: a fast step of the snow paints the snow alone,''')

OPEN = []

# The frost of a window is stretched in several threads.
_place(
    OPEN,
    FAST_H,
    r'''#include <QtCore/QElapsedTimer>

#include <array>''',
    r'''#include <QtCore/QElapsedTimer>

#include <array>
#include <thread>''')
_place(
    OPEN,
    FAST_H,
    r'''	auto between = std::vector<quint32>(size_t(sourceWidth) + 1);
	const auto data = between.data();
	const auto taps = indexes.data();
	const auto parts = weights.data();
	for (auto y = 0; y != height; ++y) {
		const auto sy = std::clamp(''',
    r'''	const auto taps = indexes.data();
	const auto parts = weights.data();
	// Batch 59: the rows are made in several threads, a frost of a whole
	// window took 5-7 ms in one.
	const auto rows = [&](int from, int till) {
	auto between = std::vector<quint32>(size_t(sourceWidth) + 1);
	const auto data = between.data();
	for (auto y = from; y != till; ++y) {
		const auto sy = std::clamp(''')
_place(
    OPEN,
    FAST_H,
    r'''		for (auto x = 0; x != width; ++x) {
			const auto index = taps[x];
			row[x] = mix(data[index], data[index + 1], parts[x]);
		}
	}
	return result;''',
    r'''		for (auto x = 0; x != width; ++x) {
			const auto index = taps[x];
			row[x] = mix(data[index], data[index + 1], parts[x]);
		}
	}
	};
	const auto cores = int(std::thread::hardware_concurrency());
	const auto count = ((qint64(width) * height < 400000) || (height < 64))
		? 1
		: std::clamp(cores, 1, 4);
	if (count < 2) {
		rows(0, height);
	} else {
		auto pool = std::vector<std::thread>();
		pool.reserve(size_t(count - 1));
		for (auto i = 1; i != count; ++i) {
			const auto from = int(qint64(height) * i / count);
			const auto till = int(qint64(height) * (i + 1) / count);
			pool.emplace_back([&rows, from, till] {
				rows(from, till);
			});
		}
		rows(0, height / count);
		for (auto &thread : pool) {
			thread.join();
		}
	}
	return result;''')

# The picture of a window is reduced for its frost in several threads.
_place(
    OPEN,
    SHEET_H,
    r'''	for (auto y = 0; y != height; ++y) {
		const quint32 *lines[4] = { nullptr, nullptr, nullptr, nullptr };''',
    r'''	// Batch 59: the rows are made in several threads.
	const auto rows = [&](int begin, int end) {
	for (auto y = begin; y != end; ++y) {
		const quint32 *lines[4] = { nullptr, nullptr, nullptr, nullptr };''')
_place(
    OPEN,
    SHEET_H,
    r'''			row[x] = 0xFF000000U
				| ((red / 16U) << 16)
				| ((green / 16U) << 8)
				| (blue / 16U);
		}
	}
	return result;''',
    r'''			row[x] = 0xFF000000U
				| ((red / 16U) << 16)
				| ((green / 16U) << 8)
				| (blue / 16U);
		}
	}
	};
	const auto cores = int(std::thread::hardware_concurrency());
	const auto count = ((width * height < 8000) || (height < 16))
		? 1
		: std::clamp(cores, 1, 4);
	if (count < 2) {
		rows(0, height);
	} else {
		auto pool = std::vector<std::thread>();
		pool.reserve(size_t(count - 1));
		for (auto i = 1; i != count; ++i) {
			const auto begin = height * i / count;
			const auto end = height * (i + 1) / count;
			pool.emplace_back([&rows, begin, end] {
				rows(begin, end);
			});
		}
		rows(0, height / count);
		for (auto &thread : pool) {
			thread.join();
		}
	}
	return result;''')

# The picture of the window without the flakes of the snow.
_place(
    OPEN,
    LIVE_H,
    r'''#include <QtCore/QObject>
#include <QtCore/QTimer>''',
    r'''#include <QtCore/QObject>
#include <QtCore/QPointer>
#include <QtCore/QTimer>''')
_place(
    OPEN,
    LIVE_H,
    r'''	[[nodiscard]] bool step(const QImage &view, QSize size, QRegion &region) {''',
    r'''	// Batch 59: the flakes are taken out of a copy of a part of the
	// picture of the window, the copy starts at "origin" of the
	// picture. The view is the part of the picture under the widget of
	// the snow. False: the picture is not the one of the last paint.
	[[nodiscard]] bool clean(const QImage &view, QImage &copy, QPoint origin) {
		if (plain
			|| _coverage.empty()
			|| view.isNull()
			|| (copy.depth() != 32)
			|| (_bounds.topLeft() != _shift)
			|| (_bounds.size() != view.size())
			|| (view.bytesPerLine() != _stride)
			|| (view.constBits() != _bits
				+ qsizetype(_shift.y()) * _stride
				+ qsizetype(_shift.x()) * 4)
			|| (_under.size()
				< flakes.size() * size_t(_side) * size_t(_side))) {
			return false;
		}
		const auto frame = QRect(origin, copy.size());
		for (auto i = flakes.size(); i != 0;) {
			const auto &flake = flakes[--i];
			const auto part = flake.drawn.intersected(_bounds).intersected(
				frame);
			if (part.isEmpty()) {
				continue;
			}
			const auto bytes = size_t(part.width()) * sizeof(quint32);
			const auto till = part.y() + part.height();
			for (auto y = part.y(); y != till; ++y) {
				std::memcpy(
					copy.scanLine(y - origin.y())
						+ qsizetype(part.x() - origin.x()) * 4,
					kept(i, flake, part.x(), y),
					bytes);
			}
		}
		return true;
	}

	[[nodiscard]] bool step(const QImage &view, QSize size, QRegion &region) {''')
_place(
    OPEN,
    LIVE_H,
    r'''// A step of the snow without a repaint of what lies under it. False:''',
    r'''// Batch 59: the snow that lies over a whole window.
struct SnowShown {
	QPointer<QWidget> overlay;
	SnowField *field = nullptr;
};

[[nodiscard]] inline SnowShown &SnowOverWindow() {
	static auto result = SnowShown();
	return result;
}

// Batch 59: a copy of what the window shows under a widget, without the
// flakes of the snow over the window: the same as a grab of the widget,
// but nothing is painted for it. Null: the widget has to be grabbed.
[[nodiscard]] inline QImage LiveStoreClean(const QWidget *widget) {
	const auto shown = LiveStoreFresh(widget, widget->rect());
	if (shown.isNull()) {
		return QImage();
	}
	auto result = shown.copy();
	const auto &snow = SnowOverWindow();
	const auto overlay = snow.overlay.data();
	const auto window = widget->window();
	if (overlay && overlay->isVisible() && (overlay->window() == window)) {
		const auto ratio = int(std::lround(shown.devicePixelRatio()));
		if (!snow.field->clean(
				LiveStoreView(overlay, overlay->rect()),
				result,
				widget->mapTo(window, QPoint()) * ratio)) {
			return QImage();
		}
	}
	return result;
}

// A step of the snow without a repaint of what lies under it. False:''')
_place(
    OPEN,
    SNOWFALL,
    r'''void SnowOverlay::stayAbove() {
	_field.grabbed = false;''',
    r'''void SnowOverlay::stayAbove() {
	_field.grabbed = false;
	// Batch 59: a picture of the window may be taken without the flakes.
	SnowOverWindow() = SnowShown{ this, &_field };''')
_place(
    OPEN,
    LAYER,
    r'''		removeBodyCache();
				hideChildren();
		const auto telewhiteBody = Telewhite::PerfNow();
		bodyCache = Ui::GrabWidget(parentWidget());
		Telewhite::PerfAdd("grab", Telewhite::PerfNow() - telewhiteBody);
		showChildren();
		if (telewhiteSheets) {
			telewhiteFrost(bodyCache);
		}''',
    r'''		removeBodyCache();
		// Telewhite, batch 59: when the menu opens the window is not
		// painted again into a picture, what it shows now is copied, with
		// the flakes of the snow taken out. That took 10 ms of the 22-27
		// before the menu started to move.
		const auto telewhiteBody = Telewhite::PerfNow();
		auto telewhiteShown = (telewhiteSheets && isHidden())
			? Telewhite::LiveStoreClean(parentWidget())
			: QImage();
		const auto telewhiteCopied = !telewhiteShown.isNull();
		if (telewhiteCopied) {
			bodyCache = QPixmap::fromImage(std::move(telewhiteShown));
			Telewhite::PerfAdd("body", Telewhite::PerfNow() - telewhiteBody);
		} else {
			hideChildren();
			bodyCache = Ui::GrabWidget(parentWidget());
			showChildren();
			Telewhite::PerfAdd("grab", Telewhite::PerfNow() - telewhiteBody);
		}
		// The frost of the opening is kept while the menu is shown: the
		// menu closes over the same frost and the same glass.
		if (telewhiteSheets
			&& (telewhiteCopied
				|| isHidden()
				|| !_background->telewhiteHasFrost())) {
			telewhiteFrost(bodyCache);
		}''')


FEATURES = [
    {
        'id': 'perf-busy',
        'title': 'a hitch is a long work between two frames, the time of the grabs',
        'pieces': PERF,
    },
    {
        'id': 'frame-pace',
        'title': 'the frames are not painted more often than the screen shows',
        'pieces': PACE,
    },
    {
        'id': 'open-fast',
        'title': 'the main menu opens over a copy of the window, the frost in threads',
        'pieces': OPEN,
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
