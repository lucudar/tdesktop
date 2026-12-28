'''
This file is part of Telewhite, a fork of Telegram Desktop.

For license and copyright information please follow this link:
https://github.com/telegramdesktop/tdesktop/blob/master/LEGAL

Batch 57, by the numbers of telewhite_perf.txt of the build b69.

The snow never made a fast step on Windows: the fast step asked for the
picture of the window in the format without the alpha, and on Windows
that picture has the alpha in any window (RpWidget asks for it). Every
step of the snow painted the whole window again, 8.5 ms thirty times a
second. With the alpha the platform also clears what is going to be
painted, so a paint of the snow alone would leave nothing under it.
Now the flakes are moved right in the pixels of the window before any
paint, Qt is asked to show only the rects that were changed, and the
paint of the snow writes those pixels once more. The step doesn't use
repaint() (Qt puts it off in a window shown by the graphics card), the
reasons of the slow steps go to the file of the frames.

The glass above the chats list went away while the suggestions of the
search covered the list and came back only with the next scroll. Now
the zone stays (with no rows under it), a paint checks that it is where
it has to be, and a zone with no rows is not made again.

Seven themes more: two light palettes in telewhite_more_themes.h and five
dark ones made of the night theme by an accent.

"Hide ads" knows more marks of the ads, sees the advertising id in the
links of the buttons and of the link preview, the text of a hidden ad
is not shown in the chats list and such a post makes no notification.
See telewhite_patch.py for the format and docs/TELEWHITE_BATCH_57.md.
'''
import os
import sys

import telewhite_patch
import telewhite_patch_batch56
from telewhite_patch_batch48 import _edit, _place

LIVE_H = 'Telegram/SourceFiles/telewhite/telewhite_live.h'
FRAME_H = 'Telegram/SourceFiles/telewhite/telewhite_frame.h'
SNOWFALL = 'Telegram/SourceFiles/telewhite/telewhite_snowfall.cpp'
DIALOGS = 'Telegram/SourceFiles/dialogs/dialogs_widget.cpp'
THEMES = 'Telegram/SourceFiles/telewhite/telewhite_themes.cpp'
THEMES_H = 'Telegram/SourceFiles/telewhite/telewhite_themes.h'
TWEAKS = 'Telegram/SourceFiles/telewhite/telewhite_tweaks.cpp'
TWEAKS_H = 'Telegram/SourceFiles/telewhite/telewhite_tweaks.h'
ITEM = 'Telegram/SourceFiles/history/history_item.cpp'
NOTIFY = 'Telegram/SourceFiles/window/notifications_manager.cpp'

SNOW = []

# The reasons of the slow steps of the snow are counted.
_place(
    SNOW,
    LIVE_H,
    r'''	int snowFast = 0;
	int snowSlow = 0;
	qint64 snowSpent = 0;
	std::vector<PerfPaint> paints;''',
    r'''	int snowFast = 0;
	int snowSlow = 0;
	qint64 snowSpent = 0;
	// Batch 57: why a step of the snow was not a fast one, by the
	// numbers in SnowFastStep().
	std::array<int, 10> snowWhy = {};
	std::vector<PerfPaint> paints;''')
_place(
    SNOW,
    LIVE_H,
    r'''	add(" avg ", PerfMs(perf.snowSpent, perf.snowFast));
	add(" |", {});''',
    r'''	add(" avg ", PerfMs(perf.snowSpent, perf.snowFast));
	// Batch 57: the reasons of the slow steps, "number:count".
	auto whyShown = false;
	for (auto i = size_t(0); i != perf.snowWhy.size(); ++i) {
		if (perf.snowWhy[i]) {
			add(whyShown ? "," : " why ", QByteArray::number(int(i)));
			add(":", QByteArray::number(perf.snowWhy[i]));
			whyShown = true;
		}
	}
	add(" |", {});''')
_place(
    SNOW,
    LIVE_H,
    r'''	perf.snowSpent = 0;
	perf.paints.clear();''',
    r'''	perf.snowSpent = 0;
	perf.snowWhy.fill(0);
	perf.paints.clear();''')

# The fast step is made right in the pixels of the window.
_place(
    SNOW,
    LIVE_H,
    r'''inline constexpr auto kSnowRadiusMax = 3.5;''',
    r'''inline constexpr auto kSnowRadiusMax = 3.5;

// Batch 57: what a fast step changed is told to Qt as rows of rects of
// this height, the rects of a row that are closer than the gap are one.
inline constexpr auto kSnowBand = 16;
inline constexpr auto kSnowGap = 8;

struct SnowSpan {
	int row = 0;
	int left = 0;
	int right = 0;
};''')
_place(
    SNOW,
    LIVE_H,
    r'''	// The fast steps that did not happen in a row and how many steps
	// are made as before after that.
	int failed = 0;
	int rest = 0;''',
    r'''	// The fast steps that did not happen in a row and how many steps
	// are made as before after that.
	int failed = 0;
	int rest = 0;
	// Batch 57: more of the picture was cleared for the paint of a fast
	// step than the step had changed. The window is painted again; after
	// the second time the fast steps are not made anymore.
	bool wide = false;
	int wides = 0;
	bool broken = false;''')
