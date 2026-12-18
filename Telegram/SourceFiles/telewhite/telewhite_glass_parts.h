/*
This file is part of Telewhite, a fork of Telegram Desktop.

For license and copyright information please follow this link:
https://github.com/telegramdesktop/tdesktop/blob/master/LEGAL
*/
#pragma once

#include "telewhite/telewhite_glass.h"
#include "styles/style_widgets.h"

#include <map>
#include <memory>

namespace Telewhite {

// Batch 78: the buttons on a glass bar take a transparent style copy.

struct GlassFlatStyle {
	explicit GlassFlatStyle(const style::FlatButton &st)
	: bg(QColor(0, 0, 0, 0))
	, copy(st) {
		copy.bgColor = bg.color();
		copy.overBgColor = bg.color();
	}

	style::owned_color bg;
	style::FlatButton copy;
};

// Taken when the button is created: the original style while the glass is off.
[[nodiscard]] inline const style::FlatButton &GlassFlat(
		const style::FlatButton &st) {
	if (!GlassUiEnabled()) {
		return st;
	}
	static auto styles = std::map<
		const style::FlatButton*,
		std::unique_ptr<GlassFlatStyle>>();
	auto &entry = styles[&st];
	if (!entry) {
		entry = std::make_unique<GlassFlatStyle>(st);
	}
	return entry->copy;
}

struct GlassMultiSelectStyle {
	explicit GlassMultiSelectStyle(const style::MultiSelect &st)
	: bg(QColor(0, 0, 0, 0))
	, copy(st) {
		copy.bg = bg.color();
	}

	style::owned_color bg;
	style::MultiSelect copy;
};

[[nodiscard]] inline const style::MultiSelect &GlassMultiSelect(
		const style::MultiSelect &st) {
	if (!GlassUiEnabled()) {
		return st;
	}
	static auto styles = std::map<
		const style::MultiSelect*,
		std::unique_ptr<GlassMultiSelectStyle>>();
	auto &entry = styles[&st];
	if (!entry) {
		entry = std::make_unique<GlassMultiSelectStyle>(st);
	}
	return entry->copy;
}

// A status bar of the chat: a glass island or its solid color.
inline void PaintGlassStatusBar(
		QPainter &p,
		not_null<QWidget*> widget,
		QRect clip,
		GlassBackdropCache &cache,
		const style::color &solid) {
	const auto glassy = GlassUiEnabled()
		&& PaintGlassBar(p, widget, widget->rect(), cache, solid->c, false);
	if (!glassy) {
		p.fillRect(clip, solid);
	}
}

inline constexpr auto kGlassPillTint = 0.92;

// The "Connecting..." pill: a glass chip with a soft shadow ring.
inline void PaintGlassPill(QPainter &p, QRect rect, QColor bg) {
	if (rect.isEmpty()) {
		return;
	}
	const auto line = style::ConvertScaleExact(1.);
	const auto radius = rect.height() / 2.;
	const auto shape = QRectF(rect);
	{
		auto hq = PainterHighQualityEnabler(p);
		for (auto i = 2; i != 0; --i) {
			const auto spread = line * i;
			auto ring = QPainterPath();
			ring.setFillRule(Qt::OddEvenFill);
			ring.addRoundedRect(
				shape.marginsAdded(
					QMarginsF(spread, spread * 0.5, spread, spread)),
				radius + spread,
				radius + spread);
			ring.addRoundedRect(shape, radius, radius);
			p.fillPath(ring, QColor(0, 0, 0, 12));
		}
	}
	bg.setAlphaF(float(bg.alphaF() * kGlassPillTint));
	PaintGlassBubble(p, rect, bg, rect.height() / 2);
}

} // namespace Telewhite
