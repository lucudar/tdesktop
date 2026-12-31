'''
This file is part of Telewhite, a fork of Telegram Desktop.

For license and copyright information please follow this link:
https://github.com/telegramdesktop/tdesktop/blob/master/LEGAL

Batch 44: Liquid Glass. The header of a chat and the bars under it are
glass islands with the messages seen around them, the input capsule of
a chat is glass over the messages below the list, the thin lines under
the bars are gone. The material is in telewhite/telewhite_liquid.h.
Also: "To the beginning of the chat" in the menu of a chat and the
linker map is off, the release could not pack 2 GB of it.
See telewhite_patch.py for the format and docs/TELEWHITE_BATCH_44.md.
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

GLASS = 'Telegram/SourceFiles/telewhite/telewhite_glass.h'
BACKDROP = 'Telegram/SourceFiles/telewhite/telewhite_glass_backdrop.h'
SCROLL = 'Telegram/SourceFiles/telewhite/telewhite_glass_scroll.h'
SNOWFALL = 'Telegram/SourceFiles/telewhite/telewhite_snowfall.cpp'
SNOWFALL_H = 'Telegram/SourceFiles/telewhite/telewhite_snowfall.h'
SHADOW = 'Telegram/lib_ui/ui/widgets/shadow.cpp'
HISTORY_WIDGET = 'Telegram/SourceFiles/history/history_widget.cpp'
PEER_MENU = 'Telegram/SourceFiles/window/window_peer_menu.cpp'
CMAKE = 'Telegram/CMakeLists.txt'

# The emoji panel stays a flat frosted panel, the bars become islands.
# The presets of the design studio for the new glass.
for _feature in telewhite_patch.FEATURES:
    for _piece in _feature['pieces']:
        if _feature['id'] == 'glass-emoji-panel':
            _piece['replace'] = _piece['replace'].replace(
                'Telewhite::PaintGlassBar(',
                'Telewhite::PaintGlassPanel(')
        elif _feature['id'] == 'design-studio':
            _piece['replace'] = _piece['replace'].replace(
                '{ u"iOS 26"_q, 85, 55, 75, 20, 0, 20 }',
                '{ u"iOS 26"_q, 50, 60, 80, 20, 0, 20 }').replace(
                '{ tr::lng_telewhite_design_clear(tr::now), 100, 40, 90, 24, 1, 22 }',
                '{ tr::lng_telewhite_design_clear(tr::now), 30, 35, 90, 22, 1, 22 }')

ISLANDS_CODE = r'''// Liquid Glass, batch 44. The sharp and the frosted backdrop of a rect
// of the widget, both in the pixels of the widget.
struct GlassLayers {
	QImage sharp;
	QImage frost;
};

[[nodiscard]] inline GlassLayers PrepareGlassLayers(
		const GlassSource &source,
		QRect rect) {
	const auto ratio = style::DevicePixelRatio();
	auto result = GlassLayers();
	result.frost = PrepareGlassBlur(source, rect.translated(source.shift));
	if (result.frost.isNull()) {
		return GlassLayers();
	}
	result.sharp = QImage(
		rect.size() * ratio,
		QImage::Format_ARGB32_Premultiplied);
	result.sharp.setDevicePixelRatio(ratio);
	result.sharp.fill(st::windowBg->c);
	auto q = QPainter(&result.sharp);
	q.translate(-rect.topLeft());
	PaintGlassWallpaper(q, source, rect);
	q.end();
	return result;
}

// The glass of an island inside the rect, transparent around it.
[[nodiscard]] inline QImage PrepareGlassBody(
		const GlassSource &source,
		QRect rect,
		QRect island,
		double radius,
		QColor tint,
		double density) {
	auto layers = PrepareGlassLayers(source, rect);
	if (layers.frost.isNull()) {
		return QImage();
	}
	const auto dark = (tint.lightnessF() < 0.5);
	auto look = GlassLook(dark);
	look.tint = std::min(look.tint + density, 0.92);
	return LiquidBody(
		layers.sharp,
		std::move(layers.frost),
		QRectF(island.translated(-rect.topLeft())),
		radius,
		LiquidBodyColor(tint, dark),
		look,
		style::ConvertScaleExact(1.));
}