_place(
    SNOW,
    LIVE_H,
    r'''		auto target = LiveTarget();
		const auto fast = std::exchange(fastWanted, false);
		if (!LiveTargetOf(p, widget, target)) {
			paintPlain(p, color);
			if (LiveOnScreen(p, widget)) {
				plain = true;
				forget();
			}
			return;
		}
		plain = false;
		prepare(target.ratio, unit, color);
		_bounds = QRect(
			target.shift,
			widget->size() * target.ratio
		).intersected(target.image->rect());
		_bits = const_cast<uchar*>(target.image->constBits());
		_stride = target.image->bytesPerLine();
		_shift = target.shift;
		if (fast) {
			paintFast(target.clip);
			fastDone = true;
		} else {
			paintNormal(target.clip);
		}
	}''',
    r'''		auto target = LiveTarget();
		const auto fast = std::exchange(fastWanted, false);
		if (!LiveTargetOf(p, widget, target)) {
			if (fast) {
				// Batch 57: the step was made in some other picture.
				wide = true;
				forget();
				return;
			}
			paintPlain(p, color);
			if (LiveOnScreen(p, widget)) {
				plain = true;
				forget();
			}
			return;
		}
		plain = false;
		const auto bounds = QRect(
			target.shift,
			widget->size() * target.ratio
		).intersected(target.image->rect());
		const auto bits = const_cast<uchar*>(target.image->constBits());
		const auto stride = target.image->bytesPerLine();
		if (fast) {
			// Batch 57: the flakes were moved by step() before this paint.
			// On Windows the platform clears what is going to be painted,
			// so the pixels of the step are written once more. Nothing
			// else is painted here.
			if ((target.ratio != _ratio)
				|| (target.shift != _shift)
				|| (bounds != _bounds)
				|| (bits != _bits)
				|| (stride != _stride)
				|| _device.empty()) {
				wide = true;
				forget();
			} else {
				saved(true);
				fastDone = target.clip.subtracted(_stepClip).isEmpty();
				wide = !fastDone;
			}
			return;
		}
		prepare(target.ratio, unit, color);
		_bounds = bounds;
		_bits = bits;
		_stride = stride;
		_shift = target.shift;
		paintNormal(target.clip);
	}

	// Batch 57: a fast step, made before any paint, right in the pixels
	// of the window. The view is the part of the picture of the window
	// under the widget, the size is of the widget. Every flake is taken
	// out of the picture and put to its new place. The region is what
	// was changed, in the points of the widget; the pixels of it are
	// remembered for the paint that follows. False: the picture is not
	// the one of the last paint, nothing was done.
	[[nodiscard]] bool step(const QImage &view, QSize size, QRegion &region) {
		if (_coverage.empty()
			|| view.isNull()
			|| (_bounds.topLeft() != _shift)
			|| (_bounds.size() != view.size())
			|| (size * _ratio != view.size())
			|| (view.bytesPerLine() != _stride)
			|| (view.constBits() != _bits
				+ qsizetype(_shift.y()) * _stride
				+ qsizetype(_shift.x()) * 4)
			|| (int(std::lround(view.devicePixelRatio())) != _ratio)) {
			return false;
		}
		ensureUnder();
		_spans.clear();
		for (auto i = flakes.size(); i != 0;) {
			auto &flake = flakes[--i];
			// What of it is not under the widget anymore was painted
			// again by the others.
			const auto part = flake.drawn.intersected(_bounds);
			if (!part.isEmpty()) {
				mark(part);
				restore(i, flake, part);
			}
			flake.drawn = QRect();
			flake.asked = false;
		}
		for (auto i = size_t(0), count = flakes.size(); i != count; ++i) {
			auto &flake = flakes[i];
			const auto now = place(flake);
			if (!now.rect.isEmpty()) {
				put(i, flake, now);
				mark(now.rect);
			}
		}
		std::sort(
			_spans.begin(),
			_spans.end(),
			[](const SnowSpan &a, const SnowSpan &b) {
				return (a.row != b.row) ? (a.row < b.row) : (a.left < b.left);
			});
		_rects.clear();
		_device.clear();
		auto total = size_t(0);
		const auto add = [&](int row, int left, int right) {
			const auto top = row * kSnowBand;
			const auto rect = QRect(
				left,
				top,
				std::min(right, size.width()) - left,
				std::min(kSnowBand, size.height() - top));
			if (rect.isEmpty()) {
				return;
			}
			_rects.push_back(rect);
			_device.push_back(QRect(
				_shift.x() + rect.x() * _ratio,
				_shift.y() + rect.y() * _ratio,
				rect.width() * _ratio,
				rect.height() * _ratio));
			total += size_t(rect.width() * _ratio)
				* size_t(rect.height() * _ratio);
		};
		for (auto i = size_t(0), count = _spans.size(); i != count;) {
			const auto row = _spans[i].row;
			auto left = _spans[i].left;
			auto right = _spans[i].right;
			for (++i; (i != count) && (_spans[i].row == row); ++i) {
				if (_spans[i].left > right + kSnowGap) {
					add(row, left, right);
					left = _spans[i].left;
					right = _spans[i].right;
				} else {
					right = std::max(right, _spans[i].right);
				}
			}
			add(row, left, right);
		}
		if (_saved.size() < total) {
			_saved.resize(total, quint32(0));
		}
		saved(false);
		region = QRegion();
		_stepClip = QRegion();
		if (!_rects.empty()) {
			region.setRects(_rects.data(), int(_rects.size()));
			_stepClip.setRects(_device.data(), int(_device.size()));
		}
		return true;
	}''')
