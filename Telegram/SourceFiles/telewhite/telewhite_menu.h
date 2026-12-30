/*
This file is part of Telewhite, a fork of Telegram Desktop.

For license and copyright information please follow this link:
https://github.com/telegramdesktop/tdesktop/blob/master/LEGAL
*/
#pragma once

#include "telewhite_surface.h"
#include "styles/style_basic.h"
#include "styles/style_widgets.h"

namespace Telewhite {

// Custom menu actions use the same shape as the generic menu. Keep the
// native two-pass fill for translucent selection colors on solid menus.
template <typename Callback>
inline void PaintMenuItem(
		QPainter &p,
		const QWidget *item,
		int height,
		const style::Menu &st,
		bool selected,
		Callback ripple) {
	const auto bounds = QRect(0, 0, item->width(), height);
	if (GlassMenuItem(item)) {
		PaintSurfaceRow(
			p,
			bounds,
			st::roundRadiusLarge,
			st.itemBgOver->c,
			selected,
			ripple);
	} else {
		if (selected && st.itemBgOver->c.alpha() < 255) {
			p.fillRect(bounds, st.itemBg);
		}
		p.fillRect(bounds, selected ? st.itemBgOver : st.itemBg);
		ripple();
	}
}

} // namespace Telewhite
