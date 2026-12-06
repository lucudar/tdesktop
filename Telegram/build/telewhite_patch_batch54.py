'''
This file is part of Telewhite, a fork of Telegram Desktop.

For license and copyright information please follow this link:
https://github.com/telegramdesktop/tdesktop/blob/master/LEGAL

Batch 54, everything in the glass, the first part of three. The material
v3: the corners are continuous (a piece of a superellipse, as on iOS),
the body is deeper, the bevel became a glow, the lens is weaker, a grain
hides the banding, the rim is lit from the top left. The chats list goes
under the glass search, menu button and folders: the rows that are
scrolled away are seen there, blurred and fading. A box is a glass sheet
over the frosted window, a box and a layer of the settings or of a
profile get the continuous corners and the rim. The frame and the zone
are in telewhite/telewhite_frame.h, a file without dependencies that
lib_ui includes by a relative path.
See telewhite_patch.py for the format and docs/TELEWHITE_BATCH_54.md.
'''
import os
import sys

import telewhite_patch
import telewhite_patch_batch53
from telewhite_patch_batch48 import _edit, _place


BOX = 'Telegram/lib_ui/ui/layers/box_layer_widget.cpp'
LAYERS = 'Telegram/lib_ui/ui/layers/layer_widget.cpp'
INFO = 'Telegram/SourceFiles/info/info_layer_widget.cpp'

FRAMES = []

# A box: a glass sheet with the continuous corners and the rim.
_place(
    FRAMES,
    BOX,
    r'''#include "styles/style_layers.h"
#include "styles/palette.h"

#include <QtGui/QWindow>''',
    r'''#include "styles/style_layers.h"
#include "styles/palette.h"

// Telewhite: the frame, see Telegram/build/telewhite_patch_batch54.py.
#include "../../../SourceFiles/telewhite/telewhite_frame.h"

#include <QtGui/QWindow>''')
_place(
    FRAMES,
    BOX,
    r'''	updateMaxRealHeight();
	_content->setDelegate(this);
}''',
    r'''	updateMaxRealHeight();
	_content->setDelegate(this);

	// Telewhite, batch 54: over the frosted window a box is a glass
	// sheet, a child over its content paints the rim.
	Telewhite::SheetFrame::Install(this, [=] {
		return Telewhite::SheetFrameStyle{
			st::layerBg->c,
			st().bg->c,
			style::ConvertScaleExact(1.),
		};
	}, false);
}''')
_place(
    FRAMES,
    BOX,
    r'''	const auto clip = e->rect();
	const auto paintTopRounded = !(_customCornersFilling & RectPart::FullTop)''',
    r'''	const auto clip = e->rect();
	// Telewhite, batch 54: the glass body, the corners are cut by it.
	const auto telewhiteBody = (_customCornersFilling == RectPart::None)
		&& Telewhite::SheetFrame::PaintBody(this, p, e->region());
	const auto paintTopRounded = !telewhiteBody
		&& !(_customCornersFilling & RectPart::FullTop)''')
_place(
    FRAMES,
    BOX,
    r'''	const auto paintBottomRounded = !(_customCornersFilling
		& RectPart::FullBottom)''',
    r'''	const auto paintBottomRounded = !telewhiteBody
		&& !(_customCornersFilling
		& RectPart::FullBottom)''')
_place(
    FRAMES,
    BOX,
    r'''	if (!other.isEmpty()) {
		for (const auto &rect : other) {
			p.fillRect(rect, st().bg);''',
    r'''	if (!telewhiteBody && !other.isEmpty()) {
		for (const auto &rect : other) {
			p.fillRect(rect, st().bg);''')
# A box with a content that fills its corners keeps its own shape.
_place(
    FRAMES,
    BOX,
    r'''	_customCornersFilling = corners;
	update();''',
    r'''	_customCornersFilling = corners;
	setProperty(
		Telewhite::kFrameOffProperty,
		(corners != RectPart::None));
	update();''')

