'''
This file is part of Telewhite, a fork of Telegram Desktop.

For license and copyright information please follow this link:
https://github.com/telegramdesktop/tdesktop/blob/master/LEGAL

Batch 52, the soft glass, the first half of the full glass. The material
is softer: a weaker lens, a thin rim lit from the top left without the
bright glints in the corners, a wider and lighter shadow, less gloss.
The round buttons and the date chips follow it. The menus get a larger
rounding, a lifted body, a thin rim and a rounded highlight of an item.
In the chats list the active folder is a pill inside a capsule and the
main menu button is a round glass button. One toggle turns on the whole
glass: the capsules of the chats list and the glass profile follow it.
See telewhite_patch.py for the format and docs/TELEWHITE_BATCH_52.md.
'''
import os
import sys

import telewhite_patch
import telewhite_patch_batch51
from telewhite_patch_batch48 import _edit, _place

LIQUID = 'Telegram/SourceFiles/telewhite/telewhite_liquid.h'
GLASS = 'Telegram/SourceFiles/telewhite/telewhite_glass.h'
MODS = 'Telegram/SourceFiles/telewhite/telewhite_mods.cpp'
SETTINGS = 'Telegram/SourceFiles/telewhite/telewhite_settings.cpp'
POPUP_MENU = 'Telegram/lib_ui/ui/widgets/popup_menu.cpp'
MENU_ACTION = 'Telegram/lib_ui/ui/widgets/menu/menu_action.cpp'
TABS = 'Telegram/SourceFiles/ui/widgets/chat_filters_tabs_slider.cpp'
DIALOGS = 'Telegram/SourceFiles/dialogs/dialogs_widget.cpp'

SOFT = []
MENUS = []
FOLDERS = []
TOGGLE = []

# The material: a weaker lens and a softer bevel.
_place(
    SOFT,
    LIQUID,
    r'''inline constexpr auto kLiquidShift = 20.;
inline constexpr auto kLiquidDispersion = 0.14;
inline constexpr auto kLiquidClearShift = 7.;
inline constexpr auto kLiquidBevel = 13.;''',
    r'''// Batch 52, the soft glass: the lens is weaker, the rim is a thin line
// lit from the top left without the bright glints in the corners, the
// shadow is wider and lighter, the gloss is less than a half of the old.
inline constexpr auto kLiquidShift = 9.;
inline constexpr auto kLiquidDispersion = 0.08;
inline constexpr auto kLiquidClearShift = 4.;
inline constexpr auto kLiquidBevel = 7.;
// The dark side of the bevel is this share of the light one.
inline constexpr auto kLiquidBevelShade = 0.35;''')
_place(
    SOFT,
    LIQUID,
    r'''					light = -(edge.nx * 0.5 + edge.ny * 0.86) * bend * bevel;''',
    r'''					const auto lit = -(edge.nx * 0.42 + edge.ny * 0.9075);
					light = lit
						* bend
						* bevel
						* ((lit > 0.) ? 1. : kLiquidBevelShade);''')
_place(
    SOFT,
    LIQUID,
    r'''	gloss.setColorAt(0., QColor(255, 255, 255, alpha(look.dark ? 26 : 96)));
	gloss.setColorAt(0.5, QColor(255, 255, 255, 0));
	gloss.setColorAt(0.8, QColor(255, 255, 255, 0));
	gloss.setColorAt(1., QColor(255, 255, 255, alpha(look.dark ? 10 : 40)));''',
    r'''	gloss.setColorAt(0., QColor(255, 255, 255, alpha(look.dark ? 12 : 34)));
	gloss.setColorAt(0.55, QColor(255, 255, 255, 0));
	gloss.setColorAt(0.8, QColor(255, 255, 255, 0));
	gloss.setColorAt(1., QColor(255, 255, 255, alpha(look.dark ? 4 : 14)));''')

