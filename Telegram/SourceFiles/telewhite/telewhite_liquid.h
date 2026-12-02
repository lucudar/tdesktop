/*
This file is part of Telewhite, a fork of Telegram Desktop.

For license and copyright information please follow this link:
https://github.com/telegramdesktop/tdesktop/blob/master/LEGAL
*/
#pragma once

#include <QtGui/QColor>
#include <QtGui/QImage>
#include <QtGui/QLinearGradient>
#include <QtGui/QPainter>
#include <QtGui/QPainterPath>
#include <QtGui/QPen>
#include <QtGui/QRadialGradient>

#include <algorithm>
#include <cmath>

namespace Telewhite {

// Liquid Glass, batch 44. The glass bends the light before it blurs it:
// a lens along the rim shows the sharp backdrop squeezed to the edge,
// the body is the frosted backdrop under a lifted tint, the rim has two
// glints in the opposite corners. Qt only, so the widgets of ui/ and
// a test outside of the app can include this file as is.

struct LiquidLook {
	double tint = 0.5; // The opacity of the body color.
	double shine = 1.; // The gloss and the rim, 1 - as designed.
	double lens = 1.; // The refraction along the rim, 0 - none.
	double saturation = 1.35; // Of the backdrop under the glass.
	bool dark = true;
};

// At 100% scale: the width of the lens, its largest shift, how much
// the red and the blue are shifted apart and how sharp the rim is.
inline constexpr auto kLiquidBand = 14.;
inline constexpr auto kLiquidShift = 7.;
inline constexpr auto kLiquidDispersion = 0.14;
inline constexpr auto kLiquidMix = 0.65;

// The body of the glass: the bar color lifted to the white, so
// the glass is seen even over a pure black wallpaper.
[[nodiscard]] inline QColor LiquidBodyColor(QColor bar, bool dark) {
	const auto lift = dark
		? std::clamp(0.22 - 0.5 * double(bar.lightnessF()), 0.08, 0.22)
		: 0.5;
	const auto mix = [&](int value) {
		return std::clamp(value + int((255 - value) * lift), 0, 255);
	};
	return QColor(mix(bar.red()), mix(bar.green()), mix(bar.blue()));
}

struct LiquidEdge {
	double depth = 0.; // From the rim to the inside.
	double nx = 0.; // The normal to the outside.
	double ny = 0.;
};

// A point of a rounded rect, relative to its center.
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
		const auto length = std::max(std::sqrt(qx * qx + qy * qy), 0.001);
		result.depth = radius - length;
		result.nx = qx / length;
		result.ny = qy / length;
	} else if (qx > qy) {
		result.depth = radius - qx;
		result.nx = 1.;
	} else {
		result.depth = radius - qy;
		result.ny = 1.;
	}
	if (x < 0.) {
		result.nx = -result.nx;
	}
	if (y < 0.) {
		result.ny = -result.ny;
	}
	return result;
}

// One channel of an opaque ARGB32 image between the pixels.
[[nodiscard]] inline double LiquidChannel(
		const uchar *bits,
		qsizetype stride,
		int width,
		int height,
		double x,
		double y,
		int shift) {
	x = std::clamp(x, 0., width - 1.);
	y = std::clamp(y, 0., height - 1.);
	const auto x0 = int(x);
	const auto y0 = int(y);
	const auto x1 = std::min(x0 + 1, width - 1);
	const auto y1 = std::min(y0 + 1, height - 1);
	const auto fx = x - x0;
	const auto fy = y - y0;
	const auto row0 = reinterpret_cast<const quint32*>(bits + y0 * stride);
	const auto row1 = reinterpret_cast<const quint32*>(bits + y1 * stride);
	const auto value = [&](quint32 pixel) {
		return double((pixel >> shift) & 0xFFU);
	};
	const auto top = value(row0[x0]) * (1. - fx) + value(row0[x1]) * fx;
	const auto bottom = value(row1[x0]) * (1. - fx) + value(row1[x1]) * fx;
	return top * (1. - fy) + bottom * fy;
}