// The margins of an island inside its bar, the first one is the header.
inline constexpr auto kGlassIslandSide = 5;
inline constexpr auto kGlassIslandGap = 2;
inline constexpr auto kGlassIslandTop = 5;
inline constexpr auto kGlassIslandBottom = 3;

// A bar as an island: the sharp backdrop, the shadow, the glass, the rim.
[[nodiscard]] inline QImage PrepareGlassIsland(
		const GlassSource &source,
		QRect rect,
		QColor tint,
		bool top) {
	const auto side = style::ConvertScale(kGlassIslandSide);
	const auto island = rect.marginsRemoved(QMargins(
		side,
		style::ConvertScale(top ? kGlassIslandTop : kGlassIslandGap),
		side,
		style::ConvertScale(top ? kGlassIslandBottom : kGlassIslandGap)));
	if ((island.width() < 4 * side) || (island.height() < 4 * side)) {
		return QImage();
	}
	const auto chosen = OptionNow(Option::UiRadius);
	const auto radius = double(style::ConvertScale((chosen > 0)
		? std::clamp(chosen, 8, top ? 22 : 16)
		: (top ? 18 : 15)));
	auto layers = PrepareGlassLayers(source, rect);
	if (layers.frost.isNull()) {
		return QImage();
	}
	const auto dark = (tint.lightnessF() < 0.5);
	const auto look = GlassLook(dark);
	const auto line = style::ConvertScaleExact(1.);
	const auto shape = QRectF(island.translated(-rect.topLeft()));
	auto result = layers.sharp;
	const auto body = LiquidBody(
		layers.sharp,
		std::move(layers.frost),
		shape,
		radius,
		LiquidBodyColor(tint, dark),
		look,
		line);
	if (body.isNull()) {
		return QImage();
	}
	auto q = QPainter(&result);
	LiquidShadow(q, shape, radius, dark, line);
	q.drawImage(0, 0, body);
	LiquidRim(q, shape, radius, look, line);
	q.end();
	return result;
}

inline bool PaintGlassIsland(
		QPainter &p,
		not_null<QWidget*> widget,
		QRect rect,
		GlassBackdropCache &cache,
		QColor tint,
		bool top) {
	const auto source = ResolveGlassSource(widget);
	if (!source) {
		return false;
	}
	const auto slice = rect.translated(source->shift);
	auto key = GlassKeyMix(source->key, quint64(tint.rgba()));
	key = GlassKeyMix(
		key,
		quint64(OptionNow(Option::UiRadius)) * 2 + (top ? 1 : 0) + 44);
	if (cache.image.isNull()
		|| (cache.key != key)
		|| (cache.slice != slice)
		|| (cache.fill != source->fill)) {
		auto image = PrepareGlassIsland(*source, rect, tint, top);
		if (image.isNull()) {
			return false;
		}
		cache.image = std::move(image);
		cache.key = key;
		cache.slice = slice;
		cache.fill = source->fill;
	}
	p.drawImage(rect.topLeft(), cache.image);
	return true;
}

// The widgets from ui/ reach the backdrop through this hook only.'''