# The frost is made before the layers are grabbed for the animation,
# a glass box is grabbed with its body.
_place(
    FRAMES,
    LAYERS,
    r'''void LayerStackWidget::setCacheImages() {
	auto bodyCache = QPixmap(), mainMenuCache = QPixmap();''',
    r'''void LayerStackWidget::setCacheImages() {
	// Telewhite, batch 54: the frost of the window is made before the
	// layers are grabbed, a glass box is grabbed with its body.
	if (!_mainMenu
		&& isHidden()
		&& property(Telewhite::kSheetStackProperty).toBool()
		&& Telewhite::SheetGlassEnabled()) {
		auto frost = Telewhite::SheetFrost(
			Ui::GrabWidget(parentWidget()).toImage());
		setProperty(
			Telewhite::kSheetFrostProperty,
			QVariant::fromValue(frost));
		_background->telewhiteSetFrost(std::move(frost));
	}
	auto bodyCache = QPixmap(), mainMenuCache = QPixmap();''')
_edit(
    LAYERS,
    r'''	} else if (telewhiteSheets && isHidden()) {
		telewhiteFrost(Ui::GrabWidget(parentWidget()));
	}''',
    r'''	}''')

# The settings, a profile: the continuous corners and the rim over the
# content of the layer.
_place(
    FRAMES,
    INFO,
    r'''#include "telewhite/telewhite_tweaks.h"''',
    r'''#include "telewhite/telewhite_tweaks.h"
#include "telewhite/telewhite_frame.h"''')
FRAMES.append({
    'file': INFO,
    'find': r'''	setupHeightConsumers();
	controller->window().replaceFloatPlayerDelegate(floatPlayerDelegate());
}''',
    'replace': r'''	setupHeightConsumers();
	controller->window().replaceFloatPlayerDelegate(floatPlayerDelegate());

	// Telewhite, batch 54: the continuous corners and the rim of the
	// glass over the content of the layer.
	Telewhite::SheetFrame::Install(this, [] {
		return Telewhite::SheetFrameStyle{
			st::layerBg->c,
			st::boxBg->c,
			style::ConvertScaleExact(1.),
		};
	}, true);
}''',
    'count': 2,
})
LIQUID = 'Telegram/SourceFiles/telewhite/telewhite_liquid.h'
SHEET = 'Telegram/SourceFiles/telewhite/telewhite_sheet.h'

MATERIAL = []

# The lens is a half of the old one, the bevel became a glow.
_place(
    MATERIAL,
    LIQUID,
    r'''inline constexpr auto kLiquidShift = 9.;''',
    r'''inline constexpr auto kLiquidShift = 5.;''')
_place(
    MATERIAL,
    LIQUID,
    r'''inline constexpr auto kLiquidBevel = 7.;''',
    r'''inline constexpr auto kLiquidBevel = 9.;''')
_place(
    MATERIAL,
    LIQUID,
    r'''inline constexpr auto kLiquidBevelShade = 0.35;''',
    r'''inline constexpr auto kLiquidBevelShade = 0.3;
// Batch 54: the glow of the sides and the grain against the banding.
inline constexpr auto kLiquidBevelBase = 0.35;
inline constexpr auto kLiquidGrain = 0.55;''')

# The body is deeper: less of the white in it.
_place(
    MATERIAL,
    LIQUID,
    r'''? std::clamp(0.22 - 0.5 * double(bar.lightnessF()), 0.08, 0.22)''',
    r'''? std::clamp(0.135 - 0.22 * double(bar.lightnessF()), 0.08, 0.135)''')

