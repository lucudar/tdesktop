/*
This file is part of Telewhite, a fork of Telegram Desktop.

For license and copyright information please follow this link:
https://github.com/telegramdesktop/tdesktop/blob/master/LEGAL
*/
#pragma once

#include "telewhite_liquid.h"
#include "telewhite_liquid_fast.h"
#include "telewhite_live.h"
#include "telewhite_surface.h"

#include <QtCore/QCoreApplication>
#include <QtCore/QVariant>
#include <QtGui/QColor>
#include <QtGui/QImage>
#include <QtGui/QLinearGradient>
#include <QtGui/QPainter>
#include <QtGui/QPainterPath>
#include <QtWidgets/QWidget>

#include <algorithm>
#include <cmath>
#include <vector>

namespace Telewhite {

// Batch 53, the sheets. A layer of the window (the main menu, a box,
// the settings) lies over a frosted copy of the window, the main menu
// is a glass sheet cut out of that copy, the emoji panel and a toast
// are made of the same soft material.
//
// Qt only: lib_ui includes this file by a relative path. It can't see
// the mods, so the state is read from the application property that
// SetGlassUiEnabled() keeps, and the frost of a window is passed to
// the main menu in a property of that window.

// At 100% scale: the gap between the main menu and the window, the
// rounding of the menu and of a panel.
inline constexpr auto kNestedRowInset = "telewhiteNestedRowInset";
inline constexpr auto kSheetSkip = 8;
inline constexpr auto kFrameRadius = 24.;

[[nodiscard]] inline double FrameRadius(double unit) {
	const auto chosen = GlassTuningRef().uiRadius;
	return ((chosen > 0) ? chosen : kFrameRadius) * unit;
}
inline constexpr auto kSheetRadius = 23.;
inline constexpr auto kSheetPanelRadius = 18;

// The frost of a window, a QImage, set by its stack of the layers.
inline constexpr auto kSheetFrostProperty = "telewhiteSheetFrost";
// The stack of the layers of a main window is marked by the window.
inline constexpr auto kSheetStackProperty = "telewhiteSheets";
// A glass sheet marks itself and counts itself in the application,
// the rows inside of it paint no background of their own.
inline constexpr auto kSheetWidgetProperty = "telewhiteGlassSheet";
inline constexpr auto kSheetCountProperty = "telewhiteGlassSheets";

[[nodiscard]] inline bool SheetGlassEnabled() {
	const auto app = QCoreApplication::instance();
	return app && app->property("telewhiteGlassMenus").toBool();
}

// A glass sheet is created or destroyed.
inline void GlassSheetCount(int delta) {
	if (const auto app = QCoreApplication::instance()) {
		const auto now = app->property(kSheetCountProperty).toInt();
		app->setProperty(kSheetCountProperty, std::max(now + delta, 0));
	}
}

// Whether the widget lies inside of a glass sheet: its rows paint no
// background of their own. Almost always there are no sheets at all.
[[nodiscard]] inline bool InsideGlassSheet(const QWidget *widget) {
	const auto app = QCoreApplication::instance();
	if (!app || app->property(kSheetCountProperty).toInt() <= 0) {
		return false;
	}
	for (auto parent = widget; parent; parent = parent->parentWidget()) {
		if (parent->property(kSheetWidgetProperty).toBool()) {
			return true;
		}
	}
	return false;
}

// Shared by the library settings button, detailed rows and Telewhite
// navigation. The parent owns the idle background of a glass sheet.
template <typename Background, typename Ripple>
inline void PaintSettingsRow(
		QPainter &p,
		const QWidget *widget,
		double unit,
		QColor ink,
		QColor hover,
		bool selected,
		bool hasRipple,
		Background background,
		Ripple ripple) {
	if (!GlassUiEnabled()) {
		background(selected);
		ripple(nullptr);
		return;
	}
	const auto transparent = InsideSettingsPage(widget) || InsideGlassSheet(widget);
	if (!transparent) {
		background(false);
	}
	if (!selected && !hasRipple) {
		return;
	}
	ink.setAlphaF(0.09f);
	const auto inset = widget->property(kNestedRowInset).toInt();
	const auto row = widget->rect().adjusted(inset, 0, 0, 0);
	PaintSurfaceRow(
		p,
		widget->isRightToLeft() ? row.translated(-inset, 0) : row,
		unit,
		transparent ? ink : hover,
		selected,
		[&] { ripple(transparent ? &ink : nullptr); },
		hasRipple);
}

// A reduced copy of a 32 bit image: a pixel is the average of a 4x4 grid
// of the taps of its block, the copy is blurred after that anyway.
[[nodiscard]] inline QImage SheetShrink(const QImage &image, QSize size) {
	const auto width = size.width();
	const auto height = size.height();
	auto result = QImage(size, QImage::Format_ARGB32_Premultiplied);
	if (image.isNull() || result.isNull() || image.depth() != 32) {
		return QImage();
	}
	const auto bits = result.bits();
	const auto stride = result.bytesPerLine();
	const auto taps = 4;
	const auto kx = double(image.width()) / (width * taps);
	const auto ky = double(image.height()) / (height * taps);
	auto columns = std::vector<int>(size_t(width * taps));
	for (auto i = 0; i != width * taps; ++i) {
		columns[size_t(i)] = std::min(
			int((i + 0.5) * kx),
			image.width() - 1);
	}
	const auto parallel = (qint64(width) * height >= 8000) && (height >= 16);
	LiquidRows(height, parallel, [&](int from, int till) {
		for (auto y = from; y != till; ++y) {
			const quint32 *lines[4] = { nullptr, nullptr, nullptr, nullptr };
			for (auto j = 0; j != taps; ++j) {
				const auto sampleY = std::min(
					int((y * taps + j + 0.5) * ky),
					image.height() - 1);
				lines[j] = reinterpret_cast<const quint32*>(
					image.constScanLine(sampleY));
			}
			const auto row = reinterpret_cast<quint32*>(bits + y * stride);
			for (auto x = 0; x != width; ++x) {
				const auto column = columns.data() + (x * taps);
				auto redBlue = quint32(0);
				auto green = quint32(0);
				for (auto j = 0; j != taps; ++j) {
					for (auto i = 0; i != taps; ++i) {
						const auto value = lines[j][column[i]];
						redBlue += value & 0x00FF00FFU;
						green += value & 0x0000FF00U;
					}
				}
				row[x] = 0xFF000000U
					| ((redBlue >> 4) & 0x00FF00FFU)
					| ((green >> 4) & 0x0000FF00U);
			}
		}
	});
	return result;
}

// The frosted copy of a grab of a window: scaled down, blurred and
// scaled back, of the same size and with the same pixel ratio. The
// larger is the factor, the stronger is the blur: 8 for a window under
// a layer, 4 for a part of a chat under a panel.
[[nodiscard]] inline QImage SheetFrost(const QImage &body, int factor = 8) {
	if (body.width() < 32 || body.height() < 32) {
		return QImage();
	}
	const auto source = (body.format() == QImage::Format_ARGB32_Premultiplied
		|| body.format() == QImage::Format_RGB32)
		? body
		: body.convertToFormat(QImage::Format_ARGB32_Premultiplied);
	const auto ratio = body.devicePixelRatio();
	const auto reduce = std::max(int(std::lround(factor * ratio)), 2);
	auto reduced = SheetShrink(source, QSize(
		std::max(source.width() / reduce, 8),
		std::max(source.height() / reduce, 8)));
	LiquidBoxBlur(reduced, 2, 2);
	auto result = reduced.scaled(
		source.size(),
		Qt::IgnoreAspectRatio,
		Qt::SmoothTransformation);
	if (result.format() != QImage::Format_ARGB32_Premultiplied) {
		result = result.convertToFormat(
			QImage::Format_ARGB32_Premultiplied);
	}
	result.setDevicePixelRatio(ratio);
	return result;
}

// The glass of a sheet over the frosted window. The sheet lies at
// "geometry" in a window of the size "window", both in the logical
// pixels, the frost may be of an older size of the window. Without
// a frost the sheet is solid.
[[nodiscard]] inline QImage SheetGlass(
		const QImage &frost,
		QRect geometry,
		QSize window,
		double ratio,
		double radius,
		QColor body,
		bool dark,
		double line,
		double tint,
		double shine,
		int blurRadius) {
	if (geometry.isEmpty() || ratio <= 0.) {
		return QImage();
	}
	const auto size = QSize(
		int(std::ceil(geometry.width() * ratio)),
		int(std::ceil(geometry.height() * ratio)));
	const auto frosted = !frost.isNull() && !window.isEmpty();
	const auto started = PerfNow();
	auto backdrop = LiquidBackdrop();
	const auto small = frosted
		? QSize((geometry.width() - 1) / 4 + 1, (geometry.height() - 1) / 4 + 1)
		: QSize(1, 1);
	auto &back = backdrop.image;
	back = QImage(small, QImage::Format_ARGB32_Premultiplied);
	if (back.isNull()) {
		return QImage();
	}
	back.fill(QColor(body.red(), body.green(), body.blue()));
	if (frosted) {
		const auto kx = double(frost.width()) / window.width();
		const auto ky = double(frost.height()) / window.height();
		auto p = QPainter(&back);
		p.setRenderHint(QPainter::SmoothPixmapTransform);
		p.drawImage(
			QRectF(back.rect()),
			frost,
			QRectF(
				geometry.x() * kx,
				geometry.y() * ky,
				geometry.width() * kx,
				geometry.height() * ky));
		p.end();
		LiquidBoxBlur(back, std::clamp((blurRadius - 2) / 2, 0, 7), 1);
		if (dark) {
			for (auto y = 0; y != back.height(); ++y) {
				const auto row = reinterpret_cast<QRgb*>(back.scanLine(y));
				for (auto x = 0; x != back.width(); ++x) {
					const auto pixel = row[x];
					const auto level = qGray(pixel);
					if (level > 144) {
						row[x] = qRgb(
							qRed(pixel) * 144 / level,
							qGreen(pixel) * 144 / level,
							qBlue(pixel) * 144 / level);
					}
				}
			}
		}
	}
	backdrop.kx = double(small.width()) / size.width();
	backdrop.ky = double(small.height()) / size.height();
	backdrop.ox = (backdrop.kx - 1.) / 2.;
	backdrop.oy = (backdrop.ky - 1.) / 2.;
	auto look = LiquidLook();
	look.dark = dark;
	look.tint = frosted
		? std::clamp(tint + (dark ? -0.10 : 0.04), dark ? 0.44 : 0.6, 0.96)
		: 1.;
	look.shine = std::clamp(shine, 0., 2.);
	look.saturation = 1.32;
	const auto island = QRectF(QPointF(), QSizeF(geometry.size()));
	auto result = LiquidFastBody(
		backdrop,
		size,
		ratio,
		island,
		radius,
		LiquidBodyColor(body, dark),
		look,
		line);
	if (!result.isNull()) {
		auto p = QPainter(&result);
		if (look.shine > 0.) {
			const auto reach = std::min(island.width(), island.height());
			auto light = QLinearGradient(0., 0., reach * 0.7, reach * 0.55);
			const auto alpha = int((dark ? 18 : 46) * look.shine);
			light.setColorAt(0., QColor(255, 255, 255, alpha));
			light.setColorAt(1., QColor(255, 255, 255, 0));
			p.setCompositionMode(QPainter::CompositionMode_SourceAtop);
			p.fillRect(QRectF(0., 0., island.width(), reach * 1.45), light);
			p.setCompositionMode(QPainter::CompositionMode_SourceOver);
		}
		LiquidRim(p, island, radius, look, line);
	}
	PerfAdd("sheet", PerfNow() - started);
	return result;
}

// A soft panel (the emoji panel): the tint and the gloss over the
// frosted wallpaper that is painted already, the corners are cut and
// the rim is painted last. The painter is of an ARGB32_Premultiplied
// image, the rect is the whole panel.
inline void SheetPanel(
		QPainter &p,
		QRectF rect,
		double radius,
		QColor body,
		LiquidLook look,
		bool frosted,
		double line) {
	if (rect.isEmpty()) {
		return;
	}
	const auto lifted = LiquidBodyColor(body, look.dark);
	const auto opacity = frosted ? std::clamp(look.tint, 0., 1.) : 1.;
	const auto alpha = [&](int value) {
		return std::clamp(int(value * look.shine), 0, 255);
	};
	p.save();
	p.setRenderHint(QPainter::Antialiasing);
	p.fillRect(rect, QColor(
		lifted.red(),
		lifted.green(),
		lifted.blue(),
		std::clamp(int(opacity * 255. + 0.5), 0, 255)));
	auto gloss = QLinearGradient(rect.topLeft(), rect.bottomLeft());
	gloss.setColorAt(0., QColor(255, 255, 255, alpha(look.dark ? 12 : 34)));
	gloss.setColorAt(0.4, QColor(255, 255, 255, 0));
	gloss.setColorAt(1., QColor(255, 255, 255, 0));
	p.fillRect(rect, QBrush(gloss));

	// Only the pixels under a painted shape are changed, so the corners
	// are cut by the area around the panel, not by the panel itself.
	auto around = QPainterPath();
	around.setFillRule(Qt::OddEvenFill);
	around.addRect(rect.adjusted(-1., -1., 1., 1.));
	around.addRoundedRect(rect, radius, radius);
	p.setCompositionMode(QPainter::CompositionMode_DestinationOut);
	p.fillPath(around, QColor(0, 0, 0));
	p.restore();
	LiquidRim(p, rect, radius, look, line);
}

// A toast: a capsule of the lifted color with the rim of the glass.
inline void SheetToast(QPainter &p, QRectF rect, QColor body, double line) {
	if (rect.isEmpty()) {
		return;
	}
	const auto radius = std::min(rect.height() / 2., 22. * line);
	const auto lifted = LiquidBodyColor(body, true);
	auto look = LiquidLook();
	look.dark = true;
	p.save();
	p.setRenderHint(QPainter::Antialiasing);
	p.setPen(Qt::NoPen);
	p.setBrush(QColor(
		lifted.red(),
		lifted.green(),
		lifted.blue(),
		body.alpha()));
	p.drawRoundedRect(rect, radius, radius);
	p.restore();
	LiquidRim(p, rect, radius, look, line);
}

// A row of a glass sheet under the cursor: a rounded capsule.
[[nodiscard]] inline QPainterPath SheetRowCapsule(QRectF row, double line) {
	auto result = QPainterPath();
	result.addRoundedRect(
		row.adjusted(8. * line, line, -8. * line, -line),
		10. * line,
		10. * line);
	return result;
}

} // namespace Telewhite