// The glass of an island over the frosted backdrop: both images are of
// the same widget, in ARGB32_Premultiplied, without transparent pixels.
// The result is transparent outside of the island (in the widget pixels).
[[nodiscard]] inline QImage LiquidBody(
		const QImage &sharp,
		QImage frost,
		QRectF island,
		double radius,
		QColor body,
		const LiquidLook &look,
		double line) {
	if (frost.isNull()
		|| island.isEmpty()
		|| (sharp.size() != frost.size())
		|| (sharp.format() != QImage::Format_ARGB32_Premultiplied)
		|| (frost.format() != QImage::Format_ARGB32_Premultiplied)) {
		return QImage();
	}
	const auto ratio = double(frost.devicePixelRatio());
	const auto width = frost.width();
	const auto height = frost.height();
	const auto rounded = std::min({
		radius,
		double(island.width()) / 2.,
		double(island.height()) / 2. });
	const auto halfWidth = island.width() * ratio / 2.;
	const auto halfHeight = island.height() * ratio / 2.;
	const auto centerX = island.x() * ratio + halfWidth;
	const auto centerY = island.y() * ratio + halfHeight;
	const auto corner = rounded * ratio;
	const auto full = kLiquidBand * line * ratio;
	const auto band = std::min(full, corner);
	const auto reach = kLiquidShift * line * ratio * look.lens * band / full;
	const auto lens = (band >= 1.) && (reach > 0.);
	const auto fromX = std::clamp(int(std::floor(centerX - halfWidth)), 0, width);
	const auto tillX = std::clamp(int(std::ceil(centerX + halfWidth)), 0, width);
	const auto fromY = std::clamp(int(std::floor(centerY - halfHeight)), 0, height);
	const auto tillY = std::clamp(int(std::ceil(centerY + halfHeight)), 0, height);
	const auto tint = std::clamp(look.tint, 0., 1.);
	const auto keep = 1. - tint;
	const auto bodyRed = body.red() * tint;
	const auto bodyGreen = body.green() * tint;
	const auto bodyBlue = body.blue() * tint;
	const auto pack = [](double value) {
		return quint32(std::clamp(int(value + 0.5), 0, 255));
	};
	const auto bits = sharp.constBits();
	const auto stride = sharp.bytesPerLine();
	for (auto y = fromY; y < tillY; ++y) {
		const auto row = reinterpret_cast<quint32*>(frost.scanLine(y));
		const auto py = y + 0.5 - centerY;
		const auto nearY = (halfHeight - std::abs(py) < band);
		for (auto x = fromX; x < tillX; ++x) {
			const auto px = x + 0.5 - centerX;
			const auto pixel = row[x];
			auto red = double((pixel >> 16) & 0xFFU);
			auto green = double((pixel >> 8) & 0xFFU);
			auto blue = double(pixel & 0xFFU);
			if (lens && (nearY || (halfWidth - std::abs(px) < band))) {
				const auto edge = LiquidEdgeAt(
					px,
					py,
					halfWidth,
					halfHeight,
					corner);
				if (edge.depth >= 0. && edge.depth < band) {
					const auto left = 1. - edge.depth / band;
					const auto bend = left * left;
					const auto mix = kLiquidMix * bend;
					const auto dx = edge.nx * reach * bend;
					const auto dy = edge.ny * reach * bend;
					const auto sample = [&](double scale, int shift) {
						return LiquidChannel(
							bits,
							stride,
							width,
							height,
							x + dx * scale,
							y + dy * scale,
							shift);
					};
					red += (sample(1. + kLiquidDispersion, 16) - red) * mix;
					green += (sample(1., 8) - green) * mix;
					blue += (sample(1. - kLiquidDispersion, 0) - blue) * mix;
				}
			}
			const auto gray = red * 0.299 + green * 0.587 + blue * 0.114;
			red = (gray + (red - gray) * look.saturation) * keep + bodyRed;
			green = (gray + (green - gray) * look.saturation) * keep
				+ bodyGreen;
			blue = (gray + (blue - gray) * look.saturation) * keep + bodyBlue;
			row[x] = 0xFF000000U
				| (pack(red) << 16)
				| (pack(green) << 8)
				| pack(blue);
		}
	}
	const auto alpha = [&](int value) {
		return std::clamp(int(value * look.shine), 0, 255);
	};
	auto p = QPainter(&frost);
	p.setRenderHint(QPainter::Antialiasing);
	auto shape = QPainterPath();
	shape.addRoundedRect(island, rounded, rounded);
	auto gloss = QLinearGradient(island.topLeft(), island.bottomLeft());
	gloss.setColorAt(0., QColor(255, 255, 255, alpha(look.dark ? 26 : 96)));
	gloss.setColorAt(0.5, QColor(255, 255, 255, 0));
	gloss.setColorAt(0.8, QColor(255, 255, 255, 0));
	gloss.setColorAt(1., QColor(255, 255, 255, alpha(look.dark ? 10 : 40)));
	p.fillPath(shape, QBrush(gloss));

	// Only the pixels under a painted shape are changed, so the corners
	// are cut by the area around the island, not by the island itself.
	auto around = QPainterPath();
	around.setFillRule(Qt::OddEvenFill);
	around.addRect(QRectF(0., 0., width / ratio, height / ratio));
	around.addRoundedRect(island, rounded, rounded);
	p.setCompositionMode(QPainter::CompositionMode_DestinationOut);
	p.fillPath(around, QColor(0, 0, 0));
	p.end();
	return frost;
}

