/*
This file is part of Telewhite, a fork of Telegram Desktop.

For license and copyright information please follow this link:
https://github.com/telegramdesktop/tdesktop/blob/master/LEGAL
*/
#pragma once

#include "telewhite_liquid.h"

#include <QtCore/QCoreApplication>
#include <QtCore/QVariant>
#include <QtGui/QPixmap>
#include <QtWidgets/QWidget>

namespace Telewhite {

// Tints of the glass: over the frosted wallpaper and over the messages.
inline constexpr auto kGlassBarTint = 0.72;
inline constexpr auto kGlassCircleTint = 0.9;

// The "Glass interface" mod for the widgets that can't see the mods.
[[nodiscard]] inline bool &GlassUiFlag() {
	static auto result = false;
	return result;
}

[[nodiscard]] inline bool GlassUiEnabled() {
	return GlassUiFlag();
}

inline void SetGlassUiEnabled(bool enabled) {
	GlassUiFlag() = enabled;
	// The menus of lib_ui can't see us, they read the application property,
	// see the "glass-menus" feature in Telegram/build/telewhite_patch.py.
	if (const auto app = QCoreApplication::instance()) {
		app->setProperty("telewhiteGlassMenus", enabled);
	}
}

// The two cached pages of an Info layer share one moving edge. Alpha
// blending two pages would show the previous page through the new text.
// Keep the top corners in layer coordinates while the content moves.
inline void PaintSheetSlide(
		QPainter &p,
		const QPixmap &left,
		const QPixmap &right,
		int topSkip,
		bool customHeader,
		double progress) {
	const auto width = left.deviceIndependentSize().toSize().width();
	const auto height = std::max(
		left.deviceIndependentSize().toSize().height(),
		right.deviceIndependentSize().toSize().height());
	const auto t = std::clamp(progress, 0., 1.);
	const auto edge = qRound(width * (1. - t * t * (3. - 2. * t)));
	p.save();
	if (customHeader && topSkip > 0) {
		auto clip = QPainterPath();
		clip.addRoundedRect(QRectF(0, 0, width, height + topSkip), topSkip, topSkip);
		p.setClipPath(clip, Qt::IntersectClip);
	} else {
		p.setClipRect(0, topSkip, width, height - topSkip, Qt::IntersectClip);
	}
	if (edge > 0) {
		p.drawPixmap(edge - width, 0, left);
	}
	if (edge < width) {
		p.drawPixmap(edge, 0, right);
	}
	p.restore();
}

// The design studio values, set by Telewhite::ApplyDesign().
struct GlassTuning {
	double tint = kGlassBarTint;
	double shine = 1.;
	int blurRadius = 6;
	int uiRadius = 0;
	quint64 revision = 0;
};

[[nodiscard]] inline GlassTuning &GlassTuningRef() {
	static auto result = GlassTuning();
	return result;
}

[[nodiscard]] inline int GlassShineAlpha(int alpha) {
	return std::clamp(int(alpha * GlassTuningRef().shine), 0, 255);
}

// For controls above an existing frost, or above an opaque list that has
// no wallpaper. Do not grab the screen or blur the list during a scroll.
// Use the same continuous path for the material, hover and click feedback.
enum class SurfaceKind {
	Bar,
	Section,
	Row,
	Panel,
	Hint,
};

class GlassSurface final {
public:
	// The unit is st::roundRadiusLarge from the scaled basic style.
	GlassSurface(QRectF bounds, double unit, SurfaceKind kind)
	: _kind(kind)
	, _line(unit / 6.) {
		if (unit <= 0. || bounds.isEmpty()) {
			return;
		}
		const auto panel = (kind == SurfaceKind::Panel);
		const auto hint = (kind == SurfaceKind::Hint);
		const auto bar = (kind == SurfaceKind::Bar);
		const auto x = (panel || hint) ? 0. : unit;
		const auto y = (panel || hint) ? 0. : bar ? unit / 2. : _line;
		_bounds = bounds.adjusted(x, y, -x, -y);
		if (_bounds.width() <= 2. * _line || _bounds.height() <= 2. * _line) {
			return;
		}
		const auto custom = GlassTuningRef().uiRadius;
		_radius = std::min({
			_bounds.height() / 2.,
			_bounds.width() / 2.,
			custom > 0 ? custom * _line : unit * (hint ? 2. : panel ? 3.5 : 3.),
		});
		_path = LiquidPath(_bounds, _radius);
	}

	[[nodiscard]] bool empty() const {
		return _path.isEmpty();
	}

	[[nodiscard]] const QPainterPath &path() const {
		return _path;
	}

