'''
This file is part of Telewhite, a fork of Telegram Desktop.

For license and copyright information please follow this link:
https://github.com/telegramdesktop/tdesktop/blob/master/LEGAL

Batch 56, the deep speed. The new code is in telewhite/telewhite_live.h.

The glass bars of a chat (the header, the pinned message, the call, the
requests, the translation) read what is painted under them right from
the picture of the window: the list is not rendered for them a second
time and the wallpaper is not painted for each of them. The bars are not
opaque for Qt anymore, so the list paints itself under them.

The strip of the messages below the list, for the glass of the input
capsule, is shifted with the scroll and only the rows that came into it
are rendered. The shadow, the cut and the rim of the capsule are kept as
pictures.

The snow moves its flakes in the picture of the window and puts back
what was under them: the chats and the messages are not painted again
thirty times a second.

A frost of the window under a layer and under the emoji panel is made
of the pixels the window shows, the window is not painted for it again.

The frames of a main window are timed with the widgets that painted
them, the numbers go to telewhite_perf.txt in the working folder and
the glass skips a frame while the frames are slow.
See telewhite_patch.py for the format and docs/TELEWHITE_BATCH_56.md.
'''
import os
import sys

import telewhite_patch
import telewhite_patch_batch55
from telewhite_patch_batch48 import _edit, _place

GLASS = 'Telegram/SourceFiles/telewhite/telewhite_glass.h'
BACKDROP = 'Telegram/SourceFiles/telewhite/telewhite_glass_backdrop.h'
SNOWFALL = 'Telegram/SourceFiles/telewhite/telewhite_snowfall.cpp'
LAYERS = 'Telegram/lib_ui/ui/layers/layer_widget.cpp'
PANEL = 'Telegram/SourceFiles/chat_helpers/tabbed_panel.cpp'

LIVE = []

# The island of a bar made of the pixels of the window is kept apart
# from the one made of the wallpaper.
_place(
    LIVE,
    GLASS,
    r'''struct GlassBackdropCache {
	QImage image;
	QRect slice;
	QSize fill;
	quint64 key = 0;
};''',
    r'''struct GlassBackdropCache {
	QImage image;
	QRect slice;
	QSize fill;
	quint64 key = 0;

	// Batch 56: the island made of the pixels of the window.
	QImage live;
	quint64 liveKey = 0;
	quint64 liveHash = 0;
	qint64 liveMade = 0;
	QPointer<QTimer> refresh;
	quint64 refreshKey = 0;
	bool requested = false;
};''')

_place(
    LIVE,
    BACKDROP,
    r'''#include "telewhite/telewhite_liquid_fast.h"''',
    r'''#include "telewhite/telewhite_liquid_fast.h"
#include "telewhite/telewhite_live.h"''')

