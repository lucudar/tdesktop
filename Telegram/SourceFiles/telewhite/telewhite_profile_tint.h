/*
This file is part of Telewhite, a fork of Telegram Desktop.

For license and copyright information please follow this link:
https://github.com/telegramdesktop/tdesktop/blob/master/LEGAL
*/
#pragma once

#include <QtCore/QSize>
#include <QtGui/QColor>
#include <QtGui/QImage>

#include <algorithm>
#include <cmath>

namespace Telewhite {

// Batch 48, the color of a profile over its whole page. A profile with
// a color of its own (a profile color or the backdrop of a collectible
// gift) paints it in the header. The page under the cards goes on with
// it: the color of the header edge in full down to the bottom of the
// header, then it melts into a soft tint that stays till the end of the
// page. The cards get a lighter tint of their own, so their texts keep
// the contrast wherever a card is on the page.
// The pieces are in telewhite_patch_batch48.py.

// How much white is mixed into the color in a light theme and how bright
// the color may be in a dark one.
inline constexpr auto kProfileTintLightPage = 0.5;
inline constexpr auto kProfileTintLightCard = 0.72;
inline constexpr auto kProfileTintDarkPage = 0.2;
inline constexpr auto kProfileTintDarkCard = 0.085;
inline constexpr auto kProfileTintPageOpacity = 0.88;
inline constexpr auto kProfileTintLightCardOpacity = 0.6;

// A wide page keeps a smaller picture, it is only a smooth gradient.
inline constexpr auto kProfileTintFullPixels = 3000000.;
inline constexpr auto kProfileTintReduce = 4.;
inline constexpr auto kProfileTintCardReduce = 16.;

struct ProfileTintImages {
	QImage page;
	QImage card;
};

[[nodiscard]] inline QColor ProfileTintMix(
		QColor from,
		QColor to,
		double ratio) {
	const auto channel = [&](int a, int b) {
		return std::clamp(int(std::lround(a + (b - a) * ratio)), 0, 255);
	};
	return QColor(
		channel(from.red(), to.red()),
		channel(from.green(), to.green()),
		channel(from.blue(), to.blue()));
}

// The same hue, not brighter than the luminance.
[[nodiscard]] inline QColor ProfileTintLimit(QColor color, double luminance) {
	const auto now = (color.red() * 0.299
		+ color.green() * 0.587
		+ color.blue() * 0.114) / 255.;
	if (now <= luminance) {
		return color;
	}
	const auto change = luminance / now;
	return QColor(
		int(color.red() * change),
		int(color.green() * change),
		int(color.blue() * change));
}

// The size is of the page in the widget pixels. The results are painted
// by LiquidAmbientPaint(): the page over the page color, the card
// through the cards.
[[nodiscard]] inline ProfileTintImages ProfileTintAmbient(
		QColor center,
		QColor edge,
		QSize size,
		int headerBottom,
		double ratio,
		bool dark) {
	auto result = ProfileTintImages();
	if (!edge.isValid() || size.isEmpty() || ratio <= 0.) {
		return result;
	}
	const auto base = center.isValid()
		? ProfileTintMix(edge, center, 0.35)
		: edge;
	const auto white = QColor(255, 255, 255);
	const auto pageSoft = dark
		? ProfileTintLimit(base, kProfileTintDarkPage)
		: ProfileTintMix(base, white, kProfileTintLightPage);
	const auto cardSoft = dark
		? ProfileTintLimit(base, kProfileTintDarkCard)
		: ProfileTintMix(base, white, kProfileTintLightCard);
	const auto cardOpacity = dark ? 1. : kProfileTintLightCardOpacity;
	const auto alpha = [](double opacity) {
		return std::clamp(int(std::lround(opacity * 255.)), 0, 255);
	};

	const auto pixels = size.width() * ratio * size.height() * ratio;
	const auto scale = (pixels > kProfileTintFullPixels)
		? (ratio / kProfileTintReduce)
		: ratio;
	const auto width = std::max(int(std::ceil(size.width() * scale)), 1);
	const auto height = std::max(int(std::ceil(size.height() * scale)), 1);
	const auto top = std::clamp(headerBottom, 0, size.height());
	const auto from = top * scale;
	const auto length = scale * std::clamp(
		(size.height() - top) * 0.45,
		120.,
		320.);

	result.page = QImage(width, height, QImage::Format_ARGB32_Premultiplied);
	for (auto y = 0; y != height; ++y) {
		const auto part = std::clamp((y - from) / length, 0., 1.);
		const auto eased = part * part * (3. - 2. * part);
		const auto color = ProfileTintMix(edge, pageSoft, eased);
		const auto pixel = qPremultiply(qRgba(
			color.red(),
			color.green(),
			color.blue(),
			alpha(1. + (kProfileTintPageOpacity - 1.) * eased)));
		const auto row = reinterpret_cast<quint32*>(
			result.page.scanLine(y));
		std::fill(row, row + width, pixel);
	}
	result.page.setDevicePixelRatio(scale);

	// One color, a small picture is enough.
	const auto cardScale = 1. / kProfileTintCardReduce;
	result.card = QImage(
		std::max(int(std::ceil(size.width() * cardScale)), 1),
		std::max(int(std::ceil(size.height() * cardScale)), 1),
		QImage::Format_ARGB32_Premultiplied);
	result.card.fill(qPremultiply(qRgba(
		cardSoft.red(),
		cardSoft.green(),
		cardSoft.blue(),
		alpha(cardOpacity))));
	result.card.setDevicePixelRatio(cardScale);
	return result;
}

} // namespace Telewhite