# The shadow: many light layers, it fades out without a step.
_place(
    SOFT,
    LIQUID,
    r'''	const double grows[] = { 1.5, 3., 5., 8. };
	const int alphas[] = { 34, 24, 16, 8 };
	p.save();
	p.setRenderHint(QPainter::Antialiasing);
	p.setPen(Qt::NoPen);
	for (auto i = 0; i != 4; ++i) {
		const auto grow = grows[i] * line;
		p.setBrush(QColor(0, 0, 0, dark ? alphas[i] : (alphas[i] / 2)));
		p.drawRoundedRect(
			island.adjusted(-grow, -grow * 0.4, grow, grow * 1.4),''',
    r'''	const double grows[] = { 1., 2., 3.5, 5.5, 8.5 };
	const int alphas[] = { 10, 9, 7, 6, 4 };
	p.save();
	p.setRenderHint(QPainter::Antialiasing);
	p.setPen(Qt::NoPen);
	for (auto i = 0; i != 5; ++i) {
		const auto grow = grows[i] * line;
		p.setBrush(QColor(0, 0, 0, dark ? alphas[i] : (alphas[i] / 2)));
		p.drawRoundedRect(
			island.adjusted(-grow, -grow * 0.5, grow, grow * 1.3),''')

# The rim: no glints in the corners, a little more light on the left.
_place(
    SOFT,
    LIQUID,
    r'''		p.setPen(QPen(QColor(0, 0, 0, 22), line));''',
    r'''		p.setPen(QPen(QColor(0, 0, 0, 16), line));''')
_place(
    SOFT,
    LIQUID,
    r'''	base.setColorAt(0., white(look.dark ? 0.2 : 0.75));
	base.setColorAt(0.55, white(look.dark ? 0.06 : 0.3));
	base.setColorAt(1., white(look.dark ? 0.1 : 0.45));
	p.setPen(QPen(QBrush(base), line));
	p.drawRoundedRect(shape, inner, inner);

	const auto reach = std::clamp(
		double(island.height()) * 1.4,
		18. * line,
		72. * line);
	const auto glint = [&](QPointF center) {
		auto gradient = QRadialGradient(center, reach);
		gradient.setColorAt(0., white(look.dark ? 0.6 : 0.9));
		gradient.setColorAt(1., QColor(255, 255, 255, 0));
		p.setPen(QPen(QBrush(gradient), line));
		p.drawRoundedRect(shape, inner, inner);
	};
	glint(shape.topLeft() + QPointF(rounded * 0.3, 0.));
	glint(shape.bottomRight() - QPointF(rounded * 0.3, 0.));
	p.restore();''',
    r'''	base.setColorAt(0., white(look.dark ? 0.2 : 0.7));
	base.setColorAt(0.5, white(look.dark ? 0.07 : 0.28));
	base.setColorAt(1., white(look.dark ? 0.11 : 0.4));
	p.setPen(QPen(QBrush(base), line));
	p.drawRoundedRect(shape, inner, inner);

	const auto reach = std::clamp(
		double(island.width()) * 0.35,
		18. * line,
		160. * line);
	auto side = QLinearGradient(
		shape.topLeft(),
		shape.topLeft() + QPointF(reach, 0.));
	side.setColorAt(0., white(look.dark ? 0.07 : 0.16));
	side.setColorAt(1., QColor(255, 255, 255, 0));
	p.setPen(QPen(QBrush(side), line));
	p.drawRoundedRect(shape, inner, inner);
	p.restore();''')

# The round buttons: a wider and lighter shadow, less shine, a thin rim.
_place(
    SOFT,
    GLASS,
    r'''	const auto outer = inner + line * 3.;
	const auto shadowColor = QColor(0, 0, 0, dark ? 72 : 44);''',
    r'''	const auto outer = inner + line * 5.;
	const auto shadowColor = QColor(0, 0, 0, dark ? 40 : 24);''')
_place(
    SOFT,
    GLASS,
    r'''QColor(255, 255, 255, GlassShineAlpha(dark ? 44 : 110)));''',
    r'''QColor(255, 255, 255, GlassShineAlpha(dark ? 18 : 56)));''')
_place(
    SOFT,
    GLASS,
    r'''		dark ? QColor(255, 255, 255, 36) : QColor(0, 0, 0, 24),''',
    r'''		dark ? QColor(255, 255, 255, 24) : QColor(0, 0, 0, 14),''')

