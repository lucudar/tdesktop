'''
This file is part of Telewhite, a fork of Telegram Desktop.

For license and copyright information please follow this link:
https://github.com/telegramdesktop/tdesktop/blob/master/LEGAL

Batch 58, by the numbers of telewhite_perf.txt of the build b70.

The fast snow of the batch 57 works on Windows (1.2 ms a step instead of
8-13 ms), but in b70 it turned itself off for good in the first minute.
The application steps its animations before every update request
(Sandbox::notify), so the request of a fast step made other widgets ask
for a repaint, they came into the pass of the snow, and in that pass
nothing under the snow is painted: a repaint of a widget was lost, and
when a widget was moved or shown the snow saw more cleared than its
step had changed and gave up. Now the animations are not stepped for
the request of a fast step and the fast steps are never turned off for
good. The snow of the whole window is not in the grabs of the window
(a layer slides over such a grab while the snow goes on above it) and
is raised over a new widget before that widget is painted.

The file of the frames says which events of the application took long
(the class of the receiver and the type of the event) and how long the
glass of the layers took: the frost of the window, the grabs and the
bodies of the sheets.
See telewhite_patch.py for the format and docs/TELEWHITE_BATCH_58.md.
'''
import os
import sys

import telewhite_patch
import telewhite_patch_batch57
from telewhite_patch_batch48 import _edit, _place

LIVE_H = 'Telegram/SourceFiles/telewhite/telewhite_live.h'
SHEET_H = 'Telegram/SourceFiles/telewhite/telewhite_sheet.h'
FRAME_H = 'Telegram/SourceFiles/telewhite/telewhite_frame.h'
SNOWFALL = 'Telegram/SourceFiles/telewhite/telewhite_snowfall.cpp'
SANDBOX = 'Telegram/SourceFiles/core/sandbox.cpp'
PANEL = 'Telegram/SourceFiles/chat_helpers/tabbed_panel.cpp'
LAYER = 'Telegram/lib_ui/ui/layers/layer_widget.cpp'

SNOW = []

# The request of a fast step doesn't go through the application.
_edit(
    LIVE_H,
    r'''// 7 the snow was not painted, 8 more was cleared than the step changed.''',
    r'''// 7 the snow was not painted, 8 more was cleared than the step changed,
// 9 a frame of the window is painted right now.''')
_edit(
    LIVE_H,
    r'''	const auto window = overlay->window();
	if (field.broken) {
		return refuse(8);
	} else if (field.plain) {
		return refuse(0);
	} else if (!PerfWatched(window)) {''',
    r'''	const auto window = overlay->window();
	if (field.plain) {
		return refuse(0);
	} else if (perf.inFrame) {
		// Batch 58: a frame of the window is painted right now.
		return refuse(9);
	} else if (!PerfWatched(window)) {''')
_edit(
    LIVE_H,
    r'''	overlay->update(region);
	QCoreApplication::sendPostedEvents(window, QEvent::UpdateRequest);
	overlay->setAttribute(Qt::WA_OpaquePaintEvent, false);
	perf.snow = false;
	field.fastWanted = false;
	if (field.wide) {
		// What was cleared and not written again is painted by a
		// repaint of the whole window.
		field.wide = false;
		field.rest = 150;
		if (++field.wides >= 2) {
			field.broken = true;
		}
		window->update();
		return refuse(8);
	} else if (field.fastDone) {
		field.failed = 0;
		return true;
	} else if (++field.failed >= 3) {''',
    r'''	overlay->update(region);
	// Batch 58: while perf.snow is set the application doesn't step its
	// animations for this request (see Sandbox::notify). It does that
	// before every update request, the animations ask for repaints of
	// other widgets, and those came into this pass, where nothing under
	// the snow is painted: in the build b70 that turned the fast steps
	// off for good in the first minute.
	QCoreApplication::sendPostedEvents(window, QEvent::UpdateRequest);
	overlay->setAttribute(Qt::WA_OpaquePaintEvent, false);
	perf.snow = false;
	field.fastWanted = false;
	if (field.wide) {
		// What was cleared and not written again is painted by a
		// repaint of the whole window. Batch 58: the fast steps are not
		// turned off for good, they rest: a second, then twice longer
		// every time, half a minute at most.
		field.wide = false;
		field.rest = std::min(30 << std::min(field.wides, 5), 900);
		field.wides = std::min(field.wides + 1, 6);
		field.calm = 0;
		window->update();
		return refuse(8);
	} else if (field.fastDone) {
		field.failed = 0;
		// Ten seconds of the fast steps make the next rest shorter.
		if (field.wides && (++field.calm >= 300)) {
			field.calm = 0;
			--field.wides;
		}
		return true;
	} else if (++field.failed >= 3) {''')
