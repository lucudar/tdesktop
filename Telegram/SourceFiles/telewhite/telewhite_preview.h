/*
This file is part of Telewhite, a fork of Telegram Desktop.

For license and copyright information please follow this link:
https://github.com/telegramdesktop/tdesktop/blob/master/LEGAL
*/
#pragma once

#include <QtGui/QImage>
#include <QtGui/QPainter>

#include <algorithm>
#include <utility>

namespace Telewhite {

[[nodiscard]] inline QImage SquarePreview(const QImage &source, int side) {
	const auto width = source.width();
	const auto height = source.height();
	const auto shorter = std::min(width, height);
	if (side <= 0
		|| shorter <= 0
		|| std::max(width, height) > 20 * shorter) {
		return {};
	}
	constexpr auto kOversample = 8;
	const auto sample = side * kOversample;
	constexpr auto format = QImage::Format_ARGB32_Premultiplied;
	if (shorter <= sample) {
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
	auto reduced = QImage(sample, sample, format);
	if (reduced.isNull()) {
		return {};
	}
	{
		auto p = QPainter(&reduced);
		p.setCompositionMode(QPainter::CompositionMode_Source);
		p.drawImage(reduced.rect(), source, QRect(
			(width - shorter) / 2,
			(height - shorter) / 2,
			shorter,
			shorter));
	}
	return reduced.scaled(
		side,
		side,
		Qt::IgnoreAspectRatio,
		Qt::SmoothTransformation);
}

} // namespace Telewhite