# The date chips and the capsules made of them.
_place(
    SOFT,
    GLASS,
    r'''shine.setColorAt(0., QColor(255, 255, 255, GlassShineAlpha(36)));''',
    r'''shine.setColorAt(0., QColor(255, 255, 255, GlassShineAlpha(20)));''')
_place(
    SOFT,
    GLASS,
    r'''	p.setPen(QPen(QColor(255, 255, 255, 51), line));''',
    r'''	p.setPen(QPen(QColor(255, 255, 255, 26), line));''')

# The menus: the rounding of the glass, a lifted body, a thin rim.
_place(
    MENUS,
    POPUP_MENU,
    r'''constexpr auto kTelewhiteGlassTint = 0.8;''',
    r'''constexpr auto kTelewhiteGlassTint = 0.74;''')
_place(
    MENUS,
    POPUP_MENU,
    r'''		copy.menu.itemBgOver = itemBgOver.color();''',
    r'''		copy.menu.itemBgOver = itemBgOver.color();
		copy.radius = std::max(copy.radius, st::roundRadiusLarge * 7 / 3);''')
_place(
    MENUS,
    POPUP_MENU,
    r'''	const auto dark = (tint.lightnessF() < 0.5);
	p.save();''',
    r'''	const auto dark = (tint.lightnessF() < 0.5);
	if (dark) {
		tint = QColor(
			tint.red() + (255 - tint.red()) / 10,
			tint.green() + (255 - tint.green()) / 10,
			tint.blue() + (255 - tint.blue()) / 10,
			tint.alpha());
	}
	p.save();''')
_place(
    MENUS,
    POPUP_MENU,
    r'''	sheen.setColorAt(0., QColor(255, 255, 255, dark ? 16 : 36));''',
    r'''	sheen.setColorAt(0., QColor(255, 255, 255, dark ? 10 : 26));''')
_place(
    MENUS,
    POPUP_MENU,
    r'''	p.fillRect(inner, QBrush(sheen));
	p.restore();''',
    r'''	p.fillRect(inner, QBrush(sheen));
	const auto line = float64(st::lineWidth);
	const auto half = line / 2.;
	const auto rimRadius = std::max(float64(st.radius) - half, 0.);
	auto rim = QLinearGradient(
		QPointF(inner.left(), inner.top()),
		QPointF(inner.left(), inner.top() + inner.height()));
	rim.setColorAt(0., QColor(255, 255, 255, dark ? 46 : 150));
	rim.setColorAt(0.5, QColor(255, 255, 255, dark ? 16 : 60));
	rim.setColorAt(1., QColor(255, 255, 255, dark ? 24 : 90));
	p.setRenderHint(QPainter::Antialiasing);
	p.setBrush(Qt::NoBrush);
	p.setPen(QPen(QBrush(rim), line));
	p.drawRoundedRect(
		QRectF(inner).marginsRemoved(QMarginsF(half, half, half, half)),
		rimRadius,
		rimRadius);
	p.restore();''')

# An item under the mouse is a rounded capsule inside the menu.
_place(
    MENUS,
    MENU_ACTION,
    r'''		if (selected) {
			p.fillRect(
				QRect(0, 0, width(), _height),
				TelewhiteGlassOver(_st.itemBgOver->c));
		}''',
    r'''		if (selected) {
			const auto skip = st::roundRadiusLarge * 5 / 6;
			const auto radius = float64(st::roundRadiusLarge * 5 / 3);
			p.save();
			p.setRenderHint(QPainter::Antialiasing);
			p.setPen(Qt::NoPen);
			p.setBrush(TelewhiteGlassOver(_st.itemBgOver->c));
			p.drawRoundedRect(
				QRectF(skip, 0, width() - 2 * skip, _height),
				radius,
				radius);
			p.restore();
		}''')

# The folders over the chats list: the active one is a pill.
_place(
    FOLDERS,
    TABS,
    r'''#include "ui/widgets/chat_filters_tabs_slider.h"''',
    r'''#include "ui/widgets/chat_filters_tabs_slider.h"

#include "telewhite/telewhite_glass.h"''')
_place(
    FOLDERS,
    TABS,
    r'''			p.setPen(anim::pen(_st.labelFg, _st.labelFgActive, active));''',
    r'''			const auto telewhitePill = Telewhite::GlassUiEnabled()
				&& _st.barSnapToLabel
				&& (active > 0.);
			p.setPen(telewhitePill
				? st::activeButtonFg->p
				: anim::pen(_st.labelFg, _st.labelFgActive, active));''')