# The continuous corners.
_place(
    MATERIAL,
    LIQUID,
    r'''// A point of a rounded rect, relative to its center.
[[nodiscard]] inline LiquidEdge LiquidEdgeAt(
		double x,
		double y,
		double halfWidth,
		double halfHeight,
		double radius) {
	const auto qx = std::abs(x) - (halfWidth - radius);
	const auto qy = std::abs(y) - (halfHeight - radius);
	auto result = LiquidEdge();
	if (qx > 0. && qy > 0.) {
		const auto length = std::max(std::sqrt(qx * qx + qy * qy), 0.001);''',
    r'''// Batch 54, the continuous corners. A corner of the radius r is a piece
// of a superellipse in a box of 1.5 r: it leaves the straight side
// smoothly, as the corners of iOS do. When the box doesn't fit, the
// exponent goes down to 2, so a capsule and a circle stay round.
struct LiquidCorner {
	double box = 0.; // The side of the corner box.
	double power = 2.; // The exponent of the superellipse, 2 - an arc.
};

[[nodiscard]] inline LiquidCorner LiquidCornerFor(
		double width,
		double height,
		double radius) {
	const auto half = std::max(std::min(width, height) / 2., 0.);
	const auto rounded = std::clamp(radius, 0., half);
	auto result = LiquidCorner();
	result.box = rounded;
	if (rounded >= 0.5) {
		result.box = std::min(rounded * 1.5, half);
		result.power = -1. / std::log2(1. - 0.29289 * rounded / result.box);
	}
	return result;
}

// The outline of an island, of a sheet, of a card.
[[nodiscard]] inline QPainterPath LiquidPath(QRectF rect, double radius) {
	auto result = QPainterPath();
	if (rect.isEmpty()) {
		return result;
	}
	const auto corner = LiquidCornerFor(rect.width(), rect.height(), radius);
	const auto box = corner.box;
	if (corner.power < 2.01 || box < 0.5) {
		result.addRoundedRect(rect, box, box);
		return result;
	}
	const auto bend = 2. / corner.power;
	const auto steps = std::clamp(int(box * 0.9), 12, 48);
	const auto left = rect.x();
	const auto top = rect.y();
	const auto right = rect.x() + rect.width();
	const auto bottom = rect.y() + rect.height();
	// A quarter from the point on one side to the point on the other one.
	const auto quarter = [&](
			double centerX,
			double centerY,
			double fromX,
			double fromY,
			double tillX,
			double tillY) {
		for (auto i = 1; i < steps; ++i) {
			const auto angle = 1.5707963267948966 * i / steps;
			const auto from = std::pow(std::cos(angle), bend) * box;
			const auto till = std::pow(std::sin(angle), bend) * box;
			result.lineTo(
				centerX + fromX * from + tillX * till,
				centerY + fromY * from + tillY * till);
		}
	};
	result.moveTo(left + box, top);
	result.lineTo(right - box, top);
	quarter(right - box, top + box, 0., -1., 1., 0.);
	result.lineTo(right, top + box);
	result.lineTo(right, bottom - box);
	quarter(right - box, bottom - box, 1., 0., 0., 1.);
	result.lineTo(right - box, bottom);
	result.lineTo(left + box, bottom);
	quarter(left + box, bottom - box, 0., 1., -1., 0.);
	result.lineTo(left, bottom - box);
	result.lineTo(left, top + box);
	quarter(left + box, top + box, -1., 0., 0., -1.);
	result.closeSubpath();
	return result;
}

// A grain of a pixel, from -1 to 1: a gradient of the glass over a
// dark backdrop is seen in bands without it.
[[nodiscard]] inline double LiquidGrain(int x, int y) {
	auto hash = (quint32(x) * 0x9E3779B1U) ^ (quint32(y) * 0x85EBCA77U);
	hash ^= (hash >> 15);
	hash *= 0x2C1B3C6DU;
	hash ^= (hash >> 12);
	return double(hash & 0xFFFFU) / 32767.5 - 1.;
}

// A point of a rounded rect, relative to its center. The radius is the
// side of the corner box, the power is of its superellipse.
[[nodiscard]] inline LiquidEdge LiquidEdgeAt(
		double x,
		double y,
		double halfWidth,
		double halfHeight,
		double radius,
		double power = 2.) {
	const auto qx = std::abs(x) - (halfWidth - radius);
	const auto qy = std::abs(y) - (halfHeight - radius);
	auto result = LiquidEdge();
	if (qx > 0. && qy > 0. && power >= 2.01) {
		// The distance is exact near the outline, that is where it is used.
		const auto sum = std::pow(qx, power) + std::pow(qy, power);
		const auto length = std::max(std::pow(sum, 1. / power), 0.001);
		const auto scale = std::max(
			std::pow(sum, (power - 1.) / power),
			0.000001);
		const auto gx = std::pow(qx, power - 1.) / scale;
		const auto gy = std::pow(qy, power - 1.) / scale;
		const auto slope = std::max(std::sqrt(gx * gx + gy * gy), 0.001);
		const auto part = std::clamp(length / radius, 0., 1.);
		result.depth = (radius - length)
			/ (1. + (slope - 1.) * part * part);
		result.nx = gx / slope;
		result.ny = gy / slope;
	} else if (qx > 0. && qy > 0.) {
		const auto length = std::max(std::sqrt(qx * qx + qy * qy), 0.001);''')

