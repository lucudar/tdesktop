'''
This file is part of Telewhite, a fork of Telegram Desktop.

For license and copyright information please follow this link:
https://github.com/telegramdesktop/tdesktop/blob/master/LEGAL

Batch 63, by the screenshots of the build b75.

Three bugs. The content of a box filled itself with the solid color
over the glass body of the box: its square corners were seen out of the
rim. The pictures of the slide between the tabs of the emoji panel were
filled with the color of the window, a strip of it stayed at the left
edge. The corners of a glass submenu were cut as squares.

Three places get the glass: the tabs of the topics of a forum, the list
of the commands and mentions above the field, the column of folders.
See telewhite_patch.py for the format and docs/TELEWHITE_BATCH_63.md.
'''
import os
import sys

import telewhite_patch
import telewhite_patch_batch62
from telewhite_patch_batch48 import _place

BOX = 'Telegram/lib_ui/ui/layers/box_layer_widget.cpp'
SELECTOR = 'Telegram/SourceFiles/chat_helpers/tabbed_selector.cpp'
MENU = 'Telegram/lib_ui/ui/widgets/popup_menu.cpp'
TABS = ('Telegram/SourceFiles/history/view/'
        'history_view_subsection_tabs.cpp')
AUTO = 'Telegram/SourceFiles/chat_helpers/field_autocomplete.cpp'
AUTO_H = 'Telegram/SourceFiles/chat_helpers/field_autocomplete.h'
FILTERS = 'Telegram/SourceFiles/window/window_filters_menu.cpp'
SIDE = 'Telegram/lib_ui/ui/widgets/side_bar_button.cpp'

BOXES = []

_place(
    BOXES,
    BOX,
    r'''	const auto paintTopRounded = !telewhiteBody''',
    r'''	// Batch 63: the content must not fill itself over the glass.
	if (telewhiteBody
		&& _content
		&& _content->testAttribute(Qt::WA_OpaquePaintEvent)) {
		_content->setAttribute(Qt::WA_OpaquePaintEvent, false);
		_content->update();
	}
	const auto paintTopRounded = !telewhiteBody''')

SLIDE = []

_place(
    SLIDE,
    SELECTOR,
    r'''	render(&result);''',
    r'''	if (property("telewhiteGlass").toBool()) {
		// Telewhite, batch 63: without the color of the window.
		render(
			&result,
			QPoint(),
			QRegion(),
			QWidget::DrawChildren | QWidget::IgnoreMask);
	} else {
		render(&result);
	}''')

_place(
    SLIDE,
    SELECTOR,
    r'''	if (opacity < 1.) {
		_frame.fill(Qt::transparent);
	}''',
    r'''	if (opacity < 1. || st.bg->c.alpha() < 255) {
		_frame.fill(Qt::transparent);
	}''')

_place(
    SLIDE,
    SELECTOR,
    r'''				if (!_slideAnimation) {
					afterShown();
					_slideFinished.fire({});''',
    r'''				if (!_slideAnimation) {
					afterShown();
					update();
					_slideFinished.fire({});''')

SUBMENU = []

_place(
    SUBMENU,
    MENU,
    r'''void PopupMenu::init() {''',
    r'''void PopupMenu::init() {
	// Telewhite, batch 63: a submenu gets the glass copy of the style,
	// its items are transparent and the corners were cut as squares.
	if (const auto telewhiteGlass = TelewhiteGlassFor(_st)) {
		_roundRect.setColor(telewhiteGlass->base);
	}''')

TOPICS = []

_place(
    TOPICS,
    TABS,
    r'''#include "styles/style_chat.h"''',
    r'''#include "styles/style_chat.h"
#include "telewhite/telewhite_glass.h"''')

_DEFS = r'''	// Telewhite, batch 63: the tabs are a glass island.
	const auto telewhiteGlass = Telewhite::GlassUiEnabled();
	const auto telewhiteSide = telewhiteGlass ? style::ConvertScale(5) : 0;
	const auto telewhiteGap = telewhiteGlass ? style::ConvertScale(2) : 0;
	toggle->move(telewhiteSide, telewhiteGap);
	_shadow->setProperty("telewhiteGlassLine", telewhiteGlass);
'''