SNOW.append({
    'file': LIVE_H,
    'find': r'''	// Only the snow is painted: every flake is taken out of the picture
	// and put to its new place.
	void paintFast(const QRegion &clip) {
		ensureUnder();
		stuck = QRegion();
		for (auto i = flakes.size(); i != 0;) {
			auto &flake = flakes[--i];
			flake.erased = false;
			if (flake.drawn.isEmpty()) {
				flake.erased = true;
			} else if (LiveCovers(clip, flake.drawn)) {
				restore(i, flake, flake.drawn);
				flake.erased = true;
			} else {
				stuck += local(flake.drawn);
				flake.asked = true;
			}
		}
		for (auto i = size_t(0), count = flakes.size(); i != count; ++i) {
			auto &flake = flakes[i];
			if (!flake.erased) {
				continue;
			}
			const auto now = place(flake);
			if (LiveCovers(clip, now.rect)) {
				put(i, flake, now);
			} else {
				flake.drawn = QRect();
			}
		}
	}''',
    'replace': r'''	// Batch 57: the rows of the widget that a rect of the picture
	// touches, for the region of a fast step.
	void mark(QRect rect) {
		const auto left = (rect.x() - _shift.x()) / _ratio;
		const auto right = (rect.x() + rect.width() - _shift.x() + _ratio - 1)
			/ _ratio;
		const auto top = (rect.y() - _shift.y()) / _ratio;
		const auto bottom = (rect.y() + rect.height() - _shift.y() + _ratio - 1)
			/ _ratio;
		const auto last = (bottom - 1) / kSnowBand;
		for (auto row = top / kSnowBand; row <= last; ++row) {
			_spans.push_back({ row, left, right });
		}
	}

	// Batch 57: the pixels of the rects of the last fast step are copied
	// from the picture or are written to it again.
	void saved(bool back) {
		auto buffer = _saved.data();
		for (const auto &rect : _device) {
			const auto count = size_t(rect.width());
			const auto till = rect.y() + rect.height();
			for (auto y = rect.y(); y != till; ++y) {
				if (back) {
					std::memcpy(
						pixels(rect.x(), y),
						buffer,
						count * sizeof(quint32));
				} else {
					std::memcpy(
						buffer,
						pixels(rect.x(), y),
						count * sizeof(quint32));
				}
				buffer += count;
			}
		}
	}''',
})
_place(
    SNOW,
    LIVE_H,
    r'''	std::vector<uchar> _coverage;
	std::vector<quint32> _under;''',
    r'''	std::vector<uchar> _coverage;
	std::vector<quint32> _under;
	// Batch 57: the last fast step. The rows it touched, its rects in
	// the points of the widget and in the pixels of the picture, the
	// pixels of those rects.
	std::vector<SnowSpan> _spans;
	std::vector<QRect> _rects;
	std::vector<QRect> _device;
	std::vector<quint32> _saved;
	QRegion _stepClip;''')

# The fast step itself.
SNOW.append({
    'file': LIVE_H,
    'find': r'''// A step of the snow without a repaint of what lies under it. False:
// the flakes have to be updated as any other widget is.
[[nodiscard]] inline bool SnowFastStep(QWidget *overlay, SnowField &field) {
	const auto window = overlay->window();
	if (field.plain || !PerfWatched(window)) {
		return false;
	} else if (field.rest > 0) {
		--field.rest;
		return false;
	}
	// A picture with the alpha is cleared by the platform before every
	// paint: a paint of the snow alone would leave nothing under it.
	const auto store = window->backingStore();
	const auto device = store ? store->paintDevice() : nullptr;
	if (!device
		|| (device->devType() != QInternal::Image)
		|| (static_cast<QImage*>(device)->format() != QImage::Format_RGB32)) {
		return false;
	}
	switch (LiveAboveOf(overlay)) {
	case LiveAbove::None: break;
	case LiveAbove::Sibling: overlay->raise(); return false;
	case LiveAbove::Parent: return false;
	}
	// What waits for a repaint is painted first: while the snow says it
	// is opaque nothing under it is painted, such a repaint would be lost.
	auto &perf = Perf();
	auto clean = false;
	for (auto i = 0; i != 3; ++i) {
		const auto before = perf.updates;
		QCoreApplication::sendPostedEvents(window, QEvent::UpdateRequest);
		if (perf.updates == before) {
			clean = true;
			break;
		}
	}
	if (!clean || !overlay->isVisible() || !overlay->updatesEnabled()) {
		return false;
	}
	field.fastWanted = true;
	field.fastDone = false;
	perf.snow = true;
	overlay->setAttribute(Qt::WA_OpaquePaintEvent, true);
	overlay->repaint();
	overlay->setAttribute(Qt::WA_OpaquePaintEvent, false);
	perf.snow = false;
	field.fastWanted = false;
	if (field.fastDone) {
		field.failed = 0;
	} else if (++field.failed >= 3) {
		// The window doesn't paint right away (it has an OpenGL child),
		// the snow works as before and tries again in a while.
		field.failed = 0;
		field.rest = 150;
	}
	return field.fastDone;
}''',
    'replace': r'''// A step of the snow without a repaint of what lies under it. False:
// the flakes have to be updated as any other widget is.
//
// Batch 57: the flakes are moved right in the picture of the window and
// only then Qt is asked to show the rects that were changed. The snow
// says it is opaque for that paint, so nothing under it is painted. On
// Windows the picture of any window has the alpha (see RpWidget) and
// the platform clears what is going to be painted: the paint of the
// snow writes the pixels of the step once more.
//
// The reasons of a refusal are counted for the file of the frames: 0
// the picture is not the one of the last paint, 1 the window is not
// timed, 2 a rest after the failures, 3 the window is not on the screen
// or is see-through, 4 a widget over the snow, 5 a widget over a parent
// of the snow or the snow is not seen whole, 6 the repaints don't end,
// 7 the snow was not painted, 8 more was cleared than the step changed.
[[nodiscard]] inline bool SnowFastStep(QWidget *overlay, SnowField &field) {
	auto &perf = Perf();
	const auto refuse = [&](int why) {
		++perf.snowWhy[size_t(why)];
		return false;
	};
	const auto window = overlay->window();
	if (field.broken) {
		return refuse(8);
	} else if (field.plain) {
		return refuse(0);
	} else if (!PerfWatched(window)) {
		return refuse(1);
	} else if (field.rest > 0) {
		--field.rest;
		return refuse(2);
	}
	const auto handle = window->windowHandle();
	if (!handle
		|| !handle->isExposed()
		|| window->isMinimized()
		|| window->testAttribute(Qt::WA_TranslucentBackground)) {
		return refuse(3);
	}
	switch (LiveAboveOf(overlay)) {
	case LiveAbove::None: break;
	case LiveAbove::Sibling: overlay->raise(); return refuse(4);
	case LiveAbove::Parent: return refuse(5);
	}
	// The flakes are written with no clip: nothing opaque may lie over
	// the snow and no parent may cut it.
	const auto visible = overlay->visibleRegion();
	if ((visible.rectCount() != 1)
		|| (visible.boundingRect() != overlay->rect())) {
		return refuse(5);
	}
	// What waits for a repaint is painted first: the picture has to be
	// what the window shows, and while the snow says it is opaque
	// nothing under it is painted, such a repaint would be lost.
	auto clean = false;
	for (auto i = 0; i != 3; ++i) {
		const auto before = perf.updates;
		QCoreApplication::sendPostedEvents(window, QEvent::UpdateRequest);
		if (perf.updates == before) {
			clean = true;
			break;
		}
	}
	if (!clean || !overlay->isVisible() || !overlay->updatesEnabled()) {
		return refuse(6);
	}
	const auto started = PerfNow();
	auto region = QRegion();
	const auto view = LiveStoreView(overlay, overlay->rect());
	if (!field.step(view, overlay->size(), region)) {
		return refuse(0);
	}
	PerfAdd("flakes", PerfNow() - started);
	if (region.isEmpty()) {
		return true;
	}
	field.fastWanted = true;
	field.fastDone = false;
	field.wide = false;
	perf.snow = true;
	overlay->setAttribute(Qt::WA_OpaquePaintEvent, true);
	// Not repaint(): in a window that is shown by the graphics card Qt
	// puts such a repaint off, the snow would not be opaque by then.
	overlay->update(region);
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
	} else if (++field.failed >= 3) {
		// The snow was not painted by that request: the flakes are in
		// the picture already, Qt shows them with the next paint. The
		// snow works as before and tries again in a while.
		field.failed = 0;
		field.rest = 150;
	}
	return refuse(7);
}''',
})

