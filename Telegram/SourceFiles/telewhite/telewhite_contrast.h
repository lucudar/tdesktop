#pragma once

#include <QtGui/QColor>
#include <array>
#include <cmath>

namespace Telewhite {

[[nodiscard]] inline double BadgeLuminance(QColor color) {
	static const auto linear = [] {
		auto values = std::array<double, 256>();
		for (auto i = 0; i != 256; ++i) {
			const auto x = i / 255.;
			values[i] = (x <= 0.04045)
				? (x / 12.92)
				: std::pow((x + 0.055) / 1.055, 2.4);
		}
		return values;
	}();
	return 0.2126 * linear[color.red()]
		+ 0.7152 * linear[color.green()]
		+ 0.0722 * linear[color.blue()];
}

[[nodiscard]] inline QColor BadgeInk(QColor ink, QColor fill) {
	const auto paper = BadgeLuminance(fill) + 0.05;
	const auto text = BadgeLuminance(ink) + 0.05;
	if (ink.alpha() == 255 && (paper >= 4.5 * text || text >= 4.5 * paper)) {
		return ink;
	}
	return (paper * paper >= 0.0525) ? QColor(Qt::black) : QColor(Qt::white);
}

} // namespace Telewhite