_place(
    TOPICS,
    TABS,
    r'''	toggle->move(0, 0);
	const auto scroll = Ui::CreateChild<Ui::ScrollArea>(
		widget,''',
    _DEFS + r'''	const auto scroll = Ui::CreateChild<Ui::ScrollArea>(
		widget,''')

_place(
    TOPICS,
    TABS,
    r'''		std::max(toggle->height(), slider->height()));''',
    r'''		std::max(toggle->height(), slider->height())
			+ 2 * telewhiteGap);''')

_place(
    TOPICS,
    TABS,
    r'''		const auto togglew = toggle->width();
		const auto height = size.height();
		scroll->setGeometry(togglew, 0, size.width() - togglew, height);
		shadow->setGeometry(togglew, 0, st::lineWidth, height);''',
    r'''		const auto togglew = toggle->width() + telewhiteSide;
		const auto height = size.height() - 2 * telewhiteGap;
		scroll->setGeometry(
			togglew,
			telewhiteGap,
			size.width() - togglew - telewhiteSide,
			height);
		shadow->setGeometry(togglew, telewhiteGap, st::lineWidth, height);''')

_place(
    TOPICS,
    TABS,
    r'''	widget->paintRequest() | rpl::on_next([=](QRect clip) {
		auto p = QPainter(widget);
''',
    r'''	const auto telewhiteCache = widget->lifetime().make_state<
		Telewhite::GlassBackdropCache>();
	widget->paintRequest() | rpl::on_next([=](QRect clip) {
		auto p = QPainter(widget);
		if (telewhiteGlass
			&& Telewhite::PaintGlassBar(
				p,
				widget,
				widget->rect(),
				*telewhiteCache,
				st::windowBg->c,
				false)) {
			return;
		}
''')

_place(
    TOPICS,
    TABS,
    r'''	toggle->move(0, 0);
	const auto scroll = Ui::CreateChild<Ui::ScrollArea>(
		_vertical,''',
    _DEFS + r'''	const auto scroll = Ui::CreateChild<Ui::ScrollArea>(
		_vertical,''')

_place(
    TOPICS,
    TABS,
    r'''		std::max(toggle->width(), slider->width()),''',
    r'''		std::max(toggle->width(), slider->width()) + 2 * telewhiteSide,''')

_place(
    TOPICS,
    TABS,
    r'''		const auto toggleh = toggle->height();
		const auto width = size.width();
		scroll->setGeometry(0, toggleh, width, size.height() - toggleh);
		shadow->setGeometry(0, toggleh, width, st::lineWidth);''',
    r'''		const auto toggleh = toggle->height() + telewhiteGap;
		const auto width = size.width() - 2 * telewhiteSide;
		scroll->setGeometry(
			telewhiteSide,
			toggleh,
			width,
			size.height() - toggleh - telewhiteGap);
		shadow->setGeometry(telewhiteSide, toggleh, width, st::lineWidth);''')

_place(
    TOPICS,
    TABS,
    r'''	_vertical->paintRequest() | rpl::on_next([=](QRect clip) {
		QPainter(_vertical).fillRect(clip, st::windowBg);
	}, _vertical->lifetime());''',
    r'''	const auto telewhiteCache = _vertical->lifetime().make_state<
		Telewhite::GlassBackdropCache>();
	_vertical->paintRequest() | rpl::on_next([=](QRect clip) {
		auto p = QPainter(_vertical);
		if (telewhiteGlass
			&& Telewhite::PaintGlassBar(
				p,
				_vertical,
				_vertical->rect(),
				*telewhiteCache,
				st::windowBg->c,
				false)) {
			return;
		}
		p.fillRect(clip, st::windowBg);
	}, _vertical->lifetime());''')

HINTS = []

_place(
    HINTS,
    AUTO_H,
    r'''#include "ui/rp_widget.h"''',
    r'''#include "ui/rp_widget.h"
#include "telewhite/telewhite_glass.h"''')

_place(
    HINTS,
    AUTO_H,
    r'''	QPixmap _cache;''',
    r'''	QPixmap _cache;
	Telewhite::GlassBackdropCache _telewhiteGlass;''')

_place(
    HINTS,
    AUTO,
    r'''	p.fillRect(rect(), _st.bg);
}''',
    r'''	// Telewhite, batch 63: a glass island over the messages.
	if (!Telewhite::GlassUiEnabled()
		|| !Telewhite::PaintGlassBar(
			p,
			this,
			rect(),
			_telewhiteGlass,
			_st.bg->c,
			false)) {
		p.fillRect(rect(), _st.bg);
	}
}''')

