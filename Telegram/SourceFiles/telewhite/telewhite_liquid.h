/*
This file is part of Telewhite, a fork of Telegram Desktop.

For license and copyright information please follow this link:
https://github.com/telegramdesktop/tdesktop/blob/master/LEGAL
*/
#pragma once

#include <QtCore/QSemaphore>
#include <QtCore/QThreadPool>
#include <QtGui/QColor>
#include <QtGui/QImage>
#include <QtGui/QLinearGradient>
#include <QtGui/QPainter>
#include <QtGui/QPainterPath>
#include <QtGui/QPen>
#include <QtGui/QRadialGradient>

#include <algorithm>
#include <cmath>
#include <vector>

namespace Telewhite {

// Liquid Glass. The glass bends the light before it blurs it: a lens
// along the rim shows the backdrop squeezed to the edge, the body is the
// frosted backdrop under a lifted tint, the rim has two glints in the
// opposite corners. Qt only, so the widgets of ui/ and a test outside of
// the app can include this file as is.
//
// Batch 45: the lens bends the frosted backdrop, not the sharp one, so
// a text under a bar is never read through its rim, the rim has a bevel,
// and a page (the profile) gets a soft backdrop made of a picture.

struct LiquidLook {
	double tint = 0.5; // The opacity of the body color.
	double shine = 1.; // The gloss and the rim, 1 - as designed.
	double lens = 1.; // The refraction along the rim, 0 - none.
	double clear = 0.; // The share of the sharp backdrop in the lens.
	double saturation = 1.35; // Of the backdrop under the glass.
	bool dark = true;
};

// At 100% scale: the width of the lens, its largest shift, how much
// the red and the blue are shifted apart, the shift of the sharp share
// and the strength of the bevel in the color levels.
inline constexpr auto kLiquidBand = 14.;
inline constexpr auto kLiquidShift = 20.;
inline constexpr auto kLiquidDispersion = 0.14;
inline constexpr auto kLiquidClearShift = 7.;
inline constexpr auto kLiquidBevel = 13.;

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
	// The lens reads the frost as it was, the body is written over it.
	const auto source = frost;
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
	const auto band = std::min({
		full,
		corner,
		0.6 * std::min(halfWidth, halfHeight) });
	const auto scale = (full > 0.) ? (band / full) : 0.;
	const auto reach = kLiquidShift * line * ratio * look.lens * scale;
	const auto clearReach = kLiquidClearShift
		* line
		* ratio
		* look.lens
		* scale;
	const auto clear = std::clamp(look.clear, 0., 1.);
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
	const auto bevel = kLiquidBevel * std::clamp(look.shine, 0., 2.);
	const auto pack = [](double value) {
		return quint32(std::clamp(int(value + 0.5), 0, 255));
	};
	const auto sharpBits = sharp.constBits();
	const auto sharpStride = sharp.bytesPerLine();
	const auto frostBits = source.constBits();
	const auto frostStride = source.bytesPerLine();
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
			auto light = 0.;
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
					const auto dx = edge.nx * reach * bend;
					const auto dy = edge.ny * reach * bend;
					const auto bent = [&](double shifted, int shift) {
						return LiquidChannel(
							frostBits,
							frostStride,
							width,
							height,
							x + dx * shifted,
							y + dy * shifted,
							shift);
					};
					red = bent(1. + kLiquidDispersion, 16);
					green = bent(1., 8);
					blue = bent(1. - kLiquidDispersion, 0);
					if (clear > 0.) {
						const auto cx = edge.nx * clearReach * bend;
						const auto cy = edge.ny * clearReach * bend;
						const auto seen = [&](int shift) {
							return LiquidChannel(
								sharpBits,
								sharpStride,
								width,
								height,
								x + cx,
								y + cy,
								shift);
						};
						const auto share = clear * bend;
						red += (seen(16) - red) * share;
						green += (seen(8) - green) * share;
						blue += (seen(0) - blue) * share;
					}
					// The light comes from the top left corner.
					light = -(edge.nx * 0.5 + edge.ny * 0.86) * bend * bevel;
				}
			}
			const auto gray = red * 0.299 + green * 0.587 + blue * 0.114;
			red = (gray + (red - gray) * look.saturation) * keep
				+ bodyRed
				+ light;
			green = (gray + (green - gray) * look.saturation) * keep
				+ bodyGreen
				+ light;
			blue = (gray + (blue - gray) * look.saturation) * keep
				+ bodyBlue
				+ light;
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

