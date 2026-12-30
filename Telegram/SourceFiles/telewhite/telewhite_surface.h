/*
This file is part of Telewhite, a fork of Telegram Desktop.

For license and copyright information please follow this link:
https://github.com/telegramdesktop/tdesktop/blob/master/LEGAL
*/
#pragma once

#include "telewhite_liquid.h"

#include <QtCore/QCoreApplication>
#include <QtCore/QVariant>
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
		const auto quiet = row || section;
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
		// In light themes the face needs a little shade to stay visible
		// against white. Leave the hue of destructive actions intact.
		const auto depth = over ? 1.5 : quiet ? 0.66 : 1.;
		const auto lift = [&](int alpha) {
			return QColor(255, 255, 255, GlassShineAlpha(int(depth * alpha)));
		};
		const auto shade = [&](int alpha) {
			return QColor(12, 24, 42, GlassShineAlpha(int(depth * alpha)));
		};
		if (tuning.shine > 0.) {
			auto light = QLinearGradient(_bounds.topLeft(), _bounds.bottomLeft());
			light.setColorAt(0., lift(dark ? 28 : 104));
			light.setColorAt(0.38, dark ? lift(9) : shade(9));
			light.setColorAt(0.83, dark ? lift(4) : shade(14));
			light.setColorAt(1., dark ? lift(12) : shade(5));
			p.fillPath(_path, light);
			auto look = LiquidLook();
			look.dark = dark;
			look.shine = tuning.shine * (quiet ? 0.65 : 1.);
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
		if (parent->property(kSettingsPage).toBool()) {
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
		Callback ripple) {
	const auto surface = GlassSurface(bounds, unit, SurfaceKind::Row);
	if (selected) {
		surface.paint(p, color, true);
	}
	surface.clipped(p, ripple);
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