# The body: the corner box, the glow, the grain, the outline.
_place(
    MATERIAL,
    LIQUID,
    r'''	const auto corner = rounded * ratio;
	const auto full = kLiquidBand * line * ratio;''',
    r'''	const auto form = LiquidCornerFor(
		island.width(),
		island.height(),
		rounded);
	const auto corner = form.box * ratio;
	const auto full = kLiquidBand * line * ratio;''')
_place(
    MATERIAL,
    LIQUID,
    r'''					halfWidth,
					halfHeight,
					corner);
				if (edge.depth >= 0. && edge.depth < band) {''',
    r'''					halfWidth,
					halfHeight,
					corner,
					form.power);
				if (edge.depth >= 0. && edge.depth < band) {''')
_place(
    MATERIAL,
    LIQUID,
    r'''					light = lit
						* bend
						* bevel
						* ((lit > 0.) ? 1. : kLiquidBevelShade);''',
    r'''					// Batch 54: a glow, the far side isn't darker than the body.
					light = bend
						* bevel
						* (kLiquidBevelBase
							+ ((lit > 0.)
								? (0.65 * lit)
								: (-kLiquidBevelShade * lit)));''')
_place(
    MATERIAL,
    LIQUID,
    r'''			red = (gray + (red - gray) * look.saturation) * keep
				+ bodyRed
				+ light;''',
    r'''			light += LiquidGrain(x, y) * kLiquidGrain;
			red = (gray + (red - gray) * look.saturation) * keep
				+ bodyRed
				+ light;''')
_place(
    MATERIAL,
    LIQUID,
    r'''	auto shape = QPainterPath();
	shape.addRoundedRect(island, rounded, rounded);
	auto gloss = QLinearGradient(island.topLeft(), island.bottomLeft());''',
    r'''	const auto shape = LiquidPath(island, rounded);
	auto gloss = QLinearGradient(island.topLeft(), island.bottomLeft());''')
_place(
    MATERIAL,
    LIQUID,
    r'''gloss.setColorAt(0., QColor(255, 255, 255, alpha(look.dark ? 12 : 34)));
	gloss.setColorAt(0.55, QColor(255, 255, 255, 0));
	gloss.setColorAt(0.8, QColor(255, 255, 255, 0));
	gloss.setColorAt(1., QColor(255, 255, 255, alpha(look.dark ? 4 : 14)));''',
    r'''gloss.setColorAt(0., QColor(255, 255, 255, alpha(look.dark ? 10 : 24)));
	gloss.setColorAt(0.55, QColor(255, 255, 255, 0));
	gloss.setColorAt(0.8, QColor(255, 255, 255, 0));
	gloss.setColorAt(1., QColor(255, 255, 255, alpha(look.dark ? 3 : 10)));''')