// A box blur of an ARGB32_Premultiplied image, the edges are repeated.
inline void LiquidBoxBlur(QImage &image, int radius, int passes) {
	const auto width = image.width();
	const auto height = image.height();
	if (radius < 1
		|| passes < 1
		|| width < 2
		|| height < 2
		|| (image.format() != QImage::Format_ARGB32_Premultiplied)) {
		return;
	}
	const auto window = 2 * radius + 1;
	const auto side = std::max(width, height);
	auto line = std::vector<quint32>(side);
	const auto blur = [&](quint32 *data, int count, qsizetype step) {
		const auto at = [&](int index) -> quint32& {
			return *reinterpret_cast<quint32*>(
				reinterpret_cast<uchar*>(data) + index * step);
		};
		for (auto i = 0; i != count; ++i) {
			line[i] = at(i);
		}
		int sums[4] = { 0, 0, 0, 0 };
		const auto add = [&](int index, int sign) {
			const auto pixel = line[std::clamp(index, 0, count - 1)];
			for (auto c = 0; c != 4; ++c) {
				sums[c] += sign * int((pixel >> (8 * c)) & 0xFFU);
			}
		};
		for (auto i = -radius; i <= radius; ++i) {
			add(i, 1);
		}
		for (auto i = 0; i != count; ++i) {
			auto pixel = quint32(0);
			for (auto c = 0; c != 4; ++c) {
				pixel |= quint32((sums[c] + window / 2) / window) << (8 * c);
			}
			at(i) = pixel;
			add(i - radius, -1);
			add(i + radius + 1, 1);
		}
	};
	const auto stride = image.bytesPerLine();
	const auto bits = image.bits();
	for (auto pass = 0; pass != passes; ++pass) {
		for (auto y = 0; y != height; ++y) {
			blur(reinterpret_cast<quint32*>(bits + y * stride), width, 4);
		}
		for (auto x = 0; x != width; ++x) {
			blur(reinterpret_cast<quint32*>(bits) + x, height, stride);
		}
	}
}

[[nodiscard]] inline QThreadPool &LiquidWorkers() {
	static auto pool = QThreadPool();
	return pool;
}

template <typename Callback>
inline void LiquidRows(int height, bool parallel, Callback rows) {
	const auto count = parallel
		? std::clamp(LiquidWorkers().maxThreadCount(), 1, 4)
		: 1;
	if (count == 1) {
		rows(0, height);
		return;
	}
	auto done = QSemaphore();
	auto pending = 0;
	for (auto i = 1; i < count; ++i) {
		const auto from = int(qint64(height) * i / count);
		const auto till = int(qint64(height) * (i + 1) / count);
		if (LiquidWorkers().tryStart([=, &done] {
			rows(from, till);
			done.release();
		})) {
			++pending;
		} else {
			rows(from, till);
		}
	}
	rows(0, height / count);
	done.acquire(pending);
}