_edit(
    SNOWFALL,
    r'''_places.clear();
	for (auto &flake : _field.flakes) {
		_places.push_back(flakeRect(flake));''',
    r'''_places.clear();
	const auto small = (_field.flakes.size() < 48);
	for (auto &flake : _field.flakes) {
		if (small) {
			_places.push_back(flakeRect(flake));
		}''')

# A slow step of the snow: one rect instead of a region of a thousand
# of the small ones, the region was made and painted slower.
_edit(
    SNOWFALL,
    r'''	// As it was: the old and the new places are updated as widgets.
	++Perf().snowSlow;
	_field.ask();
	auto region = QRegion();
	auto index = size_t(0);
	for (const auto &flake : _field.flakes) {
		region += _places[index++];
		region += flakeRect(flake);
	}
	update(region);
}''',
    r'''	// As it was, what lies under the snow is painted again. Batch 57:
	// the whole widget in one rect, a region of a thousand of the small
	// rects took longer to make and to paint.
	++Perf().snowSlow;
	_field.ask();
	if (small) {
		auto region = QRegion();
		auto index = size_t(0);
		for (const auto &flake : _field.flakes) {
			region += _places[index++];
			region += flakeRect(flake);
		}
		update(region);
	} else {
		update();
	}
}''')
_edit(
    SNOWFALL,
    r'''perf.header = u"batch 56, scale %1, ratio %2"_q.arg(''',
    r'''perf.header = u"batch 57, scale %1, ratio %2"_q.arg(''')

ZONE = []

_edit(
    DIALOGS,
    r'''#include "telewhite/telewhite_frame.h"''',
    r'''#include "telewhite/telewhite_frame.h"
#include "telewhite/telewhite_live.h"''')

# The zone is not turned off by what passes: the slide of the widget and
# the list hidden by the suggestions of the search.
_edit(
    DIALOGS,
    r'''	if (telewhiteCapturing) {
		return;
	}
	const auto telewhiteZone = QRect(0, 0, width(), _scroll->y());''',
    r'''	if (telewhiteCapturing) {
		return;
	}
	// Batch 57: while the widget slides in nothing of it is painted, the
	// zone stays as it is and is checked by the first paint after that.
	if (_showAnimation) {
		return;
	}
	const auto telewhiteStarted = Telewhite::PerfNow();
	const auto telewhiteZone = QRect(0, 0, width(), _scroll->y());''')
_edit(
    DIALOGS,
    r'''	if (Telewhite::GlassUiEnabled()
		&& !_subsectionTopBar
		&& !_childList
		&& !_showAnimation
		&& (_layout != Layout::Child)
		&& !_scroll->isHidden()
		&& !_searchControls->isHidden()
		&& (telewhiteZone.height() >= st::topBarHeight)
		&& (telewhiteZone.width() >= 2 * st::topBarHeight)
		&& (_inner->width() == telewhiteZone.width())) {''',
    r'''	auto telewhiteSame = false;
	// Batch 57: the zone doesn't go away while the list is hidden by the
	// suggestions of the search, only no rows are under it then. The
	// glass of the search field disappeared that way.
	if (Telewhite::GlassUiEnabled()
		&& !_subsectionTopBar
		&& !_childList
		&& (_layout != Layout::Child)
		&& !_searchControls->isHidden()
		&& (_scroll->y() >= st::topBarHeight)
		&& (width() >= 2 * st::topBarHeight)) {''')
_edit(
    DIALOGS,
    r'''		const auto scrolled = _scroll->scrollTop();
		const auto rows = std::clamp(scrolled, 0, telewhiteZone.height());''',
    r'''		const auto scrolled = (!_scroll->isHidden()
			&& (_inner->width() == telewhiteZone.width()))
			? _scroll->scrollTop()
			: 0;
		const auto rows = std::clamp(scrolled, 0, telewhiteZone.height());''')