	void paint(QPainter &p, QColor color, bool over = false) const {
		if (empty()) {
			return;
		}
		const auto &tuning = GlassTuningRef();
		const auto dark = (color.lightnessF() < 0.5);
		const auto row = (_kind == SurfaceKind::Row);
		const auto section = (_kind == SurfaceKind::Section);
		const auto hint = (_kind == SurfaceKind::Hint);
		const auto opacity = hint
			? std::max(tuning.tint, 0.94)
			: (_kind == SurfaceKind::Panel)
			? std::max(tuning.tint, 0.88)
			: row
			? std::clamp(tuning.tint, 0.60, 0.90)
			: std::clamp(tuning.tint, 0.42, 0.95);
		if (color.alpha() == 0) {
			return;
		}
		color.setAlphaF(float(color.alphaF() * opacity));
		p.save();
		p.setRenderHint(QPainter::Antialiasing);
		p.fillPath(_path, color);
		// A row can use translucent foreground ink (white on dark).
		// Its lightness tells us nothing about the underlying sheet.
		// Keep the glint inside the shape and independent of that ink.
		const auto shine = std::clamp(tuning.shine, 0., 1.25);
		if (row) {
			if (shine > 0. && over) {
				auto glint = QLinearGradient(_bounds.topLeft(), _bounds.bottomRight());
				glint.setColorAt(0., QColor(255, 255, 255, int(6 * shine)));
				glint.setColorAt(0.55, QColor(255, 255, 255, 0));
				glint.setColorAt(1., QColor(255, 255, 255, int(3 * shine)));
				p.fillPath(_path, glint);
			}
			p.restore();
			return;
		}
		const auto depth = shine * (section ? 0.55 : 1.);
		const auto lift = [&](int alpha) {
			return QColor(255, 255, 255, int(depth * alpha));
		};
		const auto shade = [&](int alpha) {
			return QColor(12, 24, 42, int(depth * alpha));
		};
		if (tuning.shine > 0.) {
			auto light = QLinearGradient(_bounds.topLeft(), _bounds.bottomLeft());
			light.setColorAt(0., lift(dark ? 14 : 32));
			light.setColorAt(0.38, dark ? lift(6) : shade(6));
			light.setColorAt(0.83, dark ? lift(3) : shade(9));
			light.setColorAt(1., dark ? lift(7) : shade(4));
			p.fillPath(_path, light);
			auto look = LiquidLook();
			look.dark = dark;
			look.shine = shine * (section ? 0.34 : 0.55);
			LiquidRim(p, _bounds, _radius, look, _line);
		}
		p.restore();
	}

	template <typename Callback>
	void clipped(QPainter &p, Callback paint) const {
		if (!empty()) {
			p.save();
			p.setRenderHint(QPainter::Antialiasing);
			p.setClipPath(_path, Qt::IntersectClip);
			paint();
			p.restore();
		}
	}

private:
	SurfaceKind _kind;
	double _line = 0.;
	double _radius = 0.;
	QRectF _bounds;
	QPainterPath _path;

};

inline constexpr auto kSettingsPage = "telewhiteSettingsPage";

[[nodiscard]] inline bool InsideSettingsPage(const QWidget *widget) {
	if (!GlassUiEnabled()) {
		return false;
	}
	for (auto parent = widget; parent; parent = parent->parentWidget()) {
		if (parent->property(kSettingsPage).toBool()
			|| parent->property("telewhiteProfileCard").isValid()) {
			return true;
		} else if (parent->isWindow()) {
			break;
		}
	}
	return false;
}

// Transparent popup items must only be used when the popup actually
// acquired a backdrop. Other menus keep their own opaque fallback.
[[nodiscard]] inline bool GlassMenuItem(const QWidget *item) {
	return GlassUiEnabled()
		&& item
		&& item->window()->property("telewhiteGlassBackdrop").isValid();
}

template <typename Callback>
inline void PaintSurfaceRow(
		QPainter &p,
		QRect bounds,
		double unit,
		QColor color,
		bool selected,
		Callback ripple,
		bool hasRipple = true) {
	if (!selected && !hasRipple) {
		return;
	}
	const auto surface = GlassSurface(bounds, unit, SurfaceKind::Row);
	if (selected) {
		surface.paint(p, color, true);
	}
	if (hasRipple) {
		surface.clipped(p, ripple);
	}
}

inline void PaintSectionSurface(
		QPainter &p,
		QRect bounds,
		double unit,
		const QBrush &base,
		QColor color) {
	if (!GlassUiEnabled()) {
		p.fillRect(bounds, color);
		return;
	}
	p.fillRect(bounds, base);
	GlassSurface(bounds, unit, SurfaceKind::Section).paint(p, color);
}

} // namespace Telewhite