_place(
    LIVE,
    BACKDROP,
    r'''inline bool PaintGlassIsland(
		QPainter &p,
		not_null<QWidget*> widget,
		QRect rect,
		GlassBackdropCache &cache,
		QColor tint,
		bool top) {
	const auto source = ResolveGlassSource(widget);
	if (!source) {
		return false;
	}''',
    r'''// Batch 56: the bars read the pixels of the window. The list of a chat
// is rendered for them only while that can't be done.
[[nodiscard]] inline bool &GlassLiveOk() {
	static auto result = false;
	return result;
}

// A bar as an island made of what is painted under it in this pass: the
// wallpaper with the messages, as they are in the picture of the window.
// False: the island has to be made of the wallpaper as before.
inline bool PaintGlassIslandLive(
		QPainter &p,
		not_null<QWidget*> widget,
		QWidget *section,
		QRect rect,
		GlassBackdropCache &cache,
		QColor tint,
		bool top) {
	const auto side = style::ConvertScale(kGlassIslandSide);
	const auto island = rect.marginsRemoved(QMargins(
		side,
		style::ConvertScale(top ? kGlassIslandTop : kGlassIslandGap),
		side,
		style::ConvertScale(top ? kGlassIslandBottom : kGlassIslandGap)));
	if ((island.width() < 4 * side) || (island.height() < 4 * side)) {
		return false;
	}
	const auto ratio = style::DevicePixelRatio();
	const auto chosen = OptionNow(Option::UiRadius);
	auto key = GlassKeyMix(GlassTuningRef().revision, quint64(tint.rgba()));
	key = GlassKeyMix(key, quint64(chosen) * 2 + (top ? 1 : 0) + 56);
	key = GlassKeyMix(key, quint64(style::Scale()));
	key = GlassKeyMix(
		key,
		(quint64(rect.width()) << 32)
			^ (quint64(rect.height()) << 8)
			^ quint64(ratio));
	const auto defer = [&](int delay) {
		const auto raw = widget.get();
		if (!raw->isVisible()) {
			return;
		}
		if (!cache.refresh || cache.refresh->parent() != raw) {
			if (cache.refresh) {
				cache.refresh->stop();
				cache.refresh->deleteLater();
			}
			cache.refresh = new QTimer(raw);
			cache.refresh->setSingleShot(true);
			QObject::connect(cache.refresh.data(), &QTimer::timeout, raw, [=] {
				if (raw->isVisible()) {
					raw->update();
				}
			});
		}
		if (!cache.refresh->isActive() || cache.refresh->remainingTime() > delay) {
			cache.refresh->start(delay);
		}
	};
	const auto cached = [&] {
		if (cache.live.isNull() || (cache.liveKey != key)) {
			return false;
		}
		p.drawImage(rect.topLeft(), cache.live);
		return true;
	};
	auto target = LiveTarget();
	if (!LiveTargetOf(p, widget, target)) {
		if (LiveOnScreen(p, widget)) {
			// The picture of the window can't be read here at all.
			GlassLiveOk() = false;
			return false;
		}
		// A grab for an animation shows the island of the screen.
		return cached();
	}
	// The bars were opaque: nothing was painted under them at all.
	auto opaque = false;
	for (auto parent = widget.get()
		; parent && (parent != section)
		; parent = parent->parentWidget()) {
		if (parent->testAttribute(Qt::WA_OpaquePaintEvent)) {
			parent->setAttribute(Qt::WA_OpaquePaintEvent, false);
			opaque = true;
		}
	}
	if (opaque) {
		widget->update();
		return cached();
	}
	const auto place = QRect(
		target.shift + rect.topLeft() * ratio,
		rect.size() * ratio);
	if (target.ratio != ratio) {
		// A window of another pixel ratio: as before.
		GlassLiveOk() = false;
		return false;
	} else if (!target.image->rect().contains(place)
		|| !LiveCovers(target.clip, place)) {
		// Only a part of the bar is painted, the island is as it was.
		return cached();
	}
	const auto now = PerfNow();
	if (!cache.live.isNull()
		&& (cache.liveKey == key)
		&& PerfBusy()
		&& (now - cache.liveMade < 30 * 1000000LL)) {
		// The frames are slow: the glass skips this one and is made
		// again when the list stops.
		defer(32);
		PerfAdd("skip", 0);
		return cached();
	}
	const auto block = kGlassDownscale * ratio;
	auto reduced = LiveReduce(*target.image, place, block);
	if (reduced.isNull()) {
		return cached();
	}
	if (cache.refresh && cache.refresh->isActive()) {
		cache.refresh->stop();
	}
	cache.requested = false;
	const auto hash = LiveHash(reduced);
	GlassLiveOk() = true;
	if (!cache.live.isNull()
		&& (cache.liveKey == key)
		&& (cache.liveHash == hash)) {
		PerfAdd("same", PerfNow() - now);
		return cached();
	}
	auto backdrop = LiquidBackdrop();
	backdrop.image = Images::BlurLargeImage(
		std::move(reduced),
		std::max(style::ConvertScale(GlassTuningRef().blurRadius), 1));
	backdrop.kx = 1. / block;
	backdrop.ky = 1. / block;
	backdrop.ox = 0.5 / block - 0.5;
	backdrop.oy = 0.5 / block - 0.5;
	const auto radius = double(style::ConvertScale((chosen > 0)
		? std::clamp(chosen, 8, top ? 22 : 16)
		: (top ? 18 : 15)));
	const auto dark = (tint.lightnessF() < 0.5);
	auto look = GlassLook(dark);
	look.tint = std::min(look.tint + 0.1, 0.92);
	const auto shape = QRectF(island.translated(-rect.topLeft()));
	const auto line = style::ConvertScaleExact(1.);
	auto glass = LiquidFastBody(
		backdrop,
		rect.size() * ratio,
		float64(ratio),
		shape,
		radius,
		LiquidBodyColor(tint, dark),
		look,
		line);
	if (glass.isNull()) {
		return cached();
	}
	{
		// The painter is gone before the picture is kept.
		auto q = QPainter(&glass);
		q.drawImage(0, 0, LiquidDecoFor(
			glass.size(),
			float64(ratio),
			shape,
			radius,
			look,
			line));
	}
	cache.live = std::move(glass);
	cache.liveKey = key;
	cache.liveHash = hash;
	cache.liveMade = now;
	PerfAdd("live", PerfNow() - now);
	p.drawImage(rect.topLeft(), cache.live);
	return true;
}

inline bool PaintGlassIsland(
		QPainter &p,
		not_null<QWidget*> widget,
		QRect rect,
		GlassBackdropCache &cache,
		QColor tint,
		bool top) {
	const auto section = GlassSection(widget);
	if (!section) {
		return false;
	}
	// Batch 56: of the pixels of the window when that can be done.
	if (PaintGlassIslandLive(p, widget, section, rect, cache, tint, top)) {
		return true;
	}
	const auto source = ResolveGlassSource(widget, section);
	if (!source) {
		return false;
	}''')