_edit(
    LIVE_H,
    r'''	// Batch 57: more of the picture was cleared for the paint of a fast
	// step than the step had changed. The window is painted again; after
	// the second time the fast steps are not made anymore.
	bool wide = false;
	int wides = 0;
	bool broken = false;''',
    r'''	// Batch 57: more of the picture was cleared for the paint of a fast
	// step than the step had changed. The window is painted again.
	// Batch 58: the fast steps only rest after that, longer while it
	// repeats, they were turned off for good before.
	bool wide = false;
	int wides = 0;
	int calm = 0;
	// Batch 58: a grab of the widget has the flakes in it. Not so for
	// the snow of the whole window, it goes on above what is grabbed.
	bool grabbed = true;''')

# The snow of the whole window is not in the grabs of the window.
_edit(
    LIVE_H,
    r'''				wide = true;
				forget();
				return;
			}
			paintPlain(p, color);
			if (LiveOnScreen(p, widget)) {''',
    r'''				wide = true;
				forget();
				return;
			} else if (!grabbed && !LiveOnScreen(p, widget)) {
				// Batch 58: a layer slides over a grab of the window
				// while the snow goes on above it, the flakes of the
				// grab were seen under the flakes that fall.
				return;
			}
			paintPlain(p, color);
			if (LiveOnScreen(p, widget)) {''')

# The snow of the whole window is raised over a new widget before that
# widget is painted, not with the next step of the snow.
SNOW.append({
    'file': SNOWFALL,
    'find': r'''class SnowOverlay final : public Ui::RpWidget {
public:
	SnowOverlay(
		not_null<Ui::RpWidget*> parent,
		rpl::producer<bool> active,
		rpl::producer<QRect> geometry);

protected:
	void paintEvent(QPaintEvent *e) override;''',
    'replace': r'''class SnowOverlay final : public Ui::RpWidget {
public:
	SnowOverlay(
		not_null<Ui::RpWidget*> parent,
		rpl::producer<bool> active,
		rpl::producer<QRect> geometry);

	// Batch 58: the snow of the whole window stays over all that is
	// shown in the window and is not in the grabs of the window.
	void stayAbove();

protected:
	void paintEvent(QPaintEvent *e) override;
	bool eventFilter(QObject *o, QEvent *e) override;''',
})
_edit(
    SNOWFALL,
    r'''	[[nodiscard]] QRect flakeRect(const SnowFlake &flake) const;''',
    r'''	[[nodiscard]] QRect flakeRect(const SnowFlake &flake) const;
	void raiseSoon();''')
_edit(
    SNOWFALL,
    r'''	SnowField _field;
	std::vector<QRect> _places;''',
    r'''	SnowField _field;
	std::vector<QRect> _places;
	bool _raiseQueued = false;''')