SCROLL_CODE = r'''		widget->update();
	}
	// The input capsule shows the messages below the list.
	const auto bottom = _scroll->mapTo(_section.get(), QPoint()).y()
		+ _scroll->height();
	_section->update(
		0,
		bottom - st::lineWidth,
		_section->width(),
		_section->height() - bottom + st::lineWidth);
}

// Batch 44: the messages right below the visible part of the list are
// seen through the glass input capsule, as if the list went under it.
// They are not on the screen, so they are not marked as read by this.
void GlassScroll::captureBelow(not_null<QWidget*> inner, int margin) {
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
}

// Batch 44: the bars are islands, the thin lines under them would cross
// the gaps between the islands, see Ui::PlainShadow in the same feature.
void GlassScroll::markLines() {
	const auto enabled = GlassUiEnabled();
	const auto zone = _scroll->mapTo(_section.get(), QPoint()).y()
		+ GlassScrollInset(_scroll.get())
		+ st::lineWidth;
	const auto check = [&](auto &&self, QObject *parent, int depth) -> void {
		for (const auto child : parent->children()) {
			const auto widget = qobject_cast<QWidget*>(child);
			if (!widget || (widget == _scroll.get())) {
				continue;
			}
			const auto line = dynamic_cast<Ui::PlainShadow*>(widget);
			if (!line) {
				if (depth < 2) {
					self(self, widget, depth + 1);
				}
				continue;
			}
			const auto hidden = enabled
				&& (line->height() <= 2 * st::lineWidth)
				&& (line->width() > line->height())
				&& (line->mapTo(_section.get(), QPoint()).y() <= zone);
			if (line->property("telewhiteGlassLine").toBool() != hidden) {
				line->setProperty("telewhiteGlassLine", hidden);
				line->update();
			}
		}
	};
	check(check, _section.get(), 0);
}

void GlassScroll::relayout() {'''