_place(
    MATERIAL,
    LIQUID,
    r'''	around.addRect(QRectF(0., 0., width / ratio, height / ratio));
	around.addRoundedRect(island, rounded, rounded);''',
    r'''	around.addRect(QRectF(0., 0., width / ratio, height / ratio));
	around.addPath(shape);''')

# The shadow follows the outline.
# The first half is inside a piece of the batch 52, the second one is
# of the file itself: two edits, so that both pieces stay recognised.
_edit(
    LIQUID,
    r'''p.drawRoundedRect(
			island.adjusted(-grow, -grow * 0.5, grow, grow * 1.3),''',
    r'''p.drawPath(LiquidPath(
			island.adjusted(-grow, -grow * 0.5, grow, grow * 1.3),''')
MATERIAL.append({
    'file': LIQUID,
    'find': r'''			rounded + grow,
			rounded + grow);''',
    'replace': r'''			rounded + grow));''',
})

# The rim: lit from the top left, weaker on the right and at the bottom.
_place(
    MATERIAL,
    LIQUID,
    r'''p.setPen(QPen(QColor(0, 0, 0, 16), line));
		p.drawRoundedRect(
			island.marginsAdded(QMarginsF(half, half, half, half)),
			rounded + half,
			rounded + half);''',
    r'''p.setPen(QPen(QColor(0, 0, 0, 16), line));
		p.drawPath(LiquidPath(
			island.marginsAdded(QMarginsF(half, half, half, half)),
			rounded + half));''')
_place(
    MATERIAL,
    LIQUID,
    r'''base.setColorAt(0., white(look.dark ? 0.2 : 0.7));
	base.setColorAt(0.5, white(look.dark ? 0.07 : 0.28));
	base.setColorAt(1., white(look.dark ? 0.11 : 0.4));
	p.setPen(QPen(QBrush(base), line));
	p.drawRoundedRect(shape, inner, inner);

	const auto reach = std::clamp(
		double(island.width()) * 0.35,
		18. * line,
		160. * line);
	auto side = QLinearGradient(
		shape.topLeft(),
		shape.topLeft() + QPointF(reach, 0.));
	side.setColorAt(0., white(look.dark ? 0.07 : 0.16));
	side.setColorAt(1., QColor(255, 255, 255, 0));
	p.setPen(QPen(QBrush(side), line));
	p.drawRoundedRect(shape, inner, inner);''',
    r'''// Batch 54: the top is the brightest, the sides are of the right
	// one till the corners end, the left side gets its light apart.
	const auto outline = LiquidPath(shape, inner);
	const auto turn = LiquidCornerFor(
		shape.width(),
		shape.height(),
		inner).box;
	const auto part = std::clamp(turn / shape.height(), 0.04, 0.5);
	const auto strength = look.dark ? 0.19 : 0.8;
	base.setColorAt(0., white(strength * 0.95));
	base.setColorAt(part, white(strength * 0.45));
	base.setColorAt(1. - part, white(strength * 0.45));
	base.setColorAt(1., white(strength * 0.61));
	p.setPen(QPen(QBrush(base), line));
	p.drawPath(outline);

	const auto reach = std::max(turn, 2. * line);
	auto side = QLinearGradient(
		shape.topLeft(),
		shape.topLeft() + QPointF(reach, 0.));
	side.setColorAt(0., white(strength * 0.22));
	side.setColorAt(1., QColor(255, 255, 255, 0));
	p.setPen(QPen(QBrush(side), line));
	p.drawPath(outline);''')

# The panel and the rows of a sheet follow the outline too.
_place(
    MATERIAL,
    SHEET,
    r'''	around.addRect(rect.adjusted(-1., -1., 1., 1.));
	around.addRoundedRect(rect, radius, radius);''',
    r'''	around.addRect(rect.adjusted(-1., -1., 1., 1.));
	around.addPath(LiquidPath(rect, radius));''')