SNOW.append({
    'file': SNOWFALL,
    'find': r'''void SnowOverlay::refill() {''',
    'replace': r'''void SnowOverlay::stayAbove() {
	_field.grabbed = false;
	const auto parent = parentWidget();
	if (!parent) {
		return;
	}
	parent->installEventFilter(this);
	for (const auto child : parent->children()) {
		if ((child != this) && child->isWidgetType()) {
			child->installEventFilter(this);
		}
	}
}

bool SnowOverlay::eventFilter(QObject *o, QEvent *e) {
	const auto type = e->type();
	if (o == parentWidget()) {
		if (type == QEvent::ChildAdded) {
			const auto child = static_cast<QChildEvent*>(e)->child();
			if (child && (child != this) && child->isWidgetType()) {
				child->installEventFilter(this);
				raiseSoon();
			}
		}
	} else if ((type == QEvent::Show) || (type == QEvent::ZOrderChange)) {
		raiseSoon();
	}
	return false;
}

void SnowOverlay::raiseSoon() {
	if (_raiseQueued || !_active) {
		return;
	}
	_raiseQueued = true;
	crl::on_main(this, [=] {
		_raiseQueued = false;
		if (_active && !isHidden()) {
			raise();
		}
	});
}

void SnowOverlay::refill() {''',
})
SNOW.append({
    'file': SNOWFALL,
    'find': r'''		EnabledValue(Mod::Snowfall),
		parent->sizeValue() | rpl::map([](QSize size) {
			return QRect(QPoint(), size);
		}));
}''',
    'replace': r'''		EnabledValue(Mod::Snowfall),
		parent->sizeValue() | rpl::map([](QSize size) {
			return QRect(QPoint(), size);
		}))->stayAbove();
}''',
})
_edit(
    SNOWFALL,
    r'''perf.header = u"batch 57, scale %1, ratio %2"_q.arg(''',
    r'''perf.header = u"batch 58, scale %1, ratio %2"_q.arg(''')

# The application doesn't step its animations for the update request of
# a fast step of the snow.
SNOW.append({
    'file': SANDBOX,
    'find': r'''#include "ui/effects/animations.h"
#include "ui/style/style_core_palette.h"''',
    'replace': r'''#include "ui/effects/animations.h"
#include "ui/style/style_core_palette.h"
#include "telewhite/telewhite_live.h"''',
})
SNOW.append({
    'file': SANDBOX,
    'find': r'''	if (e->type() == QEvent::UpdateRequest) {
		const auto weak = QPointer<QObject>(receiver);
		_widgetUpdateRequests.fire({});''',
    'replace': r'''	// Telewhite, batch 58: a fast step of the snow paints the snow alone,
	// the animations are not stepped for its update request: what they
	// ask to paint again would be lost in that pass.
	if ((e->type() == QEvent::UpdateRequest) && !Telewhite::Perf().snow) {
		const auto weak = QPointer<QObject>(receiver);
		_widgetUpdateRequests.fire({});''',
})

SLOW = []

# The long events of the application go to the file of the frames.
_place(
    SLOW,
    LIVE_H,
    r'''struct PerfState {
	QElapsedTimer clock;
	bool started = false;''',
    r'''// Batch 58: an event of the application that took long.
struct PerfSlow {
	const std::type_info *type = nullptr;
	int event = 0;
	qint64 spent = 0;
};

struct PerfState {
	QElapsedTimer clock;
	bool started = false;

	// Batch 58: the long events since the last line of the file, the
	// slowest of them and how deep the events are nested now.
	std::array<PerfSlow, 4> slow = {};
	int slowCount = 0;
	qint64 slowSpent = 0;
	int eventDepth = 0;''')
_place(
    SLOW,
    LIVE_H,
    r'''	add(" | paint:", {});''',
    r'''	// Batch 58: the long events, "class of the receiver/type of the
	// event" and the milliseconds of the slowest ones.
	if (perf.slowCount) {
		add(" | slow ", QByteArray::number(perf.slowCount));
		add(" avg ", PerfMs(perf.slowSpent, perf.slowCount));
		add(":", {});
		std::sort(
			perf.slow.begin(),
			perf.slow.end(),
			[](const PerfSlow &a, const PerfSlow &b) {
				return a.spent > b.spent;
			});
		for (const auto &slow : perf.slow) {
			if (!slow.type) {
				break;
			}
			auto name = QByteArray(slow.type->name());
			name.replace("class ", "");
			name.replace("struct ", "");
			add(" ", name);
			add("/", QByteArray::number(slow.event));
			add(" ", PerfMs(slow.spent, 1));
			add(";", {});
		}
	}
	add(" | paint:", {});''')