# The list is rendered for the bars only while they can't read the
# picture of the window. The piece of the batch 55 kept a copy of both
# pictures to compare them, the copy made the strip below the list
# shared, it could not be shifted in place.
_edit(
    SNOWFALL,
    r'''		const auto before = _content;
	const auto margin = style::ConvertScale(kGlassBlurMargin);
	const auto local = QRect(
		0,
		0,
		_scroll->width(),
		std::min(_inset + margin, _scroll->height()));''',
    r'''	// Batch 56: the bars read the pixels of the window themselves,
	// see PaintGlassIslandLive(), the list is not rendered for them.
	const auto topWas = !_content.image.isNull();
	const auto whole = std::exchange(_whole, false);
	const auto margin = style::ConvertScale(kGlassBlurMargin);
	const auto local = QRect(
		0,
		0,
		_scroll->width(),
		GlassLiveOk() ? 0 : std::min(_inset + margin, _scroll->height()));''')
LIVE.append({
    'file': SNOWFALL,
    'find': r'''		auto p = QPainter(&image);
		const auto position = inner->mapTo(_scroll.get(), QPoint());
		GlassCapturingFlag() = true;
		inner->render(
			&p,
			QPoint(),
			QRegion(local.translated(-position)),
			QWidget::DrawChildren);
		GlassCapturingFlag() = false;
	}''',
    'replace': r'''		// Batch 56: nothing to render when the bars are live.
		const auto position = inner->mapTo(_scroll.get(), QPoint());
		if (!local.isEmpty()) {
			auto p = QPainter(&image);
			GlassCapturingFlag() = true;
			inner->render(
				&p,
				QPoint(),
				QRegion(local.translated(-position)),
				QWidget::DrawChildren);
			GlassCapturingFlag() = false;
		}
	}''',
})
_edit(
    SNOWFALL,
    r'''		captureBelow(inner, margin);
	// Batch 55: the same pictures as before, the bars stay as they are.
	const auto same = [](const QImage &a, const QImage &b) {
		return (a.isNull() && b.isNull())
			|| (!a.isNull()
				&& !b.isNull()
				&& (a.size() == b.size())
				&& (a.sizeInBytes() == b.sizeInBytes())
				&& (std::memcmp(
					a.constBits(),
					b.constBits(),
					size_t(a.sizeInBytes())) == 0));
	};
	if ((before.rect == _content.rect)
		&& (before.belowRect == _content.belowRect)
		&& same(before.image, _content.image)
		&& same(before.below, _content.below)) {
		_spent = timer.nsecsElapsed();
		return;
	}
	++_content.revision;
	updateBars();
	_spent = timer.nsecsElapsed();''',
    r'''	// Batch 56: nothing was rendered and nothing was shifted, the bars
	// and the input capsule stay as they are.
	const auto below = captureBelow(inner, margin, whole);
	_spent = timer.nsecsElapsed();
	PerfAdd("capture", _spent);
	if (!below && !topWas && _content.image.isNull()) {
		return;
	}
	++_content.revision;
	updateBars();''')