_place(
    FOLDERS,
    TABS,
    r'''					anim::color(_st.labelFg, _st.labelFgActive, active));''',
    r'''					(telewhitePill
						? st::activeButtonFg->c
						: anim::color(
							_st.labelFg,
							_st.labelFgActive,
							active)));''')
_place(
    FOLDERS,
    TABS,
    r'''	enumerateSections(drawSection);
	if (raisedIndex >= 0) {''',
    r'''	if (Telewhite::GlassUiEnabled()
		&& _st.barSnapToLabel
		&& (range.width > 0)) {
		const auto telewhiteShift = ((activeIndex >= 0)
			&& (activeIndex < int(_sections.size())))
			? _sections[activeIndex].horizontalShift
			: 0;
		const auto telewhiteSkip = _st.strictSkip / 2;
		const auto telewhiteAdd = 3 * st::lineWidth;
		const auto telewhiteHeight = _st.labelStyle.font->height
			+ 2 * telewhiteAdd;
		const auto telewhiteRect = myrtlrect(
			range.left - telewhiteSkip,
			_st.labelTop - telewhiteAdd,
			range.width + 2 * telewhiteSkip,
			telewhiteHeight).translated(telewhiteShift, 0);
		auto telewhiteHq = PainterHighQualityEnabler(p);
		p.setPen(Qt::NoPen);
		p.setBrush(st::activeButtonBg);
		p.drawRoundedRect(
			QRectF(telewhiteRect),
			telewhiteHeight / 2.,
			telewhiteHeight / 2.);
	}
	enumerateSections(drawSection);
	if (raisedIndex >= 0) {''')
_place(
    FOLDERS,
    TABS,
    r'''	if (_st.barSnapToLabel) {
		const auto drawRect = [&](QRect rect, bool active) {''',
    r'''	if (_st.barSnapToLabel && !Telewhite::GlassUiEnabled()) {
		const auto drawRect = [&](QRect rect, bool active) {''')

# The folders lie in a capsule, the line under them is hidden.
_place(
    FOLDERS,
    DIALOGS,
    r'''#include "dialogs/dialogs_widget.h"''',
    r'''#include "dialogs/dialogs_widget.h"

#include "telewhite/telewhite_glass.h"''')
_place(
    FOLDERS,
    DIALOGS,
    r'''		shadow->show();
		inner->sizeValue() | rpl::on_next([=, this](const QSize &s) {''',
    r'''		shadow->setVisible(!Telewhite::GlassUiEnabled());
		raw->paintRequest() | rpl::on_next([=] {
			if (!Telewhite::GlassUiEnabled()) {
				return;
			}
			auto p = QPainter(raw);
			const auto side = st::dialogsFilterPadding.x()
				- 2 * st::lineWidth;
			const auto capsule = raw->rect().marginsRemoved(
				QMargins(side, st::lineWidth, side, 2 * st::lineWidth));
			const auto dark = (st::dialogsBg->c.lightnessF() < 0.5);
			Telewhite::PaintGlassBubble(
				p,
				capsule,
				dark ? QColor(255, 255, 255, 15) : QColor(0, 0, 0, 10),
				capsule.height());
		}, raw->lifetime());
		inner->sizeValue() | rpl::on_next([=, this](const QSize &s) {''')