_place(
    SLOW,
    LIVE_H,
    r'''	perf.snowWhy.fill(0);
	perf.paints.clear();''',
    r'''	perf.snowWhy.fill(0);
	perf.slow.fill(PerfSlow());
	perf.slowCount = 0;
	perf.slowSpent = 0;
	perf.paints.clear();''')
_place(
    SLOW,
    LIVE_H,
    r'''// Sees every paint event of the application, changes nothing.''',
    r'''// Batch 58: an event of the application that is not inside of another
// one is timed, a long one is why the frames stop for a while. The
// update requests are the frames themselves, they are not counted. An
// event of several seconds had a loop of events inside (a menu, a
// dialog of the system), it is not counted either.
inline constexpr auto kPerfSlowEvent = qint64(16000000);
inline constexpr auto kPerfSlowEventMax = qint64(3000000000LL);

class PerfEventScope final {
public:
	PerfEventScope(QObject *receiver, QEvent *e) {
		auto &perf = Perf();
		if ((++perf.eventDepth == 1)
			&& receiver
			&& !perf.path.isEmpty()
			&& (e->type() != QEvent::UpdateRequest)) {
			_type = &typeid(*receiver);
			_event = int(e->type());
			_started = PerfNow();
		}
	}
	PerfEventScope(const PerfEventScope &other) = delete;
	PerfEventScope &operator=(const PerfEventScope &other) = delete;
	~PerfEventScope() {
		auto &perf = Perf();
		--perf.eventDepth;
		if (!_type) {
			return;
		}
		const auto spent = PerfNow() - _started;
		if ((spent < kPerfSlowEvent) || (spent > kPerfSlowEventMax)) {
			return;
		}
		++perf.slowCount;
		perf.slowSpent += spent;
		auto least = &perf.slow[0];
		for (auto &slow : perf.slow) {
			if (slow.spent < least->spent) {
				least = &slow;
			}
		}
		if (least->spent < spent) {
			least->type = _type;
			least->event = _event;
			least->spent = spent;
		}
	}

private:
	const std::type_info *_type = nullptr;
	int _event = 0;
	qint64 _started = 0;

};

// Sees every paint event of the application, changes nothing.''')
SLOW.append({
    'file': SANDBOX,
    'find': r'''	if (QThread::currentThreadId() != _mainThreadId) {
		return QApplication::notify(receiver, e);
	}

	const auto wrap = createEventNestingLevel();''',
    'replace': r'''	if (QThread::currentThreadId() != _mainThreadId) {
		return QApplication::notify(receiver, e);
	}

	// Telewhite, batch 58: a long event goes to the file of the frames.
	const Telewhite::PerfEventScope telewhiteTimed(receiver, e);
	const auto wrap = createEventNestingLevel();''',
})

# How long the glass of the layers takes when a layer is opened.
_edit(
    LAYER,
    r'''		const auto shown = Telewhite::LiveStoreFresh(
			parentWidget(),
			parentWidget()->rect());
		auto frost = Telewhite::SheetFrost(shown.isNull()
			? Ui::GrabWidget(parentWidget()).toImage()
			: shown);''',
    r'''		const auto telewhiteStarted = Telewhite::PerfNow();
		const auto shown = Telewhite::LiveStoreFresh(
			parentWidget(),
			parentWidget()->rect());
		auto frost = Telewhite::SheetFrost(shown.isNull()
			? Ui::GrabWidget(parentWidget()).toImage()
			: shown);
		Telewhite::PerfAdd(
			"frost",
			Telewhite::PerfNow() - telewhiteStarted);''')
_edit(
    LAYER,
    r'''	const auto telewhiteFrost = [&](const QPixmap &body) {
		auto frost = Telewhite::SheetFrost(body.toImage());''',
    r'''	const auto telewhiteFrost = [&](const QPixmap &body) {
		const auto started = Telewhite::PerfNow();
		auto frost = Telewhite::SheetFrost(body.toImage());
		Telewhite::PerfAdd("frost", Telewhite::PerfNow() - started);''')