_edit(
    SNOWFALL,
    r'''		widget->update();
	}
	// The input capsule shows the messages below the list.''',
    r'''		// Batch 56: a live bar is painted again by the scroll itself.
		if (!GlassLiveOk()) {
			widget->update();
		}
	}
	// The input capsule shows the messages below the list.''')

# The strip below the list: shifted with the scroll, only its new rows
# are rendered.
_edit(
    SNOWFALL,
    r'''	void captureBelow(not_null<QWidget*> inner, int margin);''',
    r'''	[[nodiscard]] bool captureBelow(
		not_null<QWidget*> inner,
		int margin,
		bool whole);''')
_edit(
    SNOWFALL,
    r'''	base::Timer _delayed;
	crl::time _started = 0;
	qint64 _spent = 0;''',
    r'''	base::Timer _delayed;
	base::Timer _settle;
	crl::time _started = 0;
	qint64 _spent = 0;
	QRect _belowWanted;
	QSize _belowInner;
	int _belowPalette = 0;
	bool _whole = true;''')
_edit(
    SNOWFALL,
    r''', _delayed([=] { capture(); }) {''',
    r''', _delayed([=] { capture(); })
, _settle([=] { _whole = true; schedule(); }) {''')
_edit(
    SNOWFALL,
    r'''void GlassScroll::captureBelow(not_null<QWidget*> inner, int margin) {
	const auto origin = _scroll->mapTo(_section.get(), QPoint());
	const auto bottom = origin.y() + _scroll->height();
	const auto room = std::min(
		_section->height() - bottom,
		style::ConvertScale(180));
	const auto local = QRect(
		0,
		_scroll->height() - margin,
		_scroll->width(),
		room + margin);
	const auto wanted = local.translated(
		-inner->mapTo(_scroll.get(), QPoint()));
	const auto source = wanted.intersected(inner->rect());
	if ((room <= 0) || source.isEmpty()) {
		_content.below = QImage();
		_content.belowRect = QRect();
		return;
	}
	const auto ratio = style::DevicePixelRatio();
	auto image = QImage(
		local.size() * ratio,
		QImage::Format_ARGB32_Premultiplied);
	image.setDevicePixelRatio(ratio);
	image.fill(Qt::transparent);
	{
		auto p = QPainter(&image);
		GlassCapturingFlag() = true;
		inner->render(
			&p,
			source.topLeft() - wanted.topLeft(),
			QRegion(source),
			QWidget::DrawChildren);
		GlassCapturingFlag() = false;
	}
	_content.below = std::move(image);
	_content.belowRect = QRect(origin + local.topLeft(), local.size());
}''',
    r'''//
// Batch 56: the strip moves with the list, so its picture is shifted
// and only the rows that came into it are rendered. It is rendered whole
// when anything but the place of the list changed and soon after the
// list stopped. True: the picture is not the same as it was.
bool GlassScroll::captureBelow(
		not_null<QWidget*> inner,
		int margin,
		bool whole) {
	const auto origin = _scroll->mapTo(_section.get(), QPoint());
	const auto bottom = origin.y() + _scroll->height();
	const auto room = std::min(
		_section->height() - bottom,
		style::ConvertScale(180));
	const auto local = QRect(
		0,
		_scroll->height() - margin,
		_scroll->width(),
		room + margin);
	const auto wanted = local.translated(
		-inner->mapTo(_scroll.get(), QPoint()));
	const auto source = wanted.intersected(inner->rect());
	if ((room <= 0) || source.isEmpty()) {
		const auto had = !_content.below.isNull();
		_content.below = QImage();
		_content.belowRect = QRect();
		_belowWanted = QRect();
		return had;
	}
	const auto ratio = style::DevicePixelRatio();
	const auto palette = style::PaletteVersion();
	const auto place = QRect(origin + local.topLeft(), local.size());
	const auto shift = wanted.y() - _belowWanted.y();
	const auto moved = !whole
		&& !_content.below.isNull()
		&& (_content.below.size() == local.size() * ratio)
		&& (_content.belowRect == place)
		&& (_belowWanted.size() == wanted.size())
		&& (_belowWanted.x() == wanted.x())
		&& (_belowInner == inner->size())
		&& (_belowPalette == palette)
		&& (std::abs(shift) < wanted.height());
	if (moved && !shift) {
		return false;
	}
	auto fresh = wanted;
	if (moved) {
		const auto line = _content.below.bytesPerLine();
		const auto bits = _content.below.bits();
		const auto kept = size_t(wanted.height() - std::abs(shift))
			* size_t(ratio)
			* size_t(line);
		const auto skip = qsizetype(std::abs(shift)) * ratio * line;
		if (shift > 0) {
			std::memmove(bits, bits + skip, kept);
			fresh = QRect(
				wanted.x(),
				wanted.y() + wanted.height() - shift,
				wanted.width(),
				shift);
		} else {
			std::memmove(bits + skip, bits, kept);
			fresh = QRect(wanted.x(), wanted.y(), wanted.width(), -shift);
		}
		std::memset(
			bits + qsizetype(fresh.y() - wanted.y()) * ratio * line,
			0,
			size_t(fresh.height()) * size_t(ratio) * size_t(line));
		_settle.callOnce(kGlassSettle);
	} else {
		auto image = QImage(
			local.size() * ratio,
			QImage::Format_ARGB32_Premultiplied);
		image.setDevicePixelRatio(ratio);
		image.fill(Qt::transparent);
		_content.below = std::move(image);
	}
	const auto part = fresh.intersected(inner->rect());
	if (!part.isEmpty()) {
		auto p = QPainter(&_content.below);
		GlassCapturingFlag() = true;
		inner->render(
			&p,
			part.topLeft() - wanted.topLeft(),
			QRegion(part),
			QWidget::DrawChildren);
		GlassCapturingFlag() = false;
	}
	_content.belowRect = place;
	_belowWanted = wanted;
	_belowInner = inner->size();
	_belowPalette = palette;
	return true;
}''')
_edit(
    SNOWFALL,
    r'''constexpr auto kGlassWaitMax = crl::time(120);''',
    r'''constexpr auto kGlassWaitMax = crl::time(120);

// Batch 56: the strip below the list is rendered whole this long after
// the list stopped, while it is scrolled the strip is shifted.
constexpr auto kGlassSettle = crl::time(180);''')