_place(
    HINTS,
    AUTO,
    r'''		setAttribute(Qt::WA_OpaquePaintEvent);''',
    r'''		setAttribute(
			Qt::WA_OpaquePaintEvent,
			!Telewhite::GlassUiEnabled());''')

_place(
    HINTS,
    AUTO,
    r'''void FieldAutocomplete::Inner::paintShadow(QPainter &p, int top) {''',
    r'''void FieldAutocomplete::Inner::paintShadow(QPainter &p, int top) {
	if (Telewhite::GlassUiEnabled()) {
		return;
	}''')

_place(
    HINTS,
    AUTO,
    r'''	height += _st.autocompleteBottomSkip;

	if (_inner->width() != _boundings.width()
		|| _inner->height() != height) {
		_inner->resize(_boundings.width(), height);
	}
	height = std::min({ height, _boundings.height(), maxHeight });''',
    r'''	height += _st.autocompleteBottomSkip;

	// Telewhite, batch 63: the list lies inside of the island.
	const auto telewhiteGlass = Telewhite::GlassUiEnabled();
	const auto telewhiteSide = telewhiteGlass ? style::ConvertScale(5) : 0;
	const auto telewhiteGap = telewhiteGlass ? style::ConvertScale(2) : 0;
	const auto telewhiteWidth = std::max(
		_boundings.width() - 2 * telewhiteSide,
		0);
	if (_inner->width() != telewhiteWidth
		|| _inner->height() != height) {
		_inner->resize(telewhiteWidth, height);
	}
	height = std::min({
		height + 2 * telewhiteGap,
		_boundings.height(),
		maxHeight });''')

_place(
    HINTS,
    AUTO,
    r'''		_scroll->resize(_boundings.width(), height);''',
    r'''		_scroll->setGeometry(
			telewhiteSide,
			telewhiteGap,
			telewhiteWidth,
			std::max(height - 2 * telewhiteGap, 0));''')

_place(
    HINTS,
    AUTO,
    r'''			p.fillRect(
				0,
				top,
				width(),
				st::mentionHeight,
				st::mentionBgOver);''',
    r'''			if (Telewhite::GlassUiEnabled()) {
				const auto telewhiteSkip = style::ConvertScale(3);
				const auto telewhiteRadius = style::ConvertScale(11);
				auto hq = PainterHighQualityEnabler(p);
				p.setPen(Qt::NoPen);
				p.setBrush(st::mentionBgOver);
				p.drawRoundedRect(
					QRect(
						telewhiteSkip,
						top,
						width() - 2 * telewhiteSkip,
						st::mentionHeight),
					telewhiteRadius,
					telewhiteRadius);
			} else {
				p.fillRect(
					0,
					top,
					width(),
					st::mentionHeight,
					st::mentionBgOver);
			}''')

FOLDERS = []

_place(
    FOLDERS,
    FILTERS,
    r'''#include "window/window_filters_menu.h"''',
    r'''#include "window/window_filters_menu.h"

#include "telewhite/telewhite_glass.h"
#include "telewhite/telewhite_sheet.h"''')

_place(
    FOLDERS,
    FILTERS,
    r'''	_outer.paintRequest(
	) | rpl::on_next([=](QRect clip) {
		auto p = QPainter(&_outer);
		p.setPen(Qt::NoPen);
		p.setBrush(st::windowFiltersButton.textBg);
		p.drawRect(clip);
	}, _outer.lifetime());''',
    r'''	// Telewhite, batch 63: the column is an island of the glass
	// material. Nothing lies under it, so it has no backdrop.
	struct TelewhiteIsland {
		QImage image;
		QColor body;
	};
	const auto telewhiteIsland = _outer.lifetime().make_state<
		TelewhiteIsland>();
	_outer.paintRequest(
	) | rpl::on_next([=](QRect clip) {
		auto p = QPainter(&_outer);
		p.setPen(Qt::NoPen);
		p.setBrush(st::windowFiltersButton.textBg);
		p.drawRect(clip);
		const auto skip = style::ConvertScale(4);
		if (!Telewhite::GlassUiEnabled()
			|| (_outer.width() <= 4 * skip)
			|| (_outer.height() <= 4 * skip)) {
			return;
		}
		const auto ratio = style::DevicePixelRatio();
		const auto size = _outer.size() * ratio;
		const auto body = st::windowFiltersButton.textBg->c;
		if ((telewhiteIsland->image.size() != size)
			|| (telewhiteIsland->body != body)) {
			auto image = QImage(size, QImage::Format_ARGB32_Premultiplied);
			image.setDevicePixelRatio(ratio);
			image.fill(Qt::transparent);
			{
				auto q = QPainter(&image);
				Telewhite::SheetPanel(
					q,
					QRectF(
						skip,
						skip,
						_outer.width() - 2 * skip,
						_outer.height() - 2 * skip),
					double(style::ConvertScale(16)),
					body,
					Telewhite::GlassLook(body.lightnessF() < 0.5),
					false,
					style::ConvertScaleExact(1.));
			}
			telewhiteIsland->image = std::move(image);
			telewhiteIsland->body = body;
		}
		p.drawImage(0, 0, telewhiteIsland->image);
	}, _outer.lifetime());''')

