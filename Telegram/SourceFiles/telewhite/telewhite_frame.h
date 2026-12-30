/*
This file is part of Telewhite, a fork of Telegram Desktop.

For license and copyright information please follow this link:
https://github.com/telegramdesktop/tdesktop/blob/master/LEGAL
*/
#pragma once

#include "telewhite_sheet.h"
#include "telewhite_surface.h"

#include <QtCore/QEvent>
#include <QtCore/QMetaObject>
#include <QtCore/QObject>
#include <QtGui/QPaintEvent>
#include <QtGui/QRegion>
#include <QtGui/QTransform>

#include <functional>

namespace Telewhite {

// Batch 54, everything in the glass. Two things live here, both are Qt
// only, so lib_ui includes this file by a relative path.
//
// The frame of a layer: a box, the settings, a profile. A layer keeps
// painting itself as it did, a transparent child over its content gives
// it the continuous corners and the rim of the glass. A box paints its
// body as a glass sheet: the dimmed frost of the window under its color.
// All of it works only over the frost that the stack of the layers of
// a main window keeps, without the frost a layer looks as before.
//
// The zone over a list: the rows that are scrolled away are seen under
// the glass search, menu button and folders, blurred and fading.

inline constexpr auto kFrameRadius = 24.;
// How much of the color of a box is in its glass: the content of a box
// may fill parts of it with the same color, they must not stand out.
inline constexpr auto kFrameBodyDark = 214;
inline constexpr auto kFrameBodyLight = 228;
// The shadow of a layer that would be seen in a cut corner.
inline constexpr auto kFrameCornerShade = 26;

inline constexpr auto kFrameProperty = "telewhiteSheetFrame";
inline constexpr auto kFrameOffProperty = "telewhiteSheetFrameOff";

struct SheetFrameStyle {
	QColor dim; // The color over the window under the layers.
	QColor body; // The color of the layer.
	double line = 1.; // A pixel of the 100% scale.
};

// The part of the frost under a rect of the stack, with the dim over it.
inline void SheetFrameBackdrop(
		QPainter &p,
		QRectF target,
		const QImage &frost,
		QRectF place,
		QSize outer,
		QColor dim) {
	if (frost.isNull() || outer.isEmpty()) {
		return;
	}
	const auto kx = double(frost.width()) / outer.width();
	const auto ky = double(frost.height()) / outer.height();
	p.drawImage(
		target,
		frost,
		QRectF(
			place.x() * kx,
			place.y() * ky,
			place.width() * kx,
			place.height() * ky));
	p.fillRect(target, dim);
}

// The body of a box at "place" of a stack of the size "outer": the
// dimmed frost under the color of the box, cut by the outline. The
// outline is in the coordinates of the box.
[[nodiscard]] inline QImage SheetFrameBody(
		const QImage &frost,
		QRect place,
		QSize outer,
		double ratio,
		const QPainterPath &outline,
		const SheetFrameStyle &style) {
	const auto size = QSize(
		int(std::ceil(place.width() * ratio)),
		int(std::ceil(place.height() * ratio)));
	if (size.isEmpty() || frost.isNull()) {
		return QImage();
	}
	auto result = QImage(size, QImage::Format_ARGB32_Premultiplied);
	result.setDevicePixelRatio(ratio);
	result.fill(Qt::transparent);
	{
		// The painter is gone before the image is returned.
		auto p = QPainter(&result);
		p.setRenderHint(QPainter::SmoothPixmapTransform);
		const auto full = QRectF(0., 0., place.width(), place.height());
		SheetFrameBackdrop(p, full, frost, QRectF(place), outer, style.dim);
		const auto dark = (style.body.lightnessF() < 0.5);
		const auto alpha = (dark ? kFrameBodyDark : kFrameBodyLight)
			+ int((GlassTuningRef().tint - kGlassBarTint) * 90.);
		p.fillRect(full, QColor(
			style.body.red(),
			style.body.green(),
			style.body.blue(),
			std::clamp(alpha, 178, 248)));

		// Only the pixels under a painted shape are changed, so the
		// corners are cut by the area around the outline.
		auto around = QPainterPath();
		around.setFillRule(Qt::OddEvenFill);
		around.addRect(full.adjusted(-1., -1., 1., 1.));
		around.addPath(outline);
		p.setRenderHint(QPainter::Antialiasing);
		p.setCompositionMode(QPainter::CompositionMode_DestinationOut);
		p.fillPath(around, QColor(0, 0, 0));
	}
	return result;
}

// A corner of a layer with a solid content: what is seen behind the
// layer, cut out inside of the outline. The tile lies at "position" of
// the layer, the layer lies at "place" of the stack.
[[nodiscard]] inline QImage SheetFrameCorner(
		const QImage &frost,
		QRect place,
		QSize outer,
		double ratio,
		const QPainterPath &outline,
		QPoint position,
		int side,
		const SheetFrameStyle &style) {
	const auto pixels = int(std::ceil(side * ratio));
	if (pixels <= 0 || frost.isNull()) {
		return QImage();
	}
	auto result = QImage(
		QSize(pixels, pixels),
		QImage::Format_ARGB32_Premultiplied);
	result.setDevicePixelRatio(ratio);
	result.fill(Qt::transparent);
	{
		auto p = QPainter(&result);
		p.setRenderHint(QPainter::SmoothPixmapTransform);
		const auto full = QRectF(0., 0., side, side);
		SheetFrameBackdrop(
			p,
			full,
			frost,
			QRectF(
				place.x() + position.x(),
				place.y() + position.y(),
				side,
				side),
			outer,
			style.dim);
		p.fillRect(full, QColor(0, 0, 0, kFrameCornerShade));
		p.setRenderHint(QPainter::Antialiasing);
		p.setCompositionMode(QPainter::CompositionMode_DestinationOut);
		p.translate(-position.x(), -position.y());
		p.fillPath(outline, QColor(0, 0, 0));
	}
	return result;
}

class SheetFrame final : public QWidget {
public:
	// The frame is a child of the layer and lives as long as it does.
	// A layer with a solid content ("opaque") gets its corners painted
	// over the content, a box cuts them itself, see PaintBody().
	static void Install(
			QWidget *layer,
			std::function<SheetFrameStyle()> style,
			bool opaque) {
		if (layer && style) {
			new SheetFrame(layer, std::move(style), opaque);
		}
	}