# The frame around the input capsule is made again on every step of the
# scroll: its shadow, its cut and its rim are pictures now.
LIVE.append({
    'file': SNOWFALL,
    'find': r'''struct ComposeFrame {
	QImage image;''',
    'replace': r'''struct ComposeFrame {
	QImage image;
	// Batch 56: what doesn't change while the list is scrolled.
	QImage deco;
	QImage cut;
	quint64 decoKey = 0;''',
})
_edit(
    SNOWFALL,
    r'''void PaintComposeRim(QPainter &p, QRect capsule);

void ValidateComposeFrame(''',
    r'''void PaintComposeRim(QPainter &p, QRect capsule);

// Batch 56: the shadow of the capsule with its rim and the shape that
// is cut out of the frame, the same while the list is scrolled.
void ValidateComposeDeco(ComposeFrame &frame, QRect capsule, QSize outer) {
	const auto ratio = style::DevicePixelRatio();
	const auto dark = ComposeDark();
	auto key = GlassKeyMix(
		GlassTuningRef().revision,
		quint64(dark ? 1 : 0)
			+ quint64(ratio) * 2
			+ quint64(style::Scale()) * 16);
	key = GlassKeyMix(
		key,
		(quint64(capsule.x()) << 48)
			^ (quint64(capsule.y()) << 32)
			^ (quint64(capsule.width()) << 16)
			^ quint64(capsule.height()));
	key = GlassKeyMix(
		key,
		(quint64(outer.width()) << 20) ^ quint64(outer.height()));
	if (!frame.deco.isNull() && (frame.decoKey == key)) {
		return;
	}
	const auto radius = ComposeRadius(capsule);
	const auto shape = QRectF(capsule);
	auto cut = QImage(outer * ratio, QImage::Format_ARGB32_Premultiplied);
	cut.setDevicePixelRatio(ratio);
	cut.fill(Qt::transparent);
	{
		auto q = QPainter(&cut);
		auto hq = PainterHighQualityEnabler(q);
		q.setPen(Qt::NoPen);
		q.setBrush(QColor(0, 0, 0));
		q.drawRoundedRect(shape, radius, radius);
	}
	auto deco = QImage(outer * ratio, QImage::Format_ARGB32_Premultiplied);
	deco.setDevicePixelRatio(ratio);
	deco.fill(Qt::transparent);
	{
		auto q = QPainter(&deco);
		auto hq = PainterHighQualityEnabler(q);
		q.setPen(Qt::NoPen);
		for (auto i = 0; i != 3; ++i) {
			const auto grow = style::ConvertScaleExact(1. + i);
			q.setBrush(QColor(0, 0, 0, dark ? (28 - i * 8) : (18 - i * 5)));
			q.drawRoundedRect(
				shape.adjusted(-grow, -grow / 2., grow, grow * 1.5),
				radius + grow,
				radius + grow);
		}
		q.setCompositionMode(QPainter::CompositionMode_DestinationOut);
		q.setBrush(QColor(0, 0, 0));
		q.drawRoundedRect(shape, radius, radius);
		q.setCompositionMode(QPainter::CompositionMode_SourceOver);
		q.setBrush(Qt::NoBrush);
		PaintComposeRim(q, capsule);
	}
	frame.cut = std::move(cut);
	frame.deco = std::move(deco);
	frame.decoKey = key;
}

void ValidateComposeFrame(''')
LIVE.append({
    'file': SNOWFALL,
    'find': r'''		auto hq = PainterHighQualityEnabler(q);
		const auto radius = ComposeRadius(capsule);
		const auto dark = ComposeDark();
		const auto shape = QRectF(capsule);
		q.setPen(Qt::NoPen);
		for (auto i = 0; i != 3; ++i) {
			const auto grow = style::ConvertScaleExact(1. + i);
			q.setBrush(QColor(0, 0, 0, dark ? (28 - i * 8) : (18 - i * 5)));
			q.drawRoundedRect(
				shape.adjusted(-grow, -grow / 2., grow, grow * 1.5),
				radius + grow,
				radius + grow);
		}''',
    'replace': r'''		// Batch 56: the shadow, the cut and the rim are pictures.
		ValidateComposeDeco(frame, capsule, outer);''',
})
_edit(
    SNOWFALL,
    r'''		q.setCompositionMode(QPainter::CompositionMode_DestinationOut);
		q.setBrush(QColor(0, 0, 0));
		q.drawRoundedRect(shape, radius, radius);

		// Batch 55: the rim was stroked on every paint of the capsule.
		q.setCompositionMode(QPainter::CompositionMode_SourceOver);
		q.setBrush(Qt::NoBrush);
		PaintComposeRim(q, capsule);
	}
	frame.image = std::move(image);''',
    r'''		q.setCompositionMode(QPainter::CompositionMode_DestinationOut);
		q.drawImage(0, 0, frame.cut);
		q.setCompositionMode(QPainter::CompositionMode_SourceOver);
		q.drawImage(0, 0, frame.deco);
	}
	frame.image = std::move(image);''')