_place(
    FOLDERS,
    SIDE,
    r'''#include <QtGui/QtEvents>''',
    r'''#include <QtGui/QtEvents>
#include <QtGui/QPainterPath>
#include <QtCore/QCoreApplication>
#include <QtCore/QVariant>''')

_place(
    FOLDERS,
    SIDE,
    r'''	p.fillRect(clip, bg);

	RippleButton::paintRipple(p, 0, 0);''',
    r'''	// Telewhite, batch 63: in the glass column a button has no
	// background, the active one is a rounded plate.
	const auto telewhiteApp = QCoreApplication::instance();
	const auto telewhiteGlass = telewhiteApp
		&& telewhiteApp->property("telewhiteGlassMenus").toBool();
	if (telewhiteGlass) {
		const auto telewhiteSkip = style::ConvertScale(8);
		const auto telewhiteLine = style::ConvertScale(2);
		const auto telewhiteRadius = double(style::ConvertScale(12));
		const auto telewhitePlate = QRectF(rect().marginsRemoved({
			telewhiteSkip,
			telewhiteLine,
			telewhiteSkip,
			telewhiteLine }));
		auto telewhitePath = QPainterPath();
		telewhitePath.addRoundedRect(
			telewhitePlate,
			telewhiteRadius,
			telewhiteRadius);
		p.save();
		p.setRenderHint(QPainter::Antialiasing);
		if (_active) {
			p.fillPath(telewhitePath, _st.textBgActive);
		}
		p.setClipPath(telewhitePath);
		RippleButton::paintRipple(p, 0, 0);
		p.restore();
	} else {
		p.fillRect(clip, bg);
		RippleButton::paintRipple(p, 0, 0);
	}''')

HEADERS = []

_place(
    HEADERS,
    'Telegram/SourceFiles/telewhite/telewhite_snowfall.cpp',
    r'''perf.header = u"batch 62, scale %1, ratio %2"_q.arg(''',
    r'''perf.header = u"batch 63, scale %1, ratio %2"_q.arg(''')

_place(
    HEADERS,
    'Telegram/SourceFiles/telewhite/telewhite_stall.h',
    r'''"# Telewhite, the stacks of the long events: batch 62."''',
    r'''"# Telewhite, the stacks of the long events: batch 63."''')

FEATURES = [
    {
        'id': 'box-content-glass',
        'title': 'the content of a glass box does not fill itself',
        'pieces': BOXES,
    },
    {
        'id': 'emoji-slide-glass',
        'title': 'the slide of the tabs of the glass emoji panel',
        'pieces': SLIDE,
    },
    {
        'id': 'submenu-corners',
        'title': 'the round corners of a glass submenu',
        'pieces': SUBMENU,
    },
    {
        'id': 'topic-tabs-glass',
        'title': 'the tabs of the topics are a glass island',
        'pieces': TOPICS,
    },
    {
        'id': 'autocomplete-glass',
        'title': 'the list of commands and mentions is a glass island',
        'pieces': HINTS,
    },
    {
        'id': 'folders-glass',
        'title': 'the column of folders is an island',
        'pieces': FOLDERS,
    },
    {
        'id': 'log-headers-63',
        'title': 'the headers of the logs: batch 63',
        'pieces': HEADERS,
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
    sys.exit(0 if telewhite_patch.run(
        root,
        check=('--check' in arguments)) else 1)