_edit(
    DIALOGS,
    r'''			Telewhite::ListZoneKey(
				style::PaletteVersion(),
				Telewhite::GlassTuningRef().revision,
				telewhiteZone.size()));
	}
	if (telewhiteWas != telewhiteNow) {''',
    r'''			Telewhite::ListZoneKey(
				style::PaletteVersion(),
				Telewhite::GlassTuningRef().revision,
				telewhiteZone.size()),
			(rows == 0),
			&telewhiteSame);
		setProperty(
			Telewhite::kListZoneStampProperty,
			QVariant::fromValue([&] {
			auto result = quint64(_search->isHidden() ? 1 : 0)
				+ quint64(_mainMenu.toggle->isHidden() ? 2 : 0)
				+ quint64((_chatFilters && !_chatFilters->isHidden())
					? 4
					: 0);
			const auto mix = [&](QRect rect) {
				result = result * 1000003ULL
					+ quint64(quint32(rect.x())) * 7ULL
					+ quint64(quint32(rect.y())) * 31ULL
					+ quint64(quint32(rect.width())) * 127ULL
					+ quint64(quint32(rect.height())) * 8191ULL;
			};
			mix(QRect(_searchControls->pos(), QSize(width(), _scroll->y())));
			mix(_search->geometry());
			mix(_mainMenu.toggle->geometry());
			if (_chatFilters) {
				mix(_chatFilters->geometry());
			}
			return result;
		}()));
	}
	if (telewhiteWas != telewhiteNow) {''')
_edit(
    DIALOGS,
    r'''	if (telewhiteWas || telewhiteNow) {
		update(telewhiteZone);
	}''',
    r'''	if ((telewhiteWas != telewhiteNow)
		|| (telewhiteNow && !telewhiteSame)) {
		update(telewhiteZone);
	}
	Telewhite::PerfAdd("zone", Telewhite::PerfNow() - telewhiteStarted);''')

# A paint checks that the zone is where it has to be.
_edit(
    DIALOGS,
    r'''	if (above.intersects(r)
		&& property(Telewhite::kListZoneOnProperty).toBool()
		&& !Telewhite::ListZonePaint(
			p,
			this,
			above.topLeft(),
			Telewhite::ListZoneKey(
				style::PaletteVersion(),
				Telewhite::GlassTuningRef().revision,
				above.size()))) {
		// Telewhite, batch 54: the zone is of other colors or of another
		// size, it is made again.
		InvokeQueued(this, [=] { listScrollUpdated(); });
	}''',
    r'''	if (above.intersects(r)) {
		// Telewhite, batch 54: the zone is of other colors or of another
		// size, it is made again. Batch 57: also when it is not there
		// while it has to be, and when its islands are not where the
		// search field and the folders are now.
		const auto telewhiteOn = property(
			Telewhite::kListZoneOnProperty).toBool();
		const auto telewhiteWanted = (Telewhite::GlassUiEnabled()
		&& !_subsectionTopBar
		&& !_childList
		&& (_layout != Layout::Child)
		&& !_searchControls->isHidden()
		&& (_scroll->y() >= st::topBarHeight)
		&& (width() >= 2 * st::topBarHeight));
		const auto telewhiteStamp = [&] {
			auto result = quint64(_search->isHidden() ? 1 : 0)
				+ quint64(_mainMenu.toggle->isHidden() ? 2 : 0)
				+ quint64((_chatFilters && !_chatFilters->isHidden())
					? 4
					: 0);
			const auto mix = [&](QRect rect) {
				result = result * 1000003ULL
					+ quint64(quint32(rect.x())) * 7ULL
					+ quint64(quint32(rect.y())) * 31ULL
					+ quint64(quint32(rect.width())) * 127ULL
					+ quint64(quint32(rect.height())) * 8191ULL;
			};
			mix(QRect(_searchControls->pos(), QSize(width(), _scroll->y())));
			mix(_search->geometry());
			mix(_mainMenu.toggle->geometry());
			if (_chatFilters) {
				mix(_chatFilters->geometry());
			}
			return result;
		}();
		auto telewhiteStale = (telewhiteOn != telewhiteWanted);
		if (telewhiteOn && telewhiteWanted) {
			telewhiteStale = !Telewhite::ListZonePaint(
				p,
				this,
				above.topLeft(),
				Telewhite::ListZoneKey(
					style::PaletteVersion(),
					Telewhite::GlassTuningRef().revision,
					above.size()))
				|| (property(
					Telewhite::kListZoneStampProperty).toULongLong()
					!= telewhiteStamp);
		}
		if (telewhiteStale
			&& !property(Telewhite::kListZoneQueuedProperty).toBool()) {
			setProperty(Telewhite::kListZoneQueuedProperty, true);
			InvokeQueued(this, [=] {
				setProperty(Telewhite::kListZoneQueuedProperty, false);
				listScrollUpdated();
			});
		}
	}''')

# A zone with no rows under it is the same while its shape is.
_place(
    ZONE,
    FRAME_H,
    r'''inline constexpr auto kListZoneOnProperty = "telewhiteListZoneOn";''',
    r'''inline constexpr auto kListZoneOnProperty = "telewhiteListZoneOn";

// Batch 57: a zone with no rows under it, where the islands of the zone
// are and a check of the zone that waits.
inline constexpr auto kListZonePlainProperty = "telewhiteListZonePlain";
inline constexpr auto kListZoneStampProperty = "telewhiteListZoneStamp";
inline constexpr auto kListZoneQueuedProperty = "telewhiteListZoneQueued";''')
_place(
    ZONE,
    FRAME_H,
    r'''		double tint,
		double line,
		qint64 key) {
	if (!widget || sharp.isNull()) {
		return false;
	}''',
    r'''		double tint,
		double line,
		qint64 key,
		bool plain = false,
		bool *same = nullptr) {
	if (!widget || sharp.isNull()) {
		return false;
	}''')