_place(
    MATERIAL,
    SHEET,
    r'''	auto result = QPainterPath();
	result.addRoundedRect(
		row.adjusted(8. * line, line, -8. * line, -line),
		10. * line,
		10. * line);
	return result;''',
    r'''	return LiquidPath(
		row.adjusted(8. * line, line, -8. * line, -line),
		10. * line);''')

DIALOGS = 'Telegram/SourceFiles/dialogs/dialogs_widget.cpp'
FIELD = 'Telegram/lib_ui/ui/widgets/fields/input_field.cpp'

LIST = []

_place(
    LIST,
    DIALOGS,
    r'''#include "telewhite/telewhite_glass.h"''',
    r'''#include "telewhite/telewhite_glass.h"
#include "telewhite/telewhite_frame.h"''')

# The zone is made again on every step of the scroll.
_place(
    LIST,
    DIALOGS,
    r'''	// Fix button rendering glitch, Qt bug with WA_OpaquePaintEvent widgets.
	_scrollToTop->update();
}''',
    r'''	// Fix button rendering glitch, Qt bug with WA_OpaquePaintEvent widgets.
	_scrollToTop->update();

	// Telewhite, batch 54: the rows that are scrolled away are seen under
	// the glass search, menu button and folders, blurred and fading.
	static auto telewhiteCapturing = false;
	if (telewhiteCapturing) {
		return;
	}
	const auto telewhiteZone = QRect(0, 0, width(), _scroll->y());
	const auto telewhiteWas = property(
		Telewhite::kListZoneOnProperty).toBool();
	auto telewhiteNow = false;
	if (Telewhite::GlassUiEnabled()
		&& !_subsectionTopBar
		&& !_childList
		&& !_showAnimation
		&& (_layout != Layout::Child)
		&& !_scroll->isHidden()
		&& !_searchControls->isHidden()
		&& (telewhiteZone.height() >= st::topBarHeight)
		&& (telewhiteZone.width() >= 2 * st::topBarHeight)
		&& (_inner->width() == telewhiteZone.width())) {
		const auto bg = st::dialogsBg->c;
		const auto ratio = style::DevicePixelRatio();
		auto islands = std::vector<Telewhite::ListIsland>();
		const auto origin = _searchControls->pos();
		if (!_search->isHidden()) {
			const auto field = QRectF(
				_search->geometry().translated(origin));
			islands.push_back({ field, field.height() / 2. });
		}
		if (!_mainMenu.toggle->isHidden()) {
			const auto size = st::dialogsFilter.heightMin + st::lineWidth;
			const auto toggle = _mainMenu.toggle->geometry().translated(
				origin);
			islands.push_back({
				QRectF(
					toggle.x() + (toggle.width() - size) / 2,
					toggle.y() + (toggle.height() - size) / 2,
					size,
					size),
				size / 2.,
			});
		}
		if (_chatFilters && !_chatFilters->isHidden()) {
			const auto side = st::dialogsFilterPadding.x()
				- 2 * st::lineWidth;
			const auto capsule = QRectF(
				_chatFilters->geometry().marginsRemoved(QMargins(
					side,
					st::lineWidth,
					side,
					2 * st::lineWidth)));
			islands.push_back({ capsule, capsule.height() / 2. });
		}
		auto sharp = QImage(
			telewhiteZone.size() * ratio,
			QImage::Format_ARGB32_Premultiplied);
		sharp.setDevicePixelRatio(ratio);
		sharp.fill(bg);
		const auto scrolled = _scroll->scrollTop();
		const auto rows = std::clamp(scrolled, 0, telewhiteZone.height());
		if (rows > 0) {
			auto p = QPainter(&sharp);
			telewhiteCapturing = true;
			_inner->render(
				&p,
				QPoint(0, telewhiteZone.height() - rows),
				QRegion(QRect(
					0,
					scrolled - rows,
					telewhiteZone.width(),
					rows)),
				QWidget::DrawChildren);
			telewhiteCapturing = false;
		}
		telewhiteNow = Telewhite::ListZoneUpdate(
			this,
			std::move(sharp),
			bg,
			islands,
			std::min(
				Telewhite::GlassLook(bg.lightnessF() < 0.5).tint + 0.1,
				0.92),
			style::ConvertScaleExact(1.),
			Telewhite::ListZoneKey(
				style::PaletteVersion(),
				Telewhite::GlassTuningRef().revision,
				telewhiteZone.size()));
	}
	if (telewhiteWas != telewhiteNow) {
		setProperty(Telewhite::kListZoneOnProperty, telewhiteNow);
		_search->setProperty(Telewhite::kGlassFieldProperty, telewhiteNow);
		_search->update();
		_searchControls->update();
		if (_chatFilters) {
			_chatFilters->update();
		}
	}
	if (telewhiteWas || telewhiteNow) {
		update(telewhiteZone);
	}
}''')