# A frost of the window is made of the pixels the window shows now.
_edit(
    LAYERS,
    r'''		auto frost = Telewhite::SheetFrost(
			Ui::GrabWidget(parentWidget()).toImage());''',
    r'''		// Batch 56: the window is not painted again for its frost, the
		// pixels it shows now are taken.
		const auto shown = Telewhite::LiveStoreFresh(
			parentWidget(),
			parentWidget()->rect());
		auto frost = Telewhite::SheetFrost(shown.isNull()
			? Ui::GrabWidget(parentWidget()).toImage()
			: shown);''')
_edit(
    PANEL,
    r'''	_telewhiteBehind = Telewhite::SheetFrost(
		Ui::GrabWidgetToImage(outer, place),
		4);''',
    r'''	// Batch 56: the pixels the window shows there, not a new paint.
	const auto shown = Telewhite::LiveStoreFresh(outer, place);
	_telewhiteBehind = Telewhite::SheetFrost(
		shown.isNull() ? Ui::GrabWidgetToImage(outer, place) : shown,
		4);''')

SNOW = []

# The snow: the flakes are moved in the picture of the window.
SNOW.append({
    'file': SNOWFALL,
    'find': r'''private:
	struct Flake {
		double x = 0.;
		double y = 0.;
		double speed = 0.;
		double sway = 0.;
		double phase = 0.;
		double radius = 0.;
		double opacity = 0.;
	};

	void setActive(bool active);
	void refill();
	void respawn(Flake &flake, bool anywhere);
	void tick();
	[[nodiscard]] QRect flakeRect(const Flake &flake) const;

	std::vector<Flake> _flakes;''',
    'replace': r'''private:
	void setActive(bool active);
	void refill();
	void respawn(SnowFlake &flake, bool anywhere);
	void tick();
	[[nodiscard]] QRect flakeRect(const SnowFlake &flake) const;

	// Batch 56: the flakes are moved right in the picture of the window,
	// see telewhite/telewhite_live.h.
	SnowField _field;
	std::vector<QRect> _places;''',
})
SNOW.append({
    'file': SNOWFALL,
    'find': r'''		_timer.cancel();
		_flakes.clear();''',
    'replace': r'''_timer.cancel();
		_field.flakes.clear();''',
})
SNOW.append({
    'file': SNOWFALL,
    'find': r'''	const auto was = int(_flakes.size());
	_flakes.resize(count);
	for (auto i = was; i < count; ++i) {
		respawn(_flakes[i], true);
	}''',
    'replace': r'''	const auto was = int(_field.flakes.size());
	_field.flakes.resize(size_t(count));
	for (auto i = was; i < count; ++i) {
		respawn(_field.flakes[size_t(i)], true);
	}''',
})
SNOW.append({
    'file': SNOWFALL,
    'find': r'''void SnowOverlay::respawn(Flake &flake, bool anywhere) {''',
    'replace': r'''void SnowOverlay::respawn(SnowFlake &flake, bool anywhere) {''',
})
SNOW.append({
    'file': SNOWFALL,
    'find': r'''QRect SnowOverlay::flakeRect(const Flake &flake) const {''',
    'replace': r'''QRect SnowOverlay::flakeRect(const SnowFlake &flake) const {''',
})
SNOW.append({
    'file': SNOWFALL,
    'find': r'''	auto region = QRegion();
	for (auto &flake : _flakes) {
		region += flakeRect(flake);
		flake.y += flake.speed * speed * dt;
		flake.phase += dt * 1.3 * speed;
		if (flake.y - flake.radius > height()) {
			respawn(flake, false);
		}
		region += flakeRect(flake);
	}
	if (++_frame >= kRaiseEveryFrames) {
		_frame = 0;
		raise();
	}
	update(region);
}''',
    'replace': r'''_places.clear();
	for (auto &flake : _field.flakes) {
		_places.push_back(flakeRect(flake));
		flake.y += flake.speed * speed * dt;
		flake.phase += dt * 1.3 * speed;
		if (flake.y - flake.radius > height()) {
			respawn(flake, false);
		}
	}
	if (++_frame >= kRaiseEveryFrames) {
		_frame = 0;
		raise();
	}
	// Batch 56: the flakes are moved right in the picture of the window,
	// nothing under them is painted again.
	if (SnowFastStep(this, _field)) {
		if (!_field.stuck.isEmpty()) {
			update(_field.stuck);
		}
		return;
	}
	// As it was: the old and the new places are updated as widgets.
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
})
SNOW.append({
    'file': SNOWFALL,
    'find': r'''void SnowOverlay::paintEvent(QPaintEvent *e) {
	if (_flakes.empty()) {
		return;
	}
	auto p = QPainter(this);
	PainterHighQualityEnabler hq(p);
	p.setPen(Qt::NoPen);
	const auto clip = e->rect();
	for (const auto &flake : _flakes) {
		const auto rect = flakeRect(flake);
		if (!rect.intersects(clip)) {
			continue;
		}
		const auto x = flake.x + std::sin(flake.phase) * flake.sway;
		p.setOpacity(flake.opacity);
		p.setBrush(_color);
		p.drawEllipse(QPointF(x, flake.y), flake.radius, flake.radius);
	}
}''',
    'replace': r'''void SnowOverlay::paintEvent(QPaintEvent *) {
	if (_field.flakes.empty()) {
		return;
	}
	// Batch 56: see SnowField in telewhite/telewhite_live.h.
	auto p = QPainter(this);
	_field.paint(p, this, _color, style::Scale() / 100.);
}''',
})

# The frames of a main window are timed from its creation.
_place(
    SNOW,
    SNOWFALL,
    r'''#include "core/crash_reports.h"''',
    r'''#include "core/crash_reports.h"
#include "settings.h"''')
_place(
    SNOW,
    SNOWFALL,
    r'''void SetupSnowfall(not_null<Ui::RpWidget*> parent) {
	InstallCrashTrail();''',
    r'''void SetupSnowfall(not_null<Ui::RpWidget*> parent) {
	InstallCrashTrail();
	// Batch 56: the frames of the window are timed, the numbers go to
	// a small text file in the working folder.
	if (const auto window = parent->window()) {
		auto &perf = Perf();
		if (perf.path.isEmpty()) {
			perf.path = cWorkingDir() + u"telewhite_perf.txt"_q;
			perf.header = u"batch 56, scale %1, ratio %2"_q.arg(
				style::Scale()
			).arg(style::DevicePixelRatio());
		}
		PerfWatch(window);
	}''')


FEATURES = [
    {
        'id': 'glass-live',
        'title': 'the glass bars read the pixels of the window',
        'pieces': LIVE,
    },
    {
        'id': 'snow-fast',
        'title': 'the snow does not repaint what lies under it',
        'pieces': SNOW,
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