	// The glass body of a box, false - the box paints itself as before.
	[[nodiscard]] static bool PaintBody(
			QWidget *layer,
			QPainter &p,
			const QRegion &region,
			bool content = false) {
		const auto object = layer
			? layer->property(kFrameProperty).value<QObject*>()
			: nullptr;
		const auto frame = static_cast<SheetFrame*>(object);
		if (!frame || (frame->_opaque && !content) || !frame->refresh()) {
			return false;
		}
		if (frame->_body.isNull()) {
			frame->_body = SheetFrameBody(
				frame->_frost,
				frame->_place,
				frame->_outer,
				frame->_ratio,
				frame->_outline,
				frame->_now);
			if (frame->_body.isNull()) {
				return false;
			}
		}
		p.save();
		p.setClipRegion(region, Qt::IntersectClip);
		p.drawImage(0, 0, frame->_body);
		p.restore();
		return true;
	}

	// Info and Settings are opaque children of their layer. Reuse its
	// frosted image in layer coordinates, including on partial paints.
	static bool PaintUnder(QWidget *widget, QPainter &p, QRect clip) {
		if (clip.isEmpty() || !SheetGlassEnabled()) {
			return false;
		}
		for (auto parent = widget->parentWidget()
				; parent
				; parent = parent->parentWidget()) {
			if (parent->property(kFrameProperty).isValid()) {
				const auto offset = widget->mapTo(parent, QPoint());
				p.save();
				p.translate(-offset);
				const auto result = PaintBody(
					parent, p, QRegion(clip.translated(offset)), true);
				p.restore();
				return result;
			} else if (parent->isWindow()) {
				break;
			}
		}
		return false;
	}

protected:
	bool eventFilter(QObject *watched, QEvent *e) override {
		const auto layer = parentWidget();
		if (layer && watched == layer) {
			const auto type = e->type();
			if (type == QEvent::Resize) {
				setGeometry(layer->rect());
				raise();
			} else if (type == QEvent::Move) {
				// Another part of the frost is under the layer now.
				layer->update();
			} else if (type == QEvent::ChildAdded) {
				// The frame stays over the content that comes later.
				QMetaObject::invokeMethod(this, [=] {
					raise();
				}, Qt::QueuedConnection);
			}
		}
		return false;
	}