// The soft shadow under an island, painted before its body.
inline void LiquidShadow(
		QPainter &p,
		QRectF island,
		double radius,
		bool dark,
		double line) {
	if (island.isEmpty()) {
		return;
	}
	const auto rounded = std::min({
		radius,
		double(island.width()) / 2.,
		double(island.height()) / 2. });
	const double grows[] = { 1.5, 3., 5., 8. };
	const int alphas[] = { 34, 24, 16, 8 };
	p.save();
	p.setRenderHint(QPainter::Antialiasing);
	p.setPen(Qt::NoPen);
	for (auto i = 0; i != 4; ++i) {
		const auto grow = grows[i] * line;
		p.setBrush(QColor(0, 0, 0, dark ? alphas[i] : (alphas[i] / 2)));
		p.drawRoundedRect(
			island.adjusted(-grow, -grow * 0.4, grow, grow * 1.4),
			rounded + grow,
			rounded + grow);
	}
	p.restore();
}

// The rim of an island: a thin line that is brighter on the top and
// two glints, in the top left and in the bottom right corners.
inline void LiquidRim(
		QPainter &p,
		QRectF island,
		double radius,
		const LiquidLook &look,
		double line) {
	if (island.isEmpty()) {
		return;
	}
	const auto half = line / 2.;
	const auto rounded = std::min({
		radius,
		double(island.width()) / 2.,
		double(island.height()) / 2. });
	const auto shape = island.marginsRemoved(
		QMarginsF(half, half, half, half));
	const auto inner = std::max(rounded - half, 0.);
	const auto white = [&](double opacity) {
		return QColor(
			255,
			255,
			255,
			std::clamp(int(opacity * look.shine * 255.), 0, 255));
	};
	p.save();
	p.setRenderHint(QPainter::Antialiasing);
	p.setBrush(Qt::NoBrush);
	if (!look.dark) {
		p.setPen(QPen(QColor(0, 0, 0, 22), line));
		p.drawRoundedRect(
			island.marginsAdded(QMarginsF(half, half, half, half)),
			rounded + half,
			rounded + half);
	}
	auto base = QLinearGradient(shape.topLeft(), shape.bottomLeft());
	base.setColorAt(0., white(look.dark ? 0.2 : 0.75));
	base.setColorAt(0.55, white(look.dark ? 0.06 : 0.3));
	base.setColorAt(1., white(look.dark ? 0.1 : 0.45));
	p.setPen(QPen(QBrush(base), line));
	p.drawRoundedRect(shape, inner, inner);

	const auto reach = std::clamp(
		double(island.height()) * 1.4,
		18. * line,
		72. * line);
	const auto glint = [&](QPointF center) {
		auto gradient = QRadialGradient(center, reach);
		gradient.setColorAt(0., white(look.dark ? 0.6 : 0.9));
		gradient.setColorAt(1., QColor(255, 255, 255, 0));
		p.setPen(QPen(QBrush(gradient), line));
		p.drawRoundedRect(shape, inner, inner);
	};
	glint(shape.topLeft() + QPointF(rounded * 0.3, 0.));
	glint(shape.bottomRight() - QPointF(rounded * 0.3, 0.));
	p.restore();
}

} // namespace Telewhite
