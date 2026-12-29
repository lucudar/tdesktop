/*
This file is part of Telewhite, a fork of Telegram Desktop.

For license and copyright information please follow this link:
https://github.com/telegramdesktop/tdesktop/blob/master/LEGAL
*/
#pragma once

#include <QtGui/QImage>
#include <QtGui/QPainter>

#include <algorithm>
#include <array>
#include <random>
#include <utility>
#include <vector>

namespace Telewhite {

[[nodiscard]] inline QImage SquarePreview(const QImage &source, int side) {
	const auto width = source.width();
	const auto height = source.height();
	const auto shorter = std::min(width, height);
	if (side <= 0
		|| shorter <= 0
		|| std::max(width, height) > 20LL * shorter) {
		return {};
	}
	constexpr auto kMaxGrid = 16;
	const auto grid = (side <= 16) ? kMaxGrid : 8;
	const auto input = source.format();
	const auto fastScale = (input == QImage::Format_RGB32)
		|| (input == QImage::Format_ARGB32_Premultiplied);
	const auto limit = fastScale ? 1280 * 1024 : 512 * 512;
	constexpr auto format = QImage::Format_ARGB32_Premultiplied;
	if (side >= shorter / grid || qint64(width) * height <= limit) {
		auto scaled = source.scaled(
			QSize(side, side),
			Qt::KeepAspectRatioByExpanding,
			Qt::SmoothTransformation);
		if (scaled.width() != side || scaled.height() != side) {
			scaled = scaled.copy(
				(scaled.width() - side) / 2,
				(scaled.height() - side) / 2,
				side,
				side);
		}
		return std::move(scaled).convertToFormat(format);
	}
	// The fallback can be the full photo. Sample only its central square
	// before filtering, without allocating a converted full-size image.
	const auto sample = side * grid;
	const auto packed = fastScale || (input == QImage::Format_ARGB32);
	const auto ox = (width - shorter) / 2;
	const auto oy = (height - shorter) / 2;
	auto reduced = QImage(sample, sample, packed ? input : format);
	if (reduced.isNull()) {
		return {};
	}
	if (packed) {
		// Distribute samples across rows and columns of each pixel footprint.
		// Jitter the positions to avoid aligning with stripes in the photo.
		const auto total = sample * grid;
		auto positions = std::vector<int>(total);
		auto random = std::minstd_rand(1);
		const auto shift = [&] { return int(random() >> 23); };
		for (auto i = 0; i != total; ++i) {
			const auto position = 256LL * i + shift();
			positions[i] = int((position * shorter) / (256LL * total));
		}
		auto offsets = std::vector<int>(sample);
		for (auto &value : offsets) {
			value = shift();
		}
		auto rows = std::array<const QRgb*, kMaxGrid>();
		const auto mask = grid - 1;
		for (auto y = 0; y != sample; ++y) {
			const auto offset = shift();
			for (auto i = 0; i != grid; ++i) {
				const auto sy = positions[y * grid + ((i + offset) & mask)];
				rows[i] = reinterpret_cast<const QRgb*>(
					source.constScanLine(oy + sy)) + ox;
			}
			const auto dst = reinterpret_cast<QRgb*>(reduced.scanLine(y));
			for (auto x = 0; x != sample; ++x) {
				const auto dx = (y + offsets[x]) & mask;
				const auto sx = positions[x * grid + dx];
				dst[x] = rows[x & mask][sx];
			}
		}
	} else {
		auto p = QPainter(&reduced);
		p.setRenderHint(QPainter::SmoothPixmapTransform);
		p.setCompositionMode(QPainter::CompositionMode_Source);
		p.drawImage(reduced.rect(), source, QRect(ox, oy, shorter, shorter));
	}
	return reduced.scaled(
		side,
		side,
		Qt::IgnoreAspectRatio,
		Qt::SmoothTransformation
	).convertToFormat(format);
}

} // namespace Telewhite