[[nodiscard]] inline QImage LiquidStretch(
		const QImage &image,
		QSize size,
		bool opaque = true) {
	const auto sourceWidth = image.width();
	const auto sourceHeight = image.height();
	const auto width = size.width();
	const auto height = size.height();
	if (image.isNull()
		|| (width <= 0)
		|| (height <= 0)
		|| ((image.format() != QImage::Format_ARGB32_Premultiplied)
			&& (image.format() != QImage::Format_RGB32))) {
		return QImage();
	}
	auto result = QImage(size, QImage::Format_ARGB32_Premultiplied);
	if (result.isNull()) {
		return QImage();
	}
	const auto bits = result.bits();
	const auto stride = result.bytesPerLine();
	auto indexes = std::vector<int>(size_t(width));
	auto weights = std::vector<quint32>(size_t(width));
	const auto kx = double(sourceWidth) / width;
	const auto ky = double(sourceHeight) / height;
	for (auto x = 0; x != width; ++x) {
		const auto sx = std::clamp(
			(x + 0.5) * kx - 0.5,
			0.,
			sourceWidth - 1.);
		const auto index = int(sx);
		indexes[size_t(x)] = index;
		weights[size_t(x)] = quint32((sx - index) * 256. + 0.5);
	}
	// Two pixels mixed: 256 is the whole second one.
	const auto mix = [](quint32 first, quint32 second, quint32 weight) {
		const auto keep = 256U - weight;
		const auto low = (((first & 0x00FF00FFU) * keep
			+ (second & 0x00FF00FFU) * weight
			+ 0x00800080U) >> 8) & 0x00FF00FFU;
		const auto high = (((first >> 8) & 0x00FF00FFU) * keep
			+ ((second >> 8) & 0x00FF00FFU) * weight
			+ 0x00800080U) & 0xFF00FF00U;
		return low | high;
	};
	const auto alpha = (opaque ? 0xFF000000U : 0U);
	const auto taps = indexes.data();
	const auto parts = weights.data();
	const auto parallel = (qint64(width) * height >= 400000) && (height >= 64);
	LiquidRows(height, parallel, [&](int from, int till) {
		auto between = std::vector<quint32>(size_t(sourceWidth) + 1);
		const auto data = between.data();
		for (auto y = from; y != till; ++y) {
			const auto sy = std::clamp(
				(y + 0.5) * ky - 0.5,
				0.,
				sourceHeight - 1.);
			const auto y0 = int(sy);
			const auto y1 = std::min(y0 + 1, sourceHeight - 1);
			const auto weight = quint32((sy - y0) * 256. + 0.5);
			const auto top = reinterpret_cast<const quint32*>(
				image.constScanLine(y0));
			const auto bottom = reinterpret_cast<const quint32*>(
				image.constScanLine(y1));
			for (auto i = 0; i != sourceWidth; ++i) {
				data[i] = mix(top[i], bottom[i], weight) | alpha;
			}
			data[sourceWidth] = data[sourceWidth - 1];
			const auto row = reinterpret_cast<quint32*>(bits + y * stride);
			for (auto x = 0; x != width; ++x) {
				const auto index = taps[x];
				row[x] = mix(data[index], data[index + 1], parts[x]);
			}
		}
	});
	return result;
}

