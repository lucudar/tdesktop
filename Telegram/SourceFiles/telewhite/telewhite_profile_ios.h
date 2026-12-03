/*
This file is part of Telewhite, a fork of Telegram Desktop.

For license and copyright information please follow this link:
https://github.com/telegramdesktop/tdesktop/blob/master/LEGAL
*/
#pragma once

#include "telewhite/telewhite_mods.h"
#include "telewhite/telewhite_tweaks.h"
#include "ui/style/style_core_scale.h"
#include "ui/wrap/vertical_layout.h"
#include "ui/qt_object_factory.h"
#include "ui/rp_widget.h"
#include "styles/style_basic.h"

#include <QtGui/QPainter>

#include <algorithm>
#include <cmath>

namespace Telewhite {

// Batch 46, the profile as in Telegram for iOS. The action buttons of
// the header are circles with the text under them, the pills (music,
// balance) go above the buttons, in the cards the label is above the
// value and the rows are divided by thin lines. Everything here works
// only with the glass profile, the pieces are in telewhite_patch_batch46.py.

// At 100% scale. The height is st::infoProfileTopBarActionButtonSize,
// the inset is the left of st::infoProfileLabeledPadding.
inline constexpr auto kIosActionHeight = 52;
inline constexpr auto kIosActionCircle = 36;
inline constexpr auto kIosActionTile = 72;
inline constexpr auto kIosRowInset = 23;
inline constexpr auto kIosDividerOpacity = 0.3;

[[nodiscard]] inline bool IosProfileShown() {
	return GlassProfileShown() && Enabled(Mod::ProfileIos);
}

// The circle of an action button of this size: it takes the top of
// the button, the text goes under it. The diameter is even, so the
// circle and its rim have the same center.
[[nodiscard]] inline QRect IosActionCircle(QSize button) {
	const auto diameter = std::min(
		button.height() * kIosActionCircle / kIosActionHeight,
		button.width()) & ~1;
	return QRect((button.width() - diameter) / 2, 0, diameter, diameter);
}

[[nodiscard]] inline int IosActionTextTop(QSize button) {
	return IosActionCircle(button).height() + style::ConvertScale(1);
}

// The buttons don't spread over a wide header, they stay a group in
// its center.
[[nodiscard]] inline int IosActionsWidth(int count, int spacing) {
	return (count > 0)
		? (count * style::ConvertScale(kIosActionTile)
			+ (count - 1) * spacing)
		: 0;
}

// A row of a card: its last three widgets are the value, the skip and
// the label, the label goes above the value.
inline void IosProfileLabelFirst(not_null<Ui::VerticalLayout*> layout) {
	const auto count = layout->count();
	if (!IosProfileShown() || count < 3) {
		return;
	}
	layout->reorderRows(count - 1, count - 3);
	layout->reorderRows(count - 1, count - 2);
}

// A thin line above a row of a card, hidden while the row is the first
// one shown in its layout.
inline void IosProfileDivider(not_null<Ui::RpWidget*> row) {
	if (!IosProfileShown()) {
		return;
	}
	const auto line = Ui::CreateChild<Ui::RpWidget>(row.get());
	line->setAttribute(Qt::WA_TransparentForMouseEvents);
	line->paintRequest() | rpl::on_next([=] {
		auto color = st::windowSubTextFg->c;
		color.setAlphaF(float(color.alphaF() * kIosDividerOpacity));
		QPainter(line).fillRect(line->rect(), color);
	}, line->lifetime());
	row->geometryValue() | rpl::on_next([=](QRect geometry) {
		const auto inset = style::ConvertScale(kIosRowInset);
		const auto width = geometry.width() - 2 * inset;
		line->setGeometry(
			inset,
			0,
			std::max(width, 1),
			std::max(style::ConvertScale(1), 1));
		line->setVisible((geometry.y() > 0) && (width > 0));
		line->raise();
	}, line->lifetime());
}

// Batch 48, the header while the profile is scrolled. As on iPhone the
// userpic shrinks to the top above the name and fades out, the top edge
// never cuts it, and the name with the status stay in the center.
inline constexpr auto kIosUserpicMinScale = 0.25;
inline constexpr auto kIosUserpicTopMargin = 4;
inline constexpr auto kIosUserpicFadeFrom = 0.2;
inline constexpr auto kIosUserpicFadeTill = 0.6;

// The progress is 1 for the full header and 0 for the collapsed one,
// at 1 the result is the place of the userpic in the full header.
[[nodiscard]] inline QRect IosUserpicGeometry(
		int width,
		int fullSize,
		int fullTop,
		int titleTop,
		int titleTopCollapsed,
		double progress) {
	const auto margin = std::min(
		fullTop,
		style::ConvertScale(kIosUserpicTopMargin));
	const auto gapFull = std::max(titleTop - fullTop - fullSize, 0);
	const auto gapMin = std::min(gapFull, style::ConvertScale(2));
	const auto title = titleTopCollapsed
		+ (titleTop - titleTopCollapsed) * progress;
	const auto bottom = title - (gapMin + (gapFull - gapMin) * progress);
	const auto wanted = fullSize
		* (kIosUserpicMinScale + (1. - kIosUserpicMinScale) * progress);
	const auto size = int(std::floor(std::clamp(
		std::min(wanted, bottom - margin),
		1.,
		double(std::max(fullSize, 1)))));
	const auto top = int(std::lround(bottom)) - size;
	return QRect((width - size) / 2, top, size, size);
}

[[nodiscard]] inline double IosUserpicOpacity(double progress) {
	return std::clamp(
		(progress - kIosUserpicFadeFrom)
			/ (kIosUserpicFadeTill - kIosUserpicFadeFrom),
		0.,
		1.);
}

// The left of the name or of the status of this width: the center of
// the header, off its buttons on the left and on the right.
[[nodiscard]] inline int IosCenteredLeft(
		int width,
		int content,
		int mostLeft,
		int reservedRight,
		double progress) {
	const auto left = int(std::lround(mostLeft * (1. - progress)));
	return std::max(
		std::min((width - content) / 2, width - reservedRight - content),
		left);
}

} // namespace Telewhite