FEATURES = [
    {
        'id': 'liquid-glass',
        'title': 'liquid glass: the header and the bars are islands',
        'pieces': [
            {
                'file': GLASS,
                'find': r'''#include "ui/painter.h"''',
                'replace': r'''#include "telewhite/telewhite_liquid.h"
#include "ui/painter.h"''',
            },
            {
                'file': GLASS,
                'find': r'''// A bar of the floating layer (the chat header, the pinned message):
// the frosted wallpaper, a tint of the bar color and a soft top shine.
inline bool PaintGlassBar(''',
                'replace': r'''// Liquid Glass, batch 44: a bar is an island over the sharp backdrop.
using GlassIslandPainter = std::function<bool(
	QPainter&,
	not_null<QWidget*>,
	QRect,
	GlassBackdropCache&,
	QColor,
	bool)>;

// Installed by the chat sections together with GlassBackdropHook().
[[nodiscard]] inline GlassIslandPainter &GlassIslandHook() {
	static auto result = GlassIslandPainter();
	return result;
}

// The design studio values for the liquid glass of a dark or light bar.
[[nodiscard]] inline LiquidLook GlassLook(bool dark) {
	const auto &tuning = GlassTuningRef();
	auto result = LiquidLook();
	result.tint = tuning.tint * (dark ? 0.7 : 0.86);
	result.shine = tuning.shine;
	result.dark = dark;
	return result;
}

// A flat frosted panel (the emoji panel): the frosted wallpaper,
// a tint of the panel color and a soft top shine.
inline bool PaintGlassPanel(''',
            },
            {
                'file': GLASS,
                'find': r'''// A round floating button (scroll down, mentions, reactions):''',
                'replace': r'''// A bar of the floating layer (the chat header, the pinned message):
// a glass island with the messages seen around it, a flat panel
// while the chat section did not install the islands.
inline bool PaintGlassBar(
		QPainter &p,
		not_null<QWidget*> widget,
		QRect rect,
		GlassBackdropCache &cache,
		QColor tint,
		bool shine) {
	if (rect.isEmpty()) {
		return false;
	}
	const auto &island = GlassIslandHook();
	return (island && island(p, widget, rect, cache, tint, shine))
		|| PaintGlassPanel(p, widget, rect, cache, tint, shine);
}

// A round floating button (scroll down, mentions, reactions):''',
            },
            {
                'file': SCROLL,
                'find': r'''	QRect rect; // In the coordinates of the section.
	quint64 revision = 0;''',
                'replace': r'''	QRect rect; // In the coordinates of the section.
	QImage below; // The messages below the visible part of the list.
	QRect belowRect;
	quint64 revision = 0;''',
            },
            {
                'file': BACKDROP,
                'find': r'''#include "telewhite/telewhite_glass_scroll.h"''',
                'replace': r'''#include "telewhite/telewhite_glass_scroll.h"
#include "telewhite/telewhite_mods.h"''',
            },
            {
                'file': BACKDROP,
                'find': r'''	const auto under = (glass
		&& !glass->image.isNull()
		&& glass->rect.intersects(QRect(position, widget->size())))
		? glass
		: nullptr;''',
                'replace': r'''	const auto covered = QRect(position, widget->size());
	const auto under = (glass
		&& ((!glass->image.isNull() && glass->rect.intersects(covered))
			|| (!glass->below.isNull()
				&& glass->belowRect.intersects(covered))))
		? glass
		: nullptr;''',
            },
            {
                'file': BACKDROP,
                'find': r'''// The wallpaper as is, for the areas that continue the chat background.
inline void PaintGlassWallpaper(''',
                'replace': r'''// The messages rendered for the glass: under the header with its bars
// and below the visible part of the list, for the input capsule.
inline void PaintGlassContent(QPainter &p, const GlassSource &source) {
	const auto content = source.content;
	if (!content) {
		return;
	}
	if (!content->image.isNull()) {
		p.drawImage(
			QRectF(content->rect.translated(0, -source.fromY)),
			content->image);
	}
	if (!content->below.isNull()) {
		p.drawImage(
			QRectF(content->belowRect.translated(0, -source.fromY)),
			content->below);
	}
}

// The sharp backdrop of the glass: the wallpaper with those messages.
inline void PaintGlassWallpaper(''',
            },
            {
                'file': BACKDROP,
                'find': r'''		rect.translated(source.shift),
		true);
	p.restore();''',
                'replace': r'''		rect.translated(source.shift),
		true);
	PaintGlassContent(p, source);
	p.restore();''',
            },
            {
                'file': BACKDROP,
                'find': r'''		if (const auto under = source.content) {
			q.drawImage(
				QRectF(under->rect.translated(0, -source.fromY)),
				under->image);
		}''',
                'replace': r'''		PaintGlassContent(q, source);''',
            },
            {
                'file': BACKDROP,
                'find': r'''// The widgets from ui/ reach the backdrop through this hook only.''',
                'replace': ISLANDS_CODE,
            },
            {
                'file': BACKDROP,
                'find': r'''	auto &hook = GlassBackdropHook();
	if (!hook) {''',
                'replace': r'''	auto &island = GlassIslandHook();
	if (!island) {
		island = [](
				QPainter &p,
				not_null<QWidget*> widget,
				QRect rect,
				GlassBackdropCache &cache,
				QColor tint,
				bool top) {
			return PaintGlassIsland(p, widget, rect, cache, tint, top);
		};
	}
	auto &hook = GlassBackdropHook();
	if (!hook) {''',
            },
            {
                'file': SHADOW,
                'find': r'''void PlainShadow::paintEvent(QPaintEvent *e) {
	QPainter(this).fillRect(e->rect(), _color);''',
                'replace': r'''void PlainShadow::paintEvent(QPaintEvent *e) {
	// Telewhite: no lines under the glass islands of a chat.
	if (property("telewhiteGlassLine").toBool()) {
		return;
	}
	QPainter(this).fillRect(e->rect(), _color);''',
            },
            {
                'file': SNOWFALL,
                'find': r'''#include "ui/widgets/scroll_area.h"''',
                'replace': r'''#include "ui/widgets/scroll_area.h"
#include "ui/widgets/shadow.h"''',
            },
            {
                'file': SNOWFALL,
                'find': r'''void PaintComposeRim(QPainter &p, QRect capsule) {
	auto hq = PainterHighQualityEnabler(p);
	const auto line = style::ConvertScaleExact(1.);
	const auto half = line / 2.;
	const auto radius = std::max(ComposeRadius(capsule) - half, 0.);
	const auto shape = QRectF(capsule).marginsRemoved(
		QMarginsF(half, half, half, half));
	const auto dark = ComposeDark();
	auto gradient = QLinearGradient(shape.topLeft(), shape.bottomLeft());
	gradient.setColorAt(
		0.,
		dark ? QColor(255, 255, 255, 46) : QColor(255, 255, 255, 170));
	gradient.setColorAt(
		1.,
		dark ? QColor(255, 255, 255, 12) : QColor(0, 0, 0, 28));
	p.setBrush(Qt::NoBrush);
	p.setPen(QPen(QBrush(gradient), line));
	p.drawRoundedRect(shape, radius, radius);
}''',
                'replace': r'''void PaintComposeRim(QPainter &p, QRect capsule) {
	LiquidRim(
		p,
		QRectF(capsule),
		ComposeRadius(capsule),
		GlassLook(ComposeDark()),
		style::ConvertScaleExact(1.));
}''',
            },
            {
                'file': SNOWFALL,
                'find': r'''	ComposeGlass(
		not_null<Ui::RpWidget*> parent,
		rpl::producer<QRect> scrollGeometry);

protected:''',
                'replace': r'''	ComposeGlass(
		not_null<Ui::RpWidget*> parent,
		rpl::producer<QRect> scrollGeometry);

	// The glass of the capsule, the owner paints it under its controls.
	[[nodiscard]] bool paintBody(QPainter &p);

protected:''',
            },
            {
                'file': SNOWFALL,
                'find': r'''	QRect _scroll;
	ComposeFrame _frame;''',
                'replace': r'''	QRect _scroll;
	ComposeFrame _frame;
	GlassBackdropCache _body;''',
            },
            {
                'file': SNOWFALL,
                'find': r'''ComposeWrapGlass::ComposeWrapGlass(not_null<Ui::RpWidget*> wrap)
: RpWidget(wrap.get())''',
                'replace': r'''bool ComposeGlass::paintBody(QPainter &p) {
	if (isHidden() || !shouldPaint()) {
		return false;
	}
	const auto capsule = capsuleRect();
	if (capsule.isEmpty()) {
		return false;
	}
	const auto source = ResolveGlassSource(this);
	if (!source) {
		return false;
	}
	const auto bg = st::historyReplyBg->c;
	const auto slice = rect().translated(source->shift);
	auto key = GlassKeyMix(source->key, quint64(bg.rgba()));
	key = GlassKeyMix(
		key,
		(quint64(capsule.y()) << 40)
			^ (quint64(capsule.height()) << 20)
			^ quint64(capsule.width()));
	if (_body.image.isNull()
		|| (_body.key != key)
		|| (_body.slice != slice)
		|| (_body.fill != source->fill)) {
		auto image = PrepareGlassBody(
			*source,
			rect(),
			capsule,
			ComposeRadius(capsule),
			bg,
			0.1);
		if (image.isNull()) {
			return false;
		}
		_body.image = std::move(image);
		_body.key = key;
		_body.slice = slice;
		_body.fill = source->fill;
	}
	p.drawImage(pos(), _body.image);
	return true;
}

ComposeWrapGlass::ComposeWrapGlass(not_null<Ui::RpWidget*> wrap)
: RpWidget(wrap.get())''',
            },
            {
                'file': SNOWFALL,
                'find': r'''	void updateBars();
	void relayout();

	const not_null<Ui::RpWidget*> _section;''',
                'replace': r'''	void updateBars();
	void captureBelow(not_null<QWidget*> inner, int margin);
	void markLines();
	void relayout();

	const not_null<Ui::RpWidget*> _section;''',
            },
            {
                'file': SNOWFALL,
                'find': r'''void GlassScroll::capture() {
	_scheduled = false;
	_inset = GlassScrollInset(_scroll.get());''',
                'replace': r'''void GlassScroll::capture() {
	_scheduled = false;
	_inset = GlassScrollInset(_scroll.get());
	markLines();''',
            },
            {
                'file': SNOWFALL,
                'find': r'''		if (!_content.image.isNull()) {
			_content.image = QImage();
			_content.rect = QRect();
			++_content.revision;''',
                'replace': r'''		if (!_content.image.isNull() || !_content.below.isNull()) {
			_content.image = QImage();
			_content.rect = QRect();
			_content.below = QImage();
			_content.belowRect = QRect();
			++_content.revision;''',
            },
            {
                'file': SNOWFALL,
                'find': r'''		_scroll->mapTo(_section.get(), QPoint()),
		local.size());
	++_content.revision;
	updateBars();''',
                'replace': r'''		_scroll->mapTo(_section.get(), QPoint()),
		local.size());
	captureBelow(inner, margin);
	++_content.revision;
	updateBars();''',
            },
            {
                'file': SNOWFALL,
                'find': r'''		widget->update();
	}
}

void GlassScroll::relayout() {''',
                'replace': SCROLL_CODE,
            },
            {
                'file': SNOWFALL,
                'find': r'''void SetupComposeGlass(not_null<Ui::RpWidget*> wrap) {''',
                'replace': r'''bool PaintComposeBody(not_null<QWidget*> owner, QPainter &p) {
	for (const auto child : owner->children()) {
		if (const auto glass = dynamic_cast<ComposeGlass*>(child)) {
			return glass->paintBody(p);
		}
	}
	return false;
}

void SetupComposeGlass(not_null<Ui::RpWidget*> wrap) {''',
            },
            {
                'file': SNOWFALL_H,
                'find': r'''// The floating input capsule for the compose controls of topics,''',
                'replace': r'''// Batch 44: the glass of the input capsule of a chat, the chat paints
// it under its controls. False: the area is filled as before.
[[nodiscard]] bool PaintComposeBody(not_null<QWidget*> owner, QPainter &p);

// Batch 44: the input field of a chat without its own background,
// the glass of the capsule is seen through it.
template <typename Style, typename Color>
[[nodiscard]] const Style &ComposeFieldStyle(
		const Style &original,
		const Color &transparent) {
	static const auto result = [&] {
		auto copy = original;
		copy.textBg = transparent;
		return copy;
	}();
	return result;
}

// The floating input capsule for the compose controls of topics,''',
            },
        ],
    },
    {
        'id': 'liquid-compose',
        'title': 'liquid glass: the input capsule of a chat is glass',
        'pieces': [
            {
                'file': HISTORY_WIDGET,
                'find': r'''	st::historyComposeField,
	Ui::InputField::Mode::MultiLine,
	tr::lng_message_ph())''',
                'replace': r'''	Telewhite::ComposeFieldStyle(st::historyComposeField, st::transparent),
	Ui::InputField::Mode::MultiLine,
	tr::lng_message_ph())''',
            },
            {
                'file': HISTORY_WIDGET,
                'find': r'''	p.fillRect(myrtlrect(0, backy, width(), backh), st::historyReplyBg);''',
                'replace': r'''	if (!Telewhite::PaintComposeBody(this, p)) {
		p.fillRect(myrtlrect(0, backy, width(), backh), st::historyReplyBg);
	}''',
            },
        ],
    },
    {
        'id': 'jump-to-beginning',
        'title': 'the menu of a chat: to the beginning of the chat',
        'pieces': [
            {
                'file': PEER_MENU,
                'find': r'''#include "telewhite/telewhite_ghost_read.h"''',
                'replace': r'''#include "telewhite/telewhite_ghost_read.h"
#include "telewhite/telewhite_jump.h"''',
            },
            {
                'file': PEER_MENU,
                'find': r'''	addExportChat();
	Telewhite::AddSendReadReceiptAction(_controller, _thread, _addAction);
	if (_peer) {''',
                'replace': r'''	addExportChat();
	Telewhite::AddJumpToBeginningAction(_controller, _thread, _addAction);
	Telewhite::AddSendReadReceiptAction(_controller, _thread, _addAction);
	if (_peer) {''',
            },
            {
                'file': PEER_MENU,
                'find': r'''		Telewhite::AddSendReadReceiptAction(_controller, _topic, _addAction);
	}
	addBoostChat();''',
                'replace': r'''		Telewhite::AddSendReadReceiptAction(_controller, _topic, _addAction);
		Telewhite::AddJumpToBeginningAction(_controller, _topic, _addAction);
	}
	addBoostChat();''',
            },
        ],
    },
    {
        'id': 'no-linker-map',
        'title': 'the build: no linker map, the release could not pack it',
        'pieces': [
            {
                'file': CMAKE,
                'find': r'''    # into function names, see build/telewhite_symbolize.py.
    target_link_options(Telegram PRIVATE /MAP)''',
                'replace': r'''    # into function names, see build/telewhite_symbolize.py.
    # Batch 44: off, the map is over 2 GB and the release can't pack it.
    # target_link_options(Telegram PRIVATE /MAP)''',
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