# The zone is painted over the color of the panel.
_place(
    LIST,
    DIALOGS,
    r'''	auto above = QRect(0, 0, width(), _scroll->y());
	if (above.intersects(r)) {
		p.fillRect(above.intersected(r), bg);
	}''',
    r'''	auto above = QRect(0, 0, width(), _scroll->y());
	if (above.intersects(r)) {
		p.fillRect(above.intersected(r), bg);
	}
	if (above.intersects(r)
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
	}''')

# The capsule of the folders and the circle of the menu button are parts
# of the zone, they aren't painted twice.
_edit(
    DIALOGS,
    r'''			if (!Telewhite::GlassUiEnabled()) {
				return;
			}
			auto p = QPainter(raw);''',
    r'''			if (!Telewhite::GlassUiEnabled()
				|| property(Telewhite::kListZoneOnProperty).toBool()) {
				return;
			}
			auto p = QPainter(raw);''')
_edit(
    DIALOGS,
    r'''		if (!Telewhite::GlassUiEnabled() || _mainMenu.toggle->isHidden()) {
			return;
		}''',
    r'''		if (!Telewhite::GlassUiEnabled()
			|| _mainMenu.toggle->isHidden()
			|| property(Telewhite::kListZoneOnProperty).toBool()) {
			return;
		}''')

# The field of the search lies on a glass capsule of the zone.
_place(
    LIST,
    FIELD,
    r'''		float64 focusedDegree) {
	const auto divide = _st.borderDenominator ? _st.borderDenominator : 1;
	const auto border = _st.border / float64(divide);
	const auto borderHalf = border / 2.;
	auto pen = anim::pen(_st.borderFg, _st.borderFgActive, focusedDegree);''',
    r'''		float64 focusedDegree) {
	// Telewhite, batch 54: the field of the search of the chats list
	// lies on a glass capsule that the list paints under it.
	if (property("telewhiteGlassField").toBool()) {
		return;
	}
	const auto divide = _st.borderDenominator ? _st.borderDenominator : 1;
	const auto border = _st.border / float64(divide);
	const auto borderHalf = border / 2.;
	auto pen = anim::pen(_st.borderFg, _st.borderFgActive, focusedDegree);''')

FEATURES = [
    {
        'id': 'glass-v3',
        'title': 'the material v3: continuous corners, a deeper body, a glow, a grain',
        'pieces': MATERIAL,
    },
    {
        'id': 'glass-list-zone',
        'title': 'the chats list goes under the glass search and folders',
        'pieces': LIST,
    },
    {
        'id': 'glass-frames',
        'title': 'a box is a glass sheet, the layers get the continuous corners and the rim',
        'pieces': FRAMES,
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