_place(
    ZONE,
    FRAME_H,
    r'''		mix(island.radius);
	}
	auto overlay = widget->property(
		kListZoneOverlayProperty).value<QImage>();''',
    r'''		mix(island.radius);
	}
	// Batch 57: a zone with no rows under it is the same while its shape
	// and its colors are, it is not made again.
	const auto stamp = (shape * 1000003ULL + quint64(bg.rgba())) * 1000003ULL
		+ quint64(qint64(tint * 4096.));
	const auto plainWas = widget->property(kListZonePlainProperty);
	if (plain
		&& plainWas.isValid()
		&& (plainWas.toULongLong() == stamp)
		&& (widget->property(kListZoneKeyProperty).toLongLong() == key)
		&& !widget->property(kListZoneProperty).value<QImage>().isNull()) {
		if (same) {
			*same = true;
		}
		return true;
	}
	auto overlay = widget->property(
		kListZoneOverlayProperty).value<QImage>();''')
_place(
    ZONE,
    FRAME_H,
    r'''	widget->setProperty(kListZoneProperty, QVariant::fromValue(zone));
	widget->setProperty(kListZoneKeyProperty, QVariant::fromValue(key));
	return true;''',
    r'''	widget->setProperty(kListZoneProperty, QVariant::fromValue(zone));
	widget->setProperty(kListZoneKeyProperty, QVariant::fromValue(key));
	widget->setProperty(
		kListZonePlainProperty,
		plain ? QVariant::fromValue(stamp) : QVariant());
	return true;''')

MORE = []

_place(
    MORE,
    THEMES_H,
    r'''	Graphite,
	Amoled,
	Custom,
};''',
    r'''	Graphite,
	Amoled,
	Custom,
	// Batch 57.
	Sky,
	Peach,
	Midnight,
	Lava,
	Amber,
	Fuchsia,
	Lime,
};''')
_place(
    MORE,
    THEMES,
    r'''#include "telewhite/telewhite_light_theme.h"''',
    r'''#include "telewhite/telewhite_light_theme.h"
#include "telewhite/telewhite_more_themes.h"''')
_place(
    MORE,
    THEMES,
    r'''constexpr auto kFileThemes = std::array{
	Theme::TelewhiteDay,
	Theme::Sakura,
	Theme::Mint,
	Theme::Amoled,
};''',
    r'''constexpr auto kFileThemes = std::array{
	Theme::TelewhiteDay,
	Theme::Sakura,
	Theme::Mint,
	Theme::Amoled,
	Theme::Sky,
	Theme::Peach,
};''')
_place(
    MORE,
    THEMES,
    r'''	Theme::Sunset,
	Theme::Cherry,
};

constexpr auto kPaperThemes = std::array{''',
    r'''	Theme::Sunset,
	Theme::Cherry,
	Theme::Midnight,
	Theme::Lava,
	Theme::Amber,
	Theme::Fuchsia,
	Theme::Lime,
};

constexpr auto kPaperThemes = std::array{''')
_place(
    MORE,
    THEMES,
    r'''	Theme::Graphite,
	Theme::Amoled,
};

[[nodiscard]] QColor Rgb(uint32 rgb) {''',
    r'''	Theme::Graphite,
	Theme::Amoled,
	Theme::Sky,
	Theme::Peach,
	Theme::Midnight,
	Theme::Lava,
	Theme::Amber,
	Theme::Fuchsia,
	Theme::Lime,
};

[[nodiscard]] QColor Rgb(uint32 rgb) {''')
_place(
    MORE,
    THEMES,
    r'''	case Theme::Graphite:
	case Theme::Amoled: return true;
	case Theme::TelegramDay:
	case Theme::TelewhiteDay:
	case Theme::Sakura:
	case Theme::Mint:
	case Theme::Custom: return false;''',
    r'''	case Theme::Graphite:
	case Theme::Amoled:
	case Theme::Midnight:
	case Theme::Lava:
	case Theme::Amber:
	case Theme::Fuchsia:
	case Theme::Lime: return true;
	case Theme::TelegramDay:
	case Theme::TelewhiteDay:
	case Theme::Sakura:
	case Theme::Mint:
	case Theme::Sky:
	case Theme::Peach:
	case Theme::Custom: return false;''')
_place(
    MORE,
    THEMES,
    r'''	case Theme::Mint: return u"telewhite-mint.tdesktop-palette"_q;''',
    r'''	case Theme::Mint: return u"telewhite-mint.tdesktop-palette"_q;
	case Theme::Sky: return u"telewhite-sky.tdesktop-palette"_q;
	case Theme::Peach: return u"telewhite-peach.tdesktop-palette"_q;''')
_place(
    MORE,
    THEMES,
    r'''	case Theme::Mint: return bytes(kMintPalette);''',
    r'''	case Theme::Mint: return bytes(kMintPalette);
	case Theme::Sky: return bytes(kSkyPalette);
	case Theme::Peach: return bytes(kPeachPalette);''')
_place(
    MORE,
    THEMES,
    r'''	case Theme::Amoled: return u"000000~010203~000000~030305"_q;''',
    r'''	case Theme::Amoled: return u"000000~010203~000000~030305"_q;
	case Theme::Sky: return u"c7d8f6~8cc0ef~c8cef9~91cae5"_q;
	case Theme::Peach: return u"f2d3be~f0ac95~edcfa9~efb3b0"_q;
	case Theme::Midnight: return u"1c253f~0a1627~2c2c4e~06131e"_q;
	case Theme::Lava: return u"3b1d17~250e0f~492515~1d0c10"_q;
	case Theme::Amber: return u"322405~211202~393004~1c0e05"_q;
	case Theme::Fuchsia: return u"331d33~1d1022~452339~140f1d"_q;
	case Theme::Lime: return u"1d2c11~131803~1a381d~131304"_q;''')