_edit(
    LAYER,
    r'''		hideChildren();
		bodyCache = Ui::GrabWidget(parentWidget());
		showChildren();
		if (telewhiteSheets) {
			telewhiteFrost(bodyCache);
		}
		mainMenuCache = telewhiteMenuSheet
			? Ui::GrabWidget(_mainMenu.data())
			: Ui::Shadow::grab(_mainMenu, st::boxRoundShadow, RectPart::Right);''',
    r'''		hideChildren();
		const auto telewhiteBody = Telewhite::PerfNow();
		bodyCache = Ui::GrabWidget(parentWidget());
		Telewhite::PerfAdd("grab", Telewhite::PerfNow() - telewhiteBody);
		showChildren();
		if (telewhiteSheets) {
			telewhiteFrost(bodyCache);
		}
		const auto telewhiteMenu = Telewhite::PerfNow();
		mainMenuCache = telewhiteMenuSheet
			? Ui::GrabWidget(_mainMenu.data())
			: Ui::Shadow::grab(_mainMenu, st::boxRoundShadow, RectPart::Right);
		Telewhite::PerfAdd("menu", Telewhite::PerfNow() - telewhiteMenu);''')
SLOW.append({
    'file': LAYER,
    'find': r'''	auto layerCache = QPixmap();
	if (auto layer = currentLayer()) {
		layerCache = Ui::Shadow::grab(layer, st::boxRoundShadow);
	}''',
    'replace': r'''	auto layerCache = QPixmap();
	if (auto layer = currentLayer()) {
		// Telewhite, batch 58: how long the grab of a layer takes.
		const auto telewhiteLayer = Telewhite::PerfNow();
		layerCache = Ui::Shadow::grab(layer, st::boxRoundShadow);
		Telewhite::PerfAdd("layer", Telewhite::PerfNow() - telewhiteLayer);
	}''',
})
_edit(
    PANEL,
    r'''	const auto shown = Telewhite::LiveStoreFresh(outer, place);
	_telewhiteBehind = Telewhite::SheetFrost(
		shown.isNull() ? Ui::GrabWidgetToImage(outer, place) : shown,
		4);''',
    r'''	const auto telewhiteStarted = Telewhite::PerfNow();
	const auto shown = Telewhite::LiveStoreFresh(outer, place);
	_telewhiteBehind = Telewhite::SheetFrost(
		shown.isNull() ? Ui::GrabWidgetToImage(outer, place) : shown,
		4);
	Telewhite::PerfAdd("panel", Telewhite::PerfNow() - telewhiteStarted);''')
_edit(
    SHEET_H,
    r'''	auto backdrop = LiquidBackdrop();
	backdrop.image = back;
	auto result = LiquidFastBody(
		backdrop,
		size,
		ratio,
		island,
		radius,
		LiquidBodyColor(body, dark),
		look,
		line);''',
    r'''	auto backdrop = LiquidBackdrop();
	backdrop.image = back;
	const auto started = PerfNow();
	auto result = LiquidFastBody(
		backdrop,
		size,
		ratio,
		island,
		radius,
		LiquidBodyColor(body, dark),
		look,
		line);
	PerfAdd("sheet", PerfNow() - started);''')
_place(
    SLOW,
    FRAME_H,
    r'''		if (frame->_body.isNull()) {
			frame->_body = SheetFrameBody(
				frame->_frost,
				frame->_place,
				frame->_outer,
				frame->_ratio,
				frame->_outline,
				frame->_now);''',
    r'''		if (frame->_body.isNull()) {
			// Batch 58: how long the body of a glass layer takes.
			const auto started = PerfNow();
			frame->_body = SheetFrameBody(
				frame->_frost,
				frame->_place,
				frame->_outer,
				frame->_ratio,
				frame->_outline,
				frame->_now);
			PerfAdd("sheet", PerfNow() - started);''')


FEATURES = [
    {
        'id': 'snow-steady',
        'title': 'the fast snow is not turned off by the animations',
        'pieces': SNOW,
    },
    {
        'id': 'perf-slow-events',
        'title': 'the long events in the file of the frames',
        'pieces': SLOW,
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