	void paintEvent(QPaintEvent *e) override {
		if (!refresh()) {
			return;
		}
		// Nothing of the frame is in the middle of the layer.
		const auto edge = int(std::ceil(1.5 * _radius)) + 2;
		if (rect().adjusted(edge, edge, -edge, -edge).contains(e->rect())) {
			return;
		}
		auto p = QPainter(this);
		if (_opaque) {
			prepareCorners();
			for (auto i = 0; i != 4; ++i) {
				if (!_corners[i].isNull()) {
					p.drawImage(_cornerPositions[i], _corners[i]);
				}
			}
		}
		auto look = LiquidLook();
		look.dark = (_now.body.lightnessF() < 0.5);
		look.shine = std::min(GlassTuningRef().shine, 1.25) * 0.72;
		LiquidRim(p, _shape, _radius, look, _now.line);
	}

private:
	SheetFrame(
		QWidget *layer,
		std::function<SheetFrameStyle()> style,
		bool opaque)
	: QWidget(layer)
	, _style(std::move(style))
	, _opaque(opaque) {
		setAttribute(Qt::WA_TransparentForMouseEvents);
		layer->setProperty(
			kFrameProperty,
			QVariant::fromValue(static_cast<QObject*>(this)));
		layer->installEventFilter(this);
		setGeometry(layer->rect());
		show();
	}

	// Whether there is a frost under the layer, the caches are dropped
	// when the frost, the place of the layer or the colors change.
	[[nodiscard]] bool refresh() {
		const auto layer = parentWidget();
		const auto stack = layer ? layer->parentWidget() : nullptr;
		auto frost = QImage();
		if (stack
			&& SheetGlassEnabled()
			&& !layer->property(kFrameOffProperty).toBool()) {
			frost = stack->property(kSheetFrostProperty).value<QImage>();
		}
		if (frost.isNull() || layer->width() <= 0 || layer->height() <= 0) {
			if (_active) {
				_active = false;
				drop();
				_frost = QImage();
			}
			return false;
		}
		const auto style = _style();
		const auto place = layer->geometry();
		const auto outer = stack->size();
		const auto ratio = double(devicePixelRatioF());
		const auto key = frost.cacheKey();
		if (_active
			&& (_frostKey == key)
			&& (_revision == GlassTuningRef().revision)
			&& (_place == place)
			&& (_outer == outer)
			&& (_ratio == ratio)
			&& (_now.dim == style.dim)
			&& (_now.body == style.body)
			&& (_now.line == style.line)) {
			return true;
		}
		_active = true;
		_frost = std::move(frost);
		_frostKey = key;
		_revision = GlassTuningRef().revision;
		_place = place;
		_outer = outer;
		_ratio = ratio;
		_now = style;
		drop();

		// A side of the layer that touches the window has no corners.
		_top = (place.y() > 0);
		_bottom = (place.y() + place.height() < outer.height());
		const auto chosen = GlassTuningRef().uiRadius;
		_radius = ((chosen > 0) ? chosen : kFrameRadius) * style.line;
		const auto extra = 3. * _radius;
		_shape = QRectF(
			0.,
			_top ? 0. : -extra,
			place.width(),
			place.height()
				+ (_top ? 0. : extra)
				+ (_bottom ? 0. : extra));
		_outline = LiquidPath(_shape, _radius);
		return true;
	}

	void drop() {
		_body = QImage();
		_cornersReady = false;
		for (auto &corner : _corners) {
			corner = QImage();
		}
	}

	void prepareCorners() {
		if (_cornersReady) {
			return;
		}
		_cornersReady = true;
		const auto corner = LiquidCornerFor(
			_shape.width(),
			_shape.height(),
			_radius);
		const auto side = int(std::ceil(corner.box)) + 1;
		const auto width = _place.width();
		const auto height = _place.height();
		if (width < 2 * side || height < 2 * side) {
			return;
		}
		for (auto i = 0; i != 4; ++i) {
			const auto left = ((i % 2) == 0);
			const auto top = (i < 2);
			if (top ? !_top : !_bottom) {
				continue;
			}
			_cornerPositions[i] = QPoint(
				left ? 0 : (width - side),
				top ? 0 : (height - side));
			_corners[i] = SheetFrameCorner(
				_frost,
				_place,
				_outer,
				_ratio,
				_outline,
				_cornerPositions[i],
				side,
				_now);
		}
	}