_place(
    MORE,
    THEMES,
    r'''	case Theme::Graphite: return Rgb(0x8f74e6);''',
    r'''	case Theme::Graphite: return Rgb(0x8f74e6);
	case Theme::Midnight: return Rgb(0x4c7df0);
	case Theme::Lava: return Rgb(0xe5534b);
	case Theme::Amber: return Rgb(0xdba032);
	case Theme::Fuchsia: return Rgb(0xc85ad8);
	case Theme::Lime: return Rgb(0x8fc13e);''')
_place(
    MORE,
    THEMES,
    r'''	case Theme::Amoled: return SimpleColors(
		Rgb(0x000000),
		Rgb(0x2b5278),
		Rgb(0x1c1d1f),
		Rgb(0x5288c1));''',
    r'''	case Theme::Amoled: return SimpleColors(
		Rgb(0x000000),
		Rgb(0x2b5278),
		Rgb(0x1c1d1f),
		Rgb(0x5288c1));
	case Theme::Sky: return SimpleColors(
		Rgb(0x77abeb),
		Rgb(0xd4e5fe),
		Rgb(0xffffff),
		Rgb(0xffffff));
	case Theme::Peach: return SimpleColors(
		Rgb(0xec9d74),
		Rgb(0xfee1d1),
		Rgb(0xffffff),
		Rgb(0xffffff));''')
_place(
    MORE,
    THEMES,
    r'''	case Theme::Custom: return &tr::lng_telewhite_theme_custom;
	}
	Unexpected("Theme in Telewhite::ThemePhrase.");
}''',
    r'''	case Theme::Custom: return &tr::lng_telewhite_theme_custom;
	// Batch 57: these are named in MoreThemeName().
	case Theme::Sky:
	case Theme::Peach:
	case Theme::Midnight:
	case Theme::Lava:
	case Theme::Amber:
	case Theme::Fuchsia:
	case Theme::Lime: return &tr::lng_telewhite_theme_custom;
	}
	Unexpected("Theme in Telewhite::ThemePhrase.");
}

// Batch 57: the names of the new themes, empty for the older ones.
[[nodiscard]] QString MoreThemeName(Theme theme) {
	switch (theme) {
	case Theme::Sky: return u"Небо"_q;
	case Theme::Peach: return u"Персик"_q;
	case Theme::Midnight: return u"Полночь"_q;
	case Theme::Lava: return u"Лава"_q;
	case Theme::Amber: return u"Янтарь"_q;
	case Theme::Fuchsia: return u"Фуксия"_q;
	case Theme::Lime: return u"Лайм"_q;
	default: return QString();
	}
}''')
_place(
    MORE,
    THEMES,
    r'''		Theme::Sakura,
		Theme::Mint,
	};
}''',
    r'''		Theme::Sakura,
		Theme::Mint,
		Theme::Sky,
		Theme::Peach,
	};
}''')
_place(
    MORE,
    THEMES,
    r'''		Theme::Graphite,
		Theme::Amoled,
	};
}''',
    r'''		Theme::Graphite,
		Theme::Amoled,
		Theme::Midnight,
		Theme::Lava,
		Theme::Amber,
		Theme::Fuchsia,
		Theme::Lime,
	};
}''')
_place(
    MORE,
    THEMES,
    r'''rpl::producer<QString> ThemeName(Theme theme) {
	return (*ThemePhrase(theme))();
}

QString ThemeNameNow(Theme theme) {
	return (*ThemePhrase(theme))(tr::now);
}''',
    r'''rpl::producer<QString> ThemeName(Theme theme) {
	if (const auto name = MoreThemeName(theme); !name.isEmpty()) {
		return rpl::single(name);
	}
	return (*ThemePhrase(theme))();
}

QString ThemeNameNow(Theme theme) {
	if (const auto name = MoreThemeName(theme); !name.isEmpty()) {
		return name;
	}
	return (*ThemePhrase(theme))(tr::now);
}''')

ADS = []

# More of the hashtags the channels mark the ads with.
_edit(
    TWEAKS,
    r'''	static const auto tags = std::array<QString, 5>{ {
		u"#реклама"_q,
		u"#ad"_q,
		u"#ads"_q,
		u"#промо"_q,
		u"#sponsored"_q,
	} };''',
    r'''	// Batch 57: more of them.
	static const QString tags[] = {
		u"#реклама"_q,
		u"#рекламныйпост"_q,
		u"#рекламный_пост"_q,
		u"#направахрекламы"_q,
		u"#на_правах_рекламы"_q,
		u"#ad"_q,
		u"#ads"_q,
		u"#advert"_q,
		u"#advertisement"_q,
		u"#промо"_q,
		u"#promo"_q,
		u"#sponsored"_q,
		u"#спонсор"_q,
		u"#партнерскийпост"_q,
		u"#партнёрскийпост"_q,
		u"#партнерский_пост"_q,
		u"#партнёрский_пост"_q,
		u"#партнерскийматериал"_q,
		u"#партнёрскийматериал"_q,
	};''')