# The main menu button is a round glass button.
_place(
    FOLDERS,
    DIALOGS,
    r'''	_mainMenu.under->stackUnder(_mainMenu.toggle);''',
    r'''	_mainMenu.under->stackUnder(_mainMenu.toggle);
	_searchControls->paintRequest() | rpl::on_next([=] {
		if (!Telewhite::GlassUiEnabled() || _mainMenu.toggle->isHidden()) {
			return;
		}
		auto p = QPainter(_searchControls.data());
		const auto size = st::dialogsFilter.heightMin + st::lineWidth;
		const auto toggle = _mainMenu.toggle->geometry();
		const auto bg = st::dialogsBg->c;
		const auto dark = (bg.lightnessF() < 0.5);
		const auto to = dark ? 255 : 0;
		const auto share = dark ? 10 : 4;
		Telewhite::PaintGlassCircle(
			p,
			QRect(
				toggle.x() + (toggle.width() - size) / 2,
				toggle.y() + (toggle.height() - size) / 2,
				size,
				size),
			QColor(
				bg.red() + (to - bg.red()) * share / 100,
				bg.green() + (to - bg.green()) * share / 100,
				bg.blue() + (to - bg.blue()) * share / 100));
	}, _searchControls->lifetime());''')

# One toggle for the whole glass: the capsules of the chats list and the
# glass profile follow "Liquid Glass", their own toggles are hidden.
_place(
    TOGGLE,
    MODS,
    r'''bool Enabled(Mod mod) {
	return Values()[int(mod)].current();
}''',
    r'''bool Enabled(Mod mod) {
	if (mod == Mod::GlassChats || mod == Mod::GlassProfile) {
		mod = Mod::GlassUi;
	}
	return Values()[int(mod)].current();
}''')
_place(
    TOGGLE,
    MODS,
    r'''rpl::producer<bool> EnabledValue(Mod mod) {
	return Values()[int(mod)].value();
}''',
    r'''rpl::producer<bool> EnabledValue(Mod mod) {
	if (mod == Mod::GlassChats || mod == Mod::GlassProfile) {
		mod = Mod::GlassUi;
	}
	return Values()[int(mod)].value();
}''')
_place(
    TOGGLE,
    SETTINGS,
    r'''	AddToggle(builder, std::move(glassChats));''',
    r'''	glassChats.shown = rpl::single(false);
	AddToggle(builder, std::move(glassChats));''')
_place(
    TOGGLE,
    SETTINGS,
    r'''	AddToggle(builder, std::move(glassProfile));''',
    r'''	glassProfile.shown = rpl::single(false);
	AddToggle(builder, std::move(glassProfile));''')
_place(
    TOGGLE,
    SETTINGS,
    r'''u"Стеклянный интерфейс"_q,''',
    r'''u"Liquid Glass"_q,''')
_place(
    TOGGLE,
    SETTINGS,
    r'''	glass.about = u"Шапка чата, поле ввода, плашки, меню и\u00A0панель эмодзи становятся матовым стеклом: сквозь них видны сообщения и\u00A0обои. Панель эмодзи меняется после перезапуска."_q;''',
    r'''	glass.about = u"Стекло во\u00A0всём интерфейсе, один выключатель на\u00A0всё: шапка чата, закреп и\u00A0плашки, поле ввода, круглые кнопки, меню, вкладки папок, капсулы в\u00A0списке чатов и\u00A0профиль. Сквозь стекло видны сообщения и\u00A0обои. Панель эмодзи меняется после перезапуска."_q;''')

FEATURES = [
    {
        'id': 'soft-glass',
        'title': 'the soft glass: a thin rim, a light shadow, less gloss',
        'pieces': SOFT,
    },
    {
        'id': 'soft-menus',
        'title': 'the menus: rounder, with a rim and a rounded highlight',
        'pieces': MENUS,
    },
    {
        'id': 'glass-folders',
        'title': 'the chats list: the folders in a capsule, a round menu button',
        'pieces': FOLDERS,
    },
    {
        'id': 'glass-one-toggle',
        'title': 'one toggle for the whole glass',
        'pieces': TOGGLE,
    },
]

_known = {feature['id'] for feature in telewhite_patch.FEATURES}
telewhite_patch.FEATURES.extend(
    feature for feature in FEATURES
    if feature['pieces'] and feature['id'] not in _known)


if __name__ == '__main__':
    arguments = sys.argv[1:]
    root = os.path.dirname(os.path.dirname(os.path.dirname(
        os.path.abspath(__file__))))
    if '--root' in arguments:
        root = arguments[arguments.index('--root') + 1]
    ok = telewhite_patch.run(root, check=('--check' in arguments))
    sys.exit(0 if ok else 1)