	const std::function<SheetFrameStyle()> _style;
	const bool _opaque = false;

	bool _active = false;
	QImage _frost;
	qint64 _frostKey = 0;
	quint64 _revision = 0;
	QRect _place;
	QSize _outer;
	double _ratio = 1.;
	SheetFrameStyle _now;

	bool _top = false;
	bool _bottom = false;
	double _radius = 0.;
	QRectF _shape;
	QPainterPath _outline;

	QImage _body;
	QImage _corners[4];
	QPoint _cornerPositions[4];
	bool _cornersReady = false;

};

// The zone over a list.

struct ListIsland {
	QRectF rect;
	double radius = 0.;
};

// The zone, a QImage, its key and whether it is painted at all are kept
// in the properties of the widget of the list, the field of the search
// paints no background of its own over the zone.
inline constexpr auto kListZoneProperty = "telewhiteListZone";
inline constexpr auto kListZoneKeyProperty = "telewhiteListZoneKey";
inline constexpr auto kListZoneOverlayProperty = "telewhiteListZoneOverlay";
inline constexpr auto kListZoneShapeProperty = "telewhiteListZoneShape";
inline constexpr auto kListZoneOnProperty = "telewhiteListZoneOn";
inline constexpr auto kGlassFieldProperty = "telewhiteGlassField";

// How far the rows fade into the color of the panel at the top.
inline constexpr auto kListZoneFade = 0.5;

[[nodiscard]] inline qint64 ListZoneKey(
		int palette,
		quint64 revision,
		QSize size) {
	return (qint64(palette & 0xFFFF) << 40)
		^ (qint64(revision & 0xFFFFU) << 24)
		^ (qint64(size.width() & 0xFFF) << 12)
		^ qint64(size.height() & 0xFFF);
}

// What doesn't change while the list is scrolled: the shadows of the
// islands, their gloss, the glow along the rim and the rim itself. The
// size is of the zone in its pixels, the result is transparent.
[[nodiscard]] inline QImage ListZoneOverlay(
		QSize size,
		double ratio,
		QColor bg,
		const std::vector<ListIsland> &islands,
		double line) {
	const auto pixels = QSize(
		int(std::ceil(size.width() * ratio)),
		int(std::ceil(size.height() * ratio)));
	if (pixels.isEmpty()) {
		return QImage();
	}
	auto result = QImage(pixels, QImage::Format_ARGB32_Premultiplied);
	result.setDevicePixelRatio(ratio);
	result.fill(Qt::transparent);
	const auto dark = (bg.lightnessF() < 0.5);
	auto look = LiquidLook();
	look.dark = dark;
	{
		auto p = QPainter(&result);
		p.setRenderHint(QPainter::Antialiasing);
		for (const auto &island : islands) {
			LiquidShadow(p, island.rect, island.radius, dark, line);
		}
		for (const auto &island : islands) {
			// The shadow of a neighbour doesn't lie on an island.
			const auto outline = LiquidPath(island.rect, island.radius);
			p.setCompositionMode(QPainter::CompositionMode_DestinationOut);
			p.fillPath(outline, QColor(0, 0, 0));
			p.setCompositionMode(QPainter::CompositionMode_SourceOver);
			auto gloss = QLinearGradient(
				island.rect.topLeft(),
				island.rect.bottomLeft());
			gloss.setColorAt(0., QColor(255, 255, 255, dark ? 10 : 24));
			gloss.setColorAt(0.55, QColor(255, 255, 255, 0));
			gloss.setColorAt(1., QColor(255, 255, 255, 0));
			p.fillPath(outline, QBrush(gloss));
		}
	}
	// The glow along the rim, as LiquidBody() adds it.
	const auto width = result.width();
	const auto height = result.height();
	for (const auto &island : islands) {
		const auto form = LiquidCornerFor(
			island.rect.width(),
			island.rect.height(),
			island.radius);
		const auto halfWidth = island.rect.width() * ratio / 2.;
		const auto halfHeight = island.rect.height() * ratio / 2.;
		const auto centerX = island.rect.x() * ratio + halfWidth;
		const auto centerY = island.rect.y() * ratio + halfHeight;
		const auto corner = form.box * ratio;
		const auto band = std::min({
			kLiquidBand * line * ratio,
			corner,
			0.6 * std::min(halfWidth, halfHeight) });
		if (band < 1.) {
			continue;
		}
		const auto fromX = std::clamp(
			int(std::floor(centerX - halfWidth)),
			0,
			width);
		const auto tillX = std::clamp(
			int(std::ceil(centerX + halfWidth)),
			0,
			width);
		const auto fromY = std::clamp(
			int(std::floor(centerY - halfHeight)),
			0,
			height);
		const auto tillY = std::clamp(
			int(std::ceil(centerY + halfHeight)),
			0,
			height);
		for (auto y = fromY; y < tillY; ++y) {
			const auto row = reinterpret_cast<quint32*>(result.scanLine(y));
			const auto py = y + 0.5 - centerY;
			const auto nearY = (halfHeight - std::abs(py) < band);
			for (auto x = fromX; x < tillX; ++x) {
				const auto px = x + 0.5 - centerX;
				if (!nearY && (halfWidth - std::abs(px) >= band)) {
					continue;
				}
				const auto edge = LiquidEdgeAt(
					px,
					py,
					halfWidth,
					halfHeight,
					corner,
					form.power);
				if (edge.depth < 0. || edge.depth >= band) {
					continue;
				}
				const auto left = 1. - edge.depth / band;
				const auto lit = -(edge.nx * 0.42 + edge.ny * 0.9075);
				const auto light = left
					* left
					* kLiquidBevel
					* (kLiquidBevelBase
						+ ((lit > 0.)
							? (0.65 * lit)
							: (-kLiquidBevelShade * lit)));
				// The white over what is there already, premultiplied.
				const auto add = std::clamp(light / 200., 0., 1.);
				const auto keep = 1. - add;
				const auto pixel = row[x];
				const auto channel = [&](int shift) {
					const auto was = double((pixel >> shift) & 0xFFU);
					return quint32(std::clamp(
						int(was * keep + 255. * add + 0.5),
						0,
						255));
				};
				row[x] = (channel(24) << 24)
					| (channel(16) << 16)
					| (channel(8) << 8)
					| channel(0);
			}
		}
	}
	{
		// The painter is gone before the image is returned.
		auto p = QPainter(&result);
		for (const auto &island : islands) {
			LiquidRim(p, island.rect, island.radius, look, line);
		}
	}
	return result;
}

// The zone made of its sharp picture: the color of the panel with the
// rows that are scrolled under it, opaque, in the device pixels. The
// rows are blurred and fade to the top, an island is the frosted rows
// under its color. This runs on every step of the scroll, so there is
// no lens here and all that stays the same comes with the overlay.
[[nodiscard]] inline QImage ListZone(
		QImage sharp,
		QColor bg,
		const std::vector<ListIsland> &islands,
		const QImage &overlay,
		double tint) {
	if (sharp.isNull()
		|| (sharp.format() != QImage::Format_ARGB32_Premultiplied)) {
		return QImage();
	}
	const auto frost = SheetFrost(sharp, 4);
	if (frost.isNull() || frost.size() != sharp.size()) {
		return QImage();
	}
	const auto ratio = double(sharp.devicePixelRatio());
	const auto width = sharp.width();
	const auto height = sharp.height();
	const auto red = double(bg.red());
	const auto green = double(bg.green());
	const auto blue = double(bg.blue());
	// The soft scroll edge: sharp at the list, blurred at the top.
	for (auto y = 0; y != height; ++y) {
		const auto down = (y + 0.5) / height;
		const auto smooth = down * down * (3. - 2. * down);
		const auto blur = std::pow(1. - smooth, 0.8);
		const auto fade = blur * kListZoneFade;
		const auto mixed = int(blur * (1. - fade) * 256. + 0.5);
		const auto kept = int((1. - blur) * (1. - fade) * 256. + 0.5);
		const auto addRed = int(red * fade * 256. + 128.);
		const auto addGreen = int(green * fade * 256. + 128.);
		const auto addBlue = int(blue * fade * 256. + 128.);
		const auto from = reinterpret_cast<const quint32*>(
			frost.constScanLine(y));
		const auto row = reinterpret_cast<quint32*>(sharp.scanLine(y));
		for (auto x = 0; x != width; ++x) {
			const auto exact = row[x];
			const auto soft = from[x];
			const auto r = (int((exact >> 16) & 0xFFU) * kept
				+ int((soft >> 16) & 0xFFU) * mixed
				+ addRed) >> 8;
			const auto g = (int((exact >> 8) & 0xFFU) * kept
				+ int((soft >> 8) & 0xFFU) * mixed
				+ addGreen) >> 8;
			const auto b = (int(exact & 0xFFU) * kept
				+ int(soft & 0xFFU) * mixed
				+ addBlue) >> 8;
			row[x] = 0xFF000000U
				| (quint32(std::min(r, 255)) << 16)
				| (quint32(std::min(g, 255)) << 8)
				| quint32(std::min(b, 255));
		}
	}
	const auto dark = (bg.lightnessF() < 0.5);
	const auto body = LiquidBodyColor(bg, dark);
	const auto veil = QColor(
		body.red(),
		body.green(),
		body.blue(),
		std::clamp(int(tint * 255. + 0.5), 0, 255));
	auto under = QBrush(frost);
	under.setTransform(QTransform::fromScale(1. / ratio, 1. / ratio));
	{
		// The painter is gone before the image is returned.
		auto p = QPainter(&sharp);
		p.setRenderHint(QPainter::Antialiasing);
		for (const auto &island : islands) {
			const auto outline = LiquidPath(island.rect, island.radius);
			p.fillPath(outline, under);
			p.fillPath(outline, veil);
		}
		if (!overlay.isNull()) {
			p.drawImage(0, 0, overlay);
		}
	}
	return sharp;
}

// Makes the zone of the widget and keeps it there. What stays the same
// while the list is scrolled is made once for a shape of the zone.
// False: there is no zone, the widget paints itself as before.
[[nodiscard]] inline bool ListZoneUpdate(
		QWidget *widget,
		QImage sharp,
		QColor bg,
		const std::vector<ListIsland> &islands,
		double tint,
		double line,
		qint64 key) {
	if (!widget || sharp.isNull()) {
		return false;
	}
	const auto ratio = double(sharp.devicePixelRatio());
	const auto size = QSize(
		int(sharp.width() / ratio),
		int(sharp.height() / ratio));
	auto shape = quint64(key);
	const auto mix = [&](double value) {
		shape = shape * 1000003ULL + quint64(qint64(value * 16.));
	};
	mix(sharp.width());
	mix(sharp.height());
	mix(line);
	for (const auto &island : islands) {
		mix(island.rect.x());
		mix(island.rect.y());
		mix(island.rect.width());
		mix(island.rect.height());
		mix(island.radius);
	}
	auto overlay = widget->property(
		kListZoneOverlayProperty).value<QImage>();
	const auto known = widget->property(kListZoneShapeProperty);
	if (overlay.isNull()
		|| !known.isValid()
		|| (known.toULongLong() != shape)) {
		overlay = ListZoneOverlay(size, ratio, bg, islands, line);
		widget->setProperty(
			kListZoneOverlayProperty,
			QVariant::fromValue(overlay));
		widget->setProperty(
			kListZoneShapeProperty,
			QVariant::fromValue(shape));
	}
	const auto zone = ListZone(std::move(sharp), bg, islands, overlay, tint);
	if (zone.isNull()) {
		return false;
	}
	widget->setProperty(kListZoneProperty, QVariant::fromValue(zone));
	widget->setProperty(kListZoneKeyProperty, QVariant::fromValue(key));
	return true;
}

// False: there is no zone of this key, it has to be made again.
[[nodiscard]] inline bool ListZonePaint(
		QPainter &p,
		const QWidget *widget,
		QPoint position,
		qint64 key) {
	if (widget->property(kListZoneKeyProperty).toLongLong() != key) {
		return false;
	}
	const auto zone = widget->property(kListZoneProperty).value<QImage>();
	if (zone.isNull()) {
		return false;
	}
	p.drawImage(position, zone);
	return true;
}

} // namespace Telewhite