# The words the law marks an ad with, and the ad of a named company.
_edit(
    TWEAKS,
    r'''[[nodiscard]] bool LooksLikeAd(const TextWithEntities &text) {
	const auto &string = text.text;
	if (HasAdToken(string)) {
		return true;
	}''',
    r'''// Batch 57: a word or several of them as they are, not a part of a
// longer word. The place of it or -1.
[[nodiscard]] int FindAdWords(
		const QString &text,
		const QString &words,
		int from) {
	const auto length = int(text.size());
	const auto size = int(words.size());
	while (from < length) {
		const auto index = int(text.indexOf(words, from, Qt::CaseInsensitive));
		if (index < 0) {
			return -1;
		}
		const auto till = index + size;
		const auto before = (index > 0) ? text[index - 1] : QChar(' ');
		const auto after = (till < length) ? text[till] : QChar(' ');
		if (!before.isLetterOrNumber() && !after.isLetterOrNumber()) {
			return index;
		}
		from = index + 1;
	}
	return -1;
}

// Batch 57: the words an ad is marked with, and "Реклама" together
// with the tax number of the advertiser ("ИНН" and ten digits or more).
[[nodiscard]] bool HasAdPhrase(const QString &text) {
	static const QString phrases[] = {
		u"на правах рекламы"_q,
		u"рекламный пост"_q,
		u"рекламная публикация"_q,
		u"партнерский пост"_q,
		u"партнёрский пост"_q,
		u"партнерский материал"_q,
		u"партнёрский материал"_q,
		u"спонсорский пост"_q,
		u"о рекламодателе"_q,
		u"sponsored post"_q,
	};
	for (const auto &phrase : phrases) {
		if (FindAdWords(text, phrase, 0) >= 0) {
			return true;
		}
	}
	if (FindAdWords(text, u"реклама"_q, 0) < 0) {
		return false;
	}
	const auto tax = u"инн"_q;
	const auto length = int(text.size());
	for (auto from = 0; from < length;) {
		const auto index = FindAdWords(text, tax, from);
		if (index < 0) {
			return false;
		}
		auto i = index + int(tax.size());
		while ((i < length)
			&& (text[i].isSpace()
				|| (text[i] == QChar(':'))
				|| (text[i] == QChar(0x2116)))) {
			++i;
		}
		auto digits = 0;
		while ((i < length) && text[i].isDigit()) {
			++digits;
			++i;
		}
		if (digits >= 10) {
			return true;
		}
		from = index + 1;
	}
	return false;
}

[[nodiscard]] bool LooksLikeAd(const TextWithEntities &text) {
	const auto &string = text.text;
	if (HasAdToken(string) || HasAdPhrase(string)) {
		return true;
	}''')

# The advertising id in the link of a button or of the link preview.
_edit(
    TWEAKS,
    r'''[[nodiscard]] bool CachedLooksLikeAd(not_null<const HistoryItem*> item) {''',
    r'''// Batch 57: the advertising id in the link of a button under the post
// or of its link preview.
[[nodiscard]] bool HasAdLink(not_null<const HistoryItem*> item) {
	if (const auto markup = item->Get<HistoryMessageReplyMarkup>()) {
		for (const auto &row : markup->data.rows) {
			for (const auto &button : row) {
				if ((button.type == HistoryMessageMarkupButton::Type::Url)
					&& HasAdToken(QString::fromUtf8(button.data))) {
					return true;
				}
			}
		}
	}
	if (const auto media = item->media()) {
		if (const auto page = media->webpage()) {
			return HasAdToken(page->url);
		}
	}
	return false;
}

[[nodiscard]] bool CachedLooksLikeAd(not_null<const HistoryItem*> item) {''')
_edit(
    TWEAKS,
    r'''i->second.ad = LooksLikeAd(text);''',
    r'''i->second.ad = LooksLikeAd(text) || HasAdLink(item);''')
_place(
    ADS,
    TWEAKS,
    r'''#include "history/history_item.h"
#include "main/main_session.h"''',
    r'''#include "history/history_item.h"
#include "history/history_item_components.h"
#include "data/data_media_types.h"
#include "data/data_web_page.h"
#include "main/main_session.h"''')

# The text of a hidden ad is not shown in the chats list either.
_edit(
    TWEAKS,
    r'''bool HiddenFromBlocked(not_null<const HistoryItem*> item) {
	// "Hide ads": the ad posts of the channels are hidden the same way.''',
    r'''bool HiddenAsAd(not_null<const HistoryItem*> item) {
	return HiddenAdPost(item);
}

bool HiddenFromBlocked(not_null<const HistoryItem*> item) {
	// "Hide ads": the ad posts of the channels are hidden the same way.''')
_place(
    ADS,
    TWEAKS_H,
    r'''[[nodiscard]] bool HiddenFromBlocked(not_null<const HistoryItem*> item);''',
    r'''[[nodiscard]] bool HiddenFromBlocked(not_null<const HistoryItem*> item);

// Batch 57: a post of a channel that "Hide ads" hides.
[[nodiscard]] bool HiddenAsAd(not_null<const HistoryItem*> item);''')
_place(
    ADS,
    ITEM,
    r'''ItemPreview HistoryItem::toPreview(ToPreviewOptions options) const {
	if (isService()) {
		const_cast<HistoryItem*>(this)->resolveDependent();''',
    r'''ItemPreview HistoryItem::toPreview(ToPreviewOptions options) const {
	// Telewhite, batch 57: the text of a hidden ad is not shown in the
	// chats list and in the notifications either.
	if (Telewhite::HiddenAsAd(this)) {
		auto telewhiteResult = ItemPreview();
		telewhiteResult.text.text = u"Реклама скрыта"_q;
		return telewhiteResult;
	}
	if (isService()) {
		const_cast<HistoryItem*>(this)->resolveDependent();''')

# A hidden ad post makes no notification.
_place(
    ADS,
    NOTIFY,
    r'''#include "window/window_session_controller.h"''',
    r'''#include "window/window_session_controller.h"
#include "telewhite/telewhite_tweaks.h"''')
_place(
    ADS,
    NOTIFY,
    r'''		|| !thread->currentNotification()
		|| (messageType && item->skipNotification())''',
    r'''		|| !thread->currentNotification()
		|| (messageType && item->skipNotification())
		|| (messageType && Telewhite::HiddenAsAd(item))''')


FEATURES = [
    {
        'id': 'snow-fast-win',
        'title': 'the fast snow works on Windows',
        'pieces': SNOW,
    },
    {
        'id': 'list-zone-steady',
        'title': 'the glass above the chats list does not go away',
        'pieces': ZONE,
    },
    {
        'id': 'more-themes',
        'title': 'seven themes more',
        'pieces': MORE,
    },
    {
        'id': 'ads-more',
        'title': 'more of the ads are hidden',
        'pieces': ADS,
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
