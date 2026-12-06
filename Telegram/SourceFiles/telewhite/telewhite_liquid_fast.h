/*
This file is part of Telewhite, a fork of Telegram Desktop.

For license and copyright information please follow this link:
https://github.com/telegramdesktop/tdesktop/blob/master/LEGAL
*/
#pragma once

#include "telewhite_liquid.h"

#include <QtCore/QElapsedTimer>

#include <array>

namespace Telewhite {

// Batch 55, the speed. The glass of a bar of a chat is made again on
// every step of the scroll, LiquidBody() did it in the floating point
// for every pixel of the bar. Here the same material is made of the
// reduced backdrop right away: the color of the body and the saturation
// are mixed into the small picture, a row of the island is stretched
// from two of its rows in the integers, the lens along a straight side
// is a shift of those rows. Only the corners are counted for a pixel,
// from a table that is kept for the form. The shadow and the rim don't
// change with the backdrop, they are kept as a picture too.
//
// Qt only, as telewhite_liquid.h.

// The reduced and blurred backdrop of a widget: the pixel (x, y) of the
// widget lies at (ox + x * kx, oy + y * ky) of the picture, in the
// indexes of its pixels. The picture is opaque, of 32 bits.
struct LiquidBackdrop {
	QImage image;
	double kx = 1.;
	double ky = 1.;
	double ox = 0.;
	double oy = 0.;
};

// The channels of the backdrop under the body color, multiplied by 64.
struct LiquidPlanes {
	int width = 0;
	int height = 0;
	std::vector<quint16> red;
	std::vector<quint16> green;
	std::vector<quint16> blue;
};

inline constexpr auto kLiquidPlaneShift = 6;
inline constexpr auto kLiquidPlaneOne = (1 << kLiquidPlaneShift);
inline constexpr auto kLiquidLevelShift = 2 * kLiquidPlaneShift;
inline constexpr auto kLiquidLevelMax = (255 << kLiquidLevelShift);

inline void LiquidFillPlanes(
		LiquidPlanes &planes,
		const QImage &image,
		QColor body,
		const LiquidLook &look) {
	const auto width = image.width();
	const auto height = image.height();
	const auto count = size_t(width) * size_t(height);
	planes.width = width;
	planes.height = height;
	planes.red.resize(count);
	planes.green.resize(count);
	planes.blue.resize(count);
	const auto tint = std::clamp(look.tint, 0., 1.);
	const auto keep = 1. - tint;
	// value = (gray + (channel - gray) * saturation) * keep + body * tint.
	const auto own = int(std::lround(
		look.saturation * keep * kLiquidPlaneOne * 256.));
	const auto shared = int(std::lround(
		(1. - look.saturation) * keep * kLiquidPlaneOne * 16.));
	const auto base = [&](int value) {
		return int(std::lround(value * tint * kLiquidPlaneOne * 256.)) + 128;
	};
	const auto baseRed = base(body.red());
	const auto baseGreen = base(body.green());
	const auto baseBlue = base(body.blue());
	const auto limit = 255 * kLiquidPlaneOne;
	auto index = size_t(0);
	for (auto y = 0; y != height; ++y) {
		const auto row = reinterpret_cast<const quint32*>(
			image.constScanLine(y));
		for (auto x = 0; x != width; ++x) {
			const auto pixel = row[x];
			const auto red = int((pixel >> 16) & 0xFFU);
			const auto green = int((pixel >> 8) & 0xFFU);
			const auto blue = int(pixel & 0xFFU);
			// The gray multiplied by 256.
			const auto gray = red * 77 + green * 150 + blue * 29;
			const auto common = (gray * shared) / 16;
			planes.red[index] = quint16(std::clamp(
				(red * own + common + baseRed) >> 8,
				0,
				limit));
			planes.green[index] = quint16(std::clamp(
				(green * own + common + baseGreen) >> 8,
				0,
				limit));
			planes.blue[index] = quint16(std::clamp(
				(blue * own + common + baseBlue) >> 8,
				0,
				limit));
			++index;
		}
	}
}

// The grain of LiquidBody() in the levels multiplied by 4096, a tile.
[[nodiscard]] inline const std::array<qint16, 4096> &LiquidGrainTile() {
	static const auto result = [] {
		auto tile = std::array<qint16, 4096>();
		for (auto y = 0; y != 64; ++y) {
			for (auto x = 0; x != 64; ++x) {
				tile[size_t(y * 64 + x)] = qint16(std::lround(
					LiquidGrain(x, y) * kLiquidGrain * 4096.));
			}
		}
		return tile;
	}();
	return result;
}

// What the lens and the glow do in a pixel near a corner: the shift in
// the parts of the largest one, the light in the parts of the bevel.
struct LiquidFormEdge {
	float dx = 0.;
	float dy = 0.;
	float light = 0.;
};

// The strips of the left and of the right side of an island, they are
// as wide as the corner box. Between them the lens depends on the row
// only.
struct LiquidForm {
	double halfWidth = 0.;
	double halfHeight = 0.;
	double offsetX = 0.;
	double offsetY = 0.;
	double corner = 0.;
	double power = 0.;
	double band = 0.;
	int strip = 0;
	int columns = 0;
	int rows = 0;
	std::vector<LiquidFormEdge> edges;
};

[[nodiscard]] inline const LiquidForm &LiquidFormFor(
		double halfWidth,
		double halfHeight,
		double offsetX,
		double offsetY,
		double corner,
		double power,
		double band,
		int strip,
		int columns,
		int rows) {
	constexpr auto kKept = 12;
	static auto forms = std::vector<LiquidForm>();
	for (const auto &form : forms) {
		if (form.halfWidth == halfWidth
			&& form.halfHeight == halfHeight
			&& form.offsetX == offsetX
			&& form.offsetY == offsetY
			&& form.corner == corner
			&& form.power == power
			&& form.band == band
			&& form.strip == strip
			&& form.columns == columns
			&& form.rows == rows) {
			return form;
		}
	}
	if (int(forms.size()) >= kKept) {
		forms.erase(forms.begin());
	}
	auto form = LiquidForm();
	form.halfWidth = halfWidth;
	form.halfHeight = halfHeight;
	form.offsetX = offsetX;
	form.offsetY = offsetY;
	form.corner = corner;
	form.power = power;
	form.band = band;
	form.strip = strip;
	form.columns = columns;
	form.rows = rows;
	form.edges.resize(size_t(rows) * size_t(2 * strip));
	if (band >= 1.) {
		auto index = size_t(0);
		for (auto y = 0; y != rows; ++y) {
			const auto py = y + 0.5 - offsetY;
			for (auto i = 0; i != 2 * strip; ++i) {
				const auto x = (i < strip) ? i : (columns - 2 * strip + i);
				const auto px = x + 0.5 - offsetX;
				const auto edge = LiquidEdgeAt(
					px,
					py,
					halfWidth,
					halfHeight,
					corner,
					power);
				if (edge.depth >= 0. && edge.depth < band) {
					const auto left = 1. - edge.depth / band;
					const auto bend = left * left;
					const auto lit = -(edge.nx * 0.42 + edge.ny * 0.9075);
					auto &entry = form.edges[index];
					entry.dx = float(edge.nx * bend);
					entry.dy = float(edge.ny * bend);
					entry.light = float(bend
						* (kLiquidBevelBase
							+ ((lit > 0.)
								? (0.65 * lit)
								: (-kLiquidBevelShade * lit))));
				}
				++index;
			}
		}
	}
	forms.push_back(std::move(form));
	return forms.back();
}

// The same glass as LiquidBody() makes, of the reduced backdrop. The
// result is of the size (in the device pixels) and is transparent
// outside of the island, the island is in the logical pixels.
[[nodiscard]] inline QImage LiquidFastBody(
		const LiquidBackdrop &backdrop,
		QSize size,
		double ratio,
		QRectF island,
		double radius,
		QColor body,
		const LiquidLook &look,
		double line) {
	const auto &from = backdrop.image;
	if (from.isNull()
		|| size.isEmpty()
		|| island.isEmpty()
		|| (ratio <= 0.)
		|| ((from.format() != QImage::Format_ARGB32_Premultiplied)
			&& (from.format() != QImage::Format_RGB32))) {
		return QImage();
	}
	auto result = QImage(size, QImage::Format_ARGB32_Premultiplied);
	result.setDevicePixelRatio(ratio);
	result.fill(Qt::transparent);

	static auto planes = LiquidPlanes();
	LiquidFillPlanes(planes, from, body, look);
	const auto sourceWidth = planes.width;
	const auto sourceHeight = planes.height;

	// The same numbers as in LiquidBody().
	const auto width = size.width();
	const auto height = size.height();
	const auto rounded = std::min({
		radius,
		double(island.width()) / 2.,
		double(island.height()) / 2. });
	const auto halfWidth = island.width() * ratio / 2.;
	const auto halfHeight = island.height() * ratio / 2.;
	const auto centerX = island.x() * ratio + halfWidth;
	const auto centerY = island.y() * ratio + halfHeight;
	const auto shape = LiquidCornerFor(
		island.width(),
		island.height(),
		rounded);
	const auto corner = shape.box * ratio;
	const auto full = kLiquidBand * line * ratio;
	const auto band = std::min({
		full,
		corner,
		0.6 * std::min(halfWidth, halfHeight) });
	const auto scale = (full > 0.) ? (band / full) : 0.;
	const auto reach = kLiquidShift * line * ratio * look.lens * scale;
	const auto lens = (band >= 1.) && (reach > 0.);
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
	if (fromX >= tillX || fromY >= tillY) {
		return result;
	}
	const auto bevel = kLiquidBevel * std::clamp(look.shine, 0., 2.);
	const auto columns = tillX - fromX;
	const auto rows = tillY - fromY;
	const auto strip = std::min(int(std::ceil(corner)) + 1, (columns + 1) / 2);
	const auto leftTill = std::min(fromX + strip, tillX);
	const auto rightFrom = std::max(tillX - strip, leftTill);
	const auto &form = LiquidFormFor(
		halfWidth,
		halfHeight,
		centerX - fromX,
		centerY - fromY,
		corner,
		shape.power,
		lens ? band : 0.,
		strip,
		columns,
		rows);

	// The rows of the reduced picture that the island needs, stretched
	// along a row of the island: three planes of the levels times 64.
	const auto span = columns;
	const auto extend = reach * (1. + kLiquidDispersion) + 1.;
	const auto rowFirst = int(std::clamp(
		backdrop.oy + (fromY - extend) * backdrop.ky,
		0.,
		sourceHeight - 1.));
	const auto rowLast = std::min(
		int(std::clamp(
			backdrop.oy + (tillY + extend) * backdrop.ky,
			0.,
			sourceHeight - 1.)) + 1,
		sourceHeight - 1);
	const auto wideRows = rowLast - rowFirst + 1;
	static auto tapIndex = std::vector<int>();
	static auto tapWeight = std::vector<int>();
	static auto wide = std::vector<int>();
	static auto between = std::vector<int>();
	tapIndex.resize(size_t(span));
	tapWeight.resize(size_t(span));
	wide.resize(size_t(3) * size_t(wideRows) * size_t(span));
	between.resize(size_t(sourceWidth) + 1);
	for (auto i = 0; i != span; ++i) {
		const auto sx = std::clamp(
			backdrop.ox + (fromX + i) * backdrop.kx,
			0.,
			sourceWidth - 1.);
		const auto index = int(sx);
		tapIndex[size_t(i)] = index;
		tapWeight[size_t(i)] = int((sx - index) * kLiquidPlaneOne + 0.5);
	}
	const std::vector<quint16> *sources[3] = {
		&planes.red,
		&planes.green,
		&planes.blue,
	};
	{
		const auto indexes = tapIndex.data();
		const auto weights = tapWeight.data();
		const auto stretched = between.data();
		auto target = wide.data();
		for (auto plane = 0; plane != 3; ++plane) {
			for (auto r = rowFirst; r <= rowLast; ++r) {
				const auto row = sources[plane]->data()
					+ size_t(r) * size_t(sourceWidth);
				for (auto i = 0; i != sourceWidth; ++i) {
					stretched[i] = row[i];
				}
				stretched[sourceWidth] = stretched[sourceWidth - 1];
				for (auto i = 0; i != span; ++i) {
					const auto index = indexes[i];
					const auto weight = weights[i];
					target[i] = (stretched[index] * (kLiquidPlaneOne - weight)
						+ stretched[index + 1] * weight
						+ (kLiquidPlaneOne / 2)) >> kLiquidPlaneShift;
				}
				target += span;
			}
		}
	}

	const auto alpha = [&](int value) {
		return std::clamp(int(value * look.shine), 0, 255) / 255.;
	};
	const auto glossTop = alpha(look.dark ? 10 : 24);
	const auto glossBottom = alpha(look.dark ? 3 : 10);
	const auto &grain = LiquidGrainTile();
	const auto half = (1 << (kLiquidLevelShift - 1));
	// A pixel near a corner, between four pixels of a plane: the place
	// is in 1/256 of a pixel, the result is the level times 4096.
	const quint16 *datas[3] = {
		planes.red.data(),
		planes.green.data(),
		planes.blue.data(),
	};
	const auto limitX = (sourceWidth - 1) * 256;
	const auto limitY = (sourceHeight - 1) * 256;
	const auto sample = [&](const quint16 *data, int x, int y) {
		x = std::clamp(x, 0, limitX);
		y = std::clamp(y, 0, limitY);
		const auto x0 = (x >> 8);
		const auto y0 = (y >> 8);
		const auto x1 = std::min(x0 + 1, sourceWidth - 1);
		const auto y1 = std::min(y0 + 1, sourceHeight - 1);
		const auto fx = (x & 255);
		const auto fy = (y & 255);
		const auto top = data + size_t(y0) * size_t(sourceWidth);
		const auto bottom = data + size_t(y1) * size_t(sourceWidth);
		const auto upper = top[x0] * (256 - fx) + top[x1] * fx;
		const auto lower = bottom[x0] * (256 - fx) + bottom[x1] * fx;
		return (upper * (256 - fy) + lower * fy + 512) >> 10;
	};
	const auto kx = backdrop.kx * 256.;
	const auto ky = backdrop.ky * 256.;
	const auto ox = backdrop.ox * 256.;
	const auto oy = backdrop.oy * 256.;
	const auto bevelNow = float(bevel * 4096.);
	const double moves[3] = {
		reach * (1. + kLiquidDispersion),
		reach,
		reach * (1. - kLiquidDispersion),
	};
	for (auto y = fromY; y < tillY; ++y) {
		const auto row = reinterpret_cast<quint32*>(result.scanLine(y));
		const auto py = y + 0.5 - centerY;
		const auto depth = halfHeight - std::abs(py);
		const auto above = (py < 0.);
		const auto bent = lens && (depth >= 0.) && (depth < band);
		// How much of the largest shift is here, with its direction.
		auto bend = 0.;
		auto light = 0.;
		if (bent) {
			const auto left = 1. - depth / band;
			bend = (above ? -1. : 1.) * left * left;
			light = left
				* left
				* bevel
				* (kLiquidBevelBase
					+ (above ? 0.65 : kLiquidBevelShade) * 0.9075);
		}
		// The gloss: from the top to 0.55 of the height and a bit of it
		// at the bottom, as the gradient of LiquidBody().
		const auto down = std::clamp(
			((y + 0.5) / ratio - island.y()) / island.height(),
			0.,
			1.);
		const auto shine = (down < 0.55)
			? (glossTop * (1. - down / 0.55))
			: (down > 0.8)
			? (glossBottom * (down - 0.8) / 0.2)
			: 0.;
		const auto gloss = std::clamp(int(shine * 4096. + 0.5), 0, 2048);
		const auto glossAdd = int((qint64(kLiquidLevelMax) * gloss) >> 12);
		const auto noise = grain.data() + size_t((y & 63) * 64);

		// The straight part: between the strips in a row with the lens,
		// the whole row without it.
		const auto begin = bent ? leftTill : fromX;
		const auto end = bent ? rightFrom : tillX;
		if (end > begin) {
			const int *tops[3] = { nullptr, nullptr, nullptr };
			const int *bottoms[3] = { nullptr, nullptr, nullptr };
			int first[3] = { 0, 0, 0 };
			int second[3] = { 0, 0, 0 };
			for (auto plane = 0; plane != 3; ++plane) {
				const auto sy = std::clamp(
					backdrop.oy + (y + bend * moves[plane]) * backdrop.ky,
					double(rowFirst),
					double(rowLast));
				const auto y0 = int(sy);
				const auto y1 = std::min(y0 + 1, rowLast);
				const auto weight = int((sy - y0) * kLiquidPlaneOne + 0.5);
				const auto base = wide.data()
					+ size_t(plane) * size_t(wideRows) * size_t(span);
				tops[plane] = base + size_t(y0 - rowFirst) * size_t(span);
				bottoms[plane] = base + size_t(y1 - rowFirst) * size_t(span);
				// With the gloss: value + (max - value) * gloss.
				first[plane] = ((kLiquidPlaneOne - weight) * (4096 - gloss)
					+ 8) >> 4;
				second[plane] = (weight * (4096 - gloss) + 8) >> 4;
			}
			const auto add = int(light * 4096. + 0.5) + glossAdd + half;
			const auto reds = tops[0];
			const auto redsNext = bottoms[0];
			const auto greens = tops[1];
			const auto greensNext = bottoms[1];
			const auto blues = tops[2];
			const auto bluesNext = bottoms[2];
			const auto redFirst = first[0];
			const auto redSecond = second[0];
			const auto greenFirst = first[1];
			const auto greenSecond = second[1];
			const auto blueFirst = first[2];
			const auto blueSecond = second[2];
			for (auto x = begin; x < end; ++x) {
				const auto i = x - fromX;
				const auto extra = add + noise[x & 63];
				const auto red = std::clamp(
					((reds[i] * redFirst + redsNext[i] * redSecond) >> 8)
						+ extra,
					0,
					kLiquidLevelMax) >> kLiquidLevelShift;
				const auto green = std::clamp(
					((greens[i] * greenFirst
						+ greensNext[i] * greenSecond) >> 8) + extra,
					0,
					kLiquidLevelMax) >> kLiquidLevelShift;
				const auto blue = std::clamp(
					((blues[i] * blueFirst
						+ bluesNext[i] * blueSecond) >> 8) + extra,
					0,
					kLiquidLevelMax) >> kLiquidLevelShift;
				row[x] = 0xFF000000U
					| (quint32(red) << 16)
					| (quint32(green) << 8)
					| quint32(blue);
			}
		}
		// The strips: all their pixels in a row with the lens, only
		// those near the side of the island in a row without it.
		const auto edges = form.edges.data()
			+ size_t(y - fromY) * size_t(2 * strip);
		const auto corners = [&](int startX, int stopX, int skip) {
			for (auto x = startX; x < stopX; ++x) {
				const auto &edge = edges[x - skip];
				const auto plain = (edge.dx == 0.f)
					&& (edge.dy == 0.f)
					&& (edge.light == 0.f);
				if (plain && !bent) {
					continue;
				}
				const auto extra = int(edge.light * bevelNow + 0.5f)
					+ noise[x & 63];
				quint32 values[3] = { 0, 0, 0 };
				for (auto plane = 0; plane != 3; ++plane) {
					auto value = std::clamp(
						sample(
							datas[plane],
							int(ox + (x + edge.dx * moves[plane]) * kx),
							int(oy + (y + edge.dy * moves[plane]) * ky))
							+ extra,
						0,
						kLiquidLevelMax);
					value += int((quint32(kLiquidLevelMax - value)
						* quint32(gloss)) >> 12);
					values[plane] = quint32((value + half)
						>> kLiquidLevelShift);
				}
				row[x] = 0xFF000000U
					| (values[0] << 16)
					| (values[1] << 8)
					| values[2];
			}
		};
		corners(fromX, leftTill, fromX);
		corners(rightFrom, tillX, tillX - 2 * strip);
	}

	// Only the pixels under a painted shape are changed, so the corners
	// are cut by the area around the island, not by the island itself.
	auto p = QPainter(&result);
	p.setRenderHint(QPainter::Antialiasing);
	auto around = QPainterPath();
	around.setFillRule(Qt::OddEvenFill);
	around.addRect(QRectF(0., 0., width / ratio, height / ratio));
	around.addPath(LiquidPath(island, rounded));
	p.setCompositionMode(QPainter::CompositionMode_DestinationOut);
	p.fillPath(around, QColor(0, 0, 0));
	p.end();

	// A large island (a sheet of a window) is rare, its buffers are
	// not kept.
	if (wide.size() > (size_t(1) << 20)) {
		wide = std::vector<int>();
		planes = LiquidPlanes();
	}
	return result;
}

// The shadow around an island and its rim, in a picture of the size of
// the bar: they are the same while the bar is.
[[nodiscard]] inline const QImage &LiquidDecoFor(
		QSize size,
		double ratio,
		QRectF island,
		double radius,
		const LiquidLook &look,
		double line) {
	struct Entry {
		QSize size;
		double ratio = 0.;
		QRectF island;
		double radius = 0.;
		double shine = 0.;
		double line = 0.;
		bool dark = false;
		QImage image;
	};
	constexpr auto kKept = 8;
	static auto entries = std::vector<Entry>();
	for (const auto &entry : entries) {
		if (entry.size == size
			&& entry.ratio == ratio
			&& entry.island == island
			&& entry.radius == radius
			&& entry.shine == look.shine
			&& entry.line == line
			&& entry.dark == look.dark) {
			return entry.image;
		}
	}
	if (int(entries.size()) >= kKept) {
		entries.erase(entries.begin());
	}
	auto entry = Entry();
	entry.size = size;
	entry.ratio = ratio;
	entry.island = island;
	entry.radius = radius;
	entry.shine = look.shine;
	entry.line = line;
	entry.dark = look.dark;
	entry.image = QImage(size, QImage::Format_ARGB32_Premultiplied);
	entry.image.setDevicePixelRatio(ratio);
	entry.image.fill(Qt::transparent);
	{
		auto p = QPainter(&entry.image);
		LiquidShadow(p, island, radius, look.dark, line);
		// The shadow isn't seen through the body of the glass.
		const auto rounded = std::min({
			radius,
			double(island.width()) / 2.,
			double(island.height()) / 2. });
		p.setRenderHint(QPainter::Antialiasing);
		p.setCompositionMode(QPainter::CompositionMode_DestinationOut);
		p.fillPath(LiquidPath(island, rounded), QColor(0, 0, 0));
		p.setCompositionMode(QPainter::CompositionMode_SourceOver);
		LiquidRim(p, island, radius, look, line);
	}
	entries.push_back(std::move(entry));
	return entries.back().image;
}

// A bar as an island over its sharp backdrop: the glass, the shadow
// around it and the rim are painted over the picture of the bar.
inline bool LiquidFastIsland(
		QImage &sharp,
		const LiquidBackdrop &backdrop,
		QRectF island,
		double radius,
		QColor body,
		const LiquidLook &look,
		double line) {
	const auto ratio = double(sharp.devicePixelRatio());
	const auto glass = LiquidFastBody(
		backdrop,
		sharp.size(),
		ratio,
		island,
		radius,
		body,
		look,
		line);
	if (glass.isNull()) {
		return false;
	}
	const auto &deco = LiquidDecoFor(
		sharp.size(),
		ratio,
		island,
		radius,
		look,
		line);
	auto p = QPainter(&sharp);
	p.drawImage(0, 0, glass);
	p.drawImage(0, 0, deco);
	return true;
}

// The time the glass of the bars of a chat took since its list was
// captured the last time, in nanoseconds: a slow glass is made again
// less often than the list is scrolled.
[[nodiscard]] inline qint64 &LiquidSpent() {
	static auto result = qint64(0);
	return result;
}

// A copy of an opaque picture of 32 bits stretched to the size, between
// the pixels. QImage::scaled() does the same several times slower, and
// a frost of a window is stretched on every show of a layer.
[[nodiscard]] inline QImage LiquidStretch(const QImage &image, QSize size) {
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
	auto between = std::vector<quint32>(size_t(sourceWidth) + 1);
	const auto data = between.data();
	const auto taps = indexes.data();
	const auto parts = weights.data();
	for (auto y = 0; y != height; ++y) {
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
			data[i] = mix(top[i], bottom[i], weight) | 0xFF000000U;
		}
		data[sourceWidth] = data[sourceWidth - 1];
		const auto row = reinterpret_cast<quint32*>(result.scanLine(y));
		for (auto x = 0; x != width; ++x) {
			const auto index = taps[x];
			row[x] = mix(data[index], data[index + 1], parts[x]);
		}
	}
	return result;
}

} // namespace Telewhite