// The backdrop of a glass page made of a picture (the userpic in the
// profile): the picture blurred until only its colors are left, more
// saturated, never too bright for the texts of a dark theme and never
// too dark for the texts of a light one, fading down. The size is of
// the page in the widget pixels, the result is in the device pixels and
// is painted over the page color.
[[nodiscard]] inline QImage LiquidAmbient(
		const QImage &picture,
		QSize size,
		double ratio,
		bool dark) {
	constexpr auto kSeed = 32;
	constexpr auto kReduce = 6;
	if (picture.isNull() || size.isEmpty() || ratio <= 0.) {
		return QImage();
	}
	auto seed = QImage(kSeed, kSeed, QImage::Format_ARGB32_Premultiplied);
	seed.fill(dark ? QColor(40, 40, 44) : QColor(220, 220, 226));
	{
		auto p = QPainter(&seed);
		p.setRenderHint(QPainter::SmoothPixmapTransform);
		p.drawImage(QRect(0, 0, kSeed, kSeed), picture);
	}
	LiquidBoxBlur(seed, 2, 2);

	const auto width = std::clamp(size.width() / kReduce, 8, 400);
	const auto height = std::clamp(size.height() / kReduce, 8, 600);
	auto small = seed.scaled(
		width,
		height,
		Qt::IgnoreAspectRatio,
		Qt::SmoothTransformation
	).convertToFormat(QImage::Format_ARGB32_Premultiplied);
	LiquidBoxBlur(small, std::max(std::min(width, height) / 14, 2), 2);

	for (auto y = 0; y != height; ++y) {
		const auto row = reinterpret_cast<quint32*>(small.scanLine(y));
		const auto down = (height > 1) ? (y / double(height - 1)) : 0.;
		const auto fading = (dark ? 0.62 : 0.6) * (1. - 0.45 * down);
		for (auto x = 0; x != width; ++x) {
			const auto pixel = row[x];
			auto red = double((pixel >> 16) & 0xFFU) / 255.;
			auto green = double((pixel >> 8) & 0xFFU) / 255.;
			auto blue = double(pixel & 0xFFU) / 255.;
			const auto gray = red * 0.299 + green * 0.587 + blue * 0.114;
			const auto vivid = [&](double value) {
				return std::clamp(gray + (value - gray) * 2.2, 0., 1.);
			};
			red = vivid(red);
			green = vivid(green);
			blue = vivid(blue);
			// A gray picture gives a weak backdrop, a colorful one - a full.
			const auto chroma = std::max({ red, green, blue })
				- std::min({ red, green, blue });
			const auto opacity = fading
				* std::clamp(0.5 + 1.5 * chroma, 0.5, 1.);
			const auto bright = red * 0.299 + green * 0.587 + blue * 0.114;
			if (dark) {
				const auto wanted = std::clamp(bright * 0.62, 0.07, 0.22);
				const auto change = std::min(
					wanted / std::max(bright, 0.04),
					3.);
				red = std::min(red * change, 1.);
				green = std::min(green * change, 1.);
				blue = std::min(blue * change, 1.);
			} else {
				const auto wanted = std::clamp(
					0.74 + bright * 0.2,
					0.74,
					0.92);
				if (bright < wanted) {
					const auto mix = (wanted - bright)
						/ std::max(1. - bright, 0.001);
					red += (1. - red) * mix;
					green += (1. - green) * mix;
					blue += (1. - blue) * mix;
				} else {
					const auto change = wanted / bright;
					red *= change;
					green *= change;
					blue *= change;
				}
			}
			const auto channel = [&](double value) {
				return quint32(std::clamp(
					int(value * opacity * 255. + 0.5),
					0,
					255));
			};
			row[x] = (channel(1.) << 24)
				| (channel(red) << 16)
				| (channel(green) << 8)
				| channel(blue);
		}
	}
	auto result = LiquidStretch(
		small,
		QSize(
			std::max(int(std::ceil(size.width() * ratio)), 1),
			std::max(int(std::ceil(size.height() * ratio)), 1)),
		false);
	result.setDevicePixelRatio(ratio);
	return result;
}

// The part of the page backdrop under a rect of a widget, the origin is
// the top left corner of the widget in the page.
inline void LiquidAmbientPaint(
		QPainter &p,
		const QImage &ambient,
		QRect rect,
		QPoint origin) {
	if (ambient.isNull() || rect.isEmpty()) {
		return;
	}
	const auto ratio = ambient.devicePixelRatio();
	const auto from = rect.translated(origin);
	p.drawImage(
		QRectF(rect),
		ambient,
		QRectF(
			from.x() * ratio,
			from.y() * ratio,
			from.width() * ratio,
			from.height() * ratio));
}

// The backdrop seen through a card of the page that paints its content
// itself: the colors of the backdrop are added to a dark card and are
// multiplied with a light one, a thin veil lifts the body of the glass.
inline void LiquidCardTint(
		QPainter &p,
		const QImage &ambient,
		QRectF card,
		double radius,
		QPoint origin,
		bool dark) {
	if (card.isEmpty()) {
		return;
	}
	auto shape = QPainterPath();
	shape.addRoundedRect(card, radius, radius);
	p.save();
	p.setRenderHint(QPainter::Antialiasing);
	p.setClipPath(shape);
	if (!ambient.isNull()) {
		p.setCompositionMode(dark
			? QPainter::CompositionMode_Screen
			: QPainter::CompositionMode_Multiply);
		p.setOpacity(dark ? 1. : 0.7);
		LiquidAmbientPaint(p, ambient, card.toAlignedRect(), origin);
		p.setOpacity(1.);
		p.setCompositionMode(QPainter::CompositionMode_SourceOver);
	}
	if (dark) {
		p.fillPath(shape, QColor(255, 255, 255, 11));
	}
	p.restore();
}

} // namespace Telewhite
