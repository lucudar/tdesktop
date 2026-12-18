'''
This file is part of Telewhite, a fork of Telegram Desktop.

For license and copyright information please follow this link:
https://github.com/telegramdesktop/tdesktop/blob/master/LEGAL

Batch 78: the glass covers the bars that were still solid.

Wkn, 18.12.2026: the glass must cover all of Telegram. Inside a chat
the bars of the contact status ("Add contact / Block"), of the business
bot and of the paid messages lie in the glass zone under the header, the
messages scroll under them, yet they painted solid strips. The search in
a chat painted its top and bottom bars with the solid color of the chats
list. The "Connecting..." pill over the chats list was a flat solid pill.

Now the status bars paint a glass island (the tint of the bar) and their
buttons take transparent style copies, see telewhite_glass_parts.h. The
search bars paint islands like the chat header and the compose area, the
search field is transparent. The header of the chat is hidden under the
search bar: the live glass reads the pixels under a bar, it showed the
header through the search. The pill is a glass chip with a soft shadow.
Without the "Glass interface" everything is painted as before.
See telewhite_patch.py for the format and docs/TELEWHITE_BATCH_78.md.
'''
import os
import sys

import telewhite_patch
import telewhite_patch_batch76

CONTACT_STATUS = (
    'Telegram/SourceFiles/history/view/history_view_contact_status.cpp')
COMPOSE_SEARCH = (
    'Telegram/SourceFiles/history/view/controls/'
    'history_view_compose_search.cpp')
CONNECTING = 'Telegram/SourceFiles/window/window_connecting_widget.cpp'
HISTORY_WIDGET = 'Telegram/SourceFiles/history/history_widget.cpp'

FEATURES = [
    {
        'id': 'contact-status-glass',
        'title': 'the contact status, business bot and paid bars are glass',
        'pieces': [
            {
                'file': CONTACT_STATUS,
                'find': '''#include "styles/style_widgets.h"''',
                'replace': '''#include "styles/style_widgets.h"
#include "telewhite/telewhite_glass_parts.h"''',
            },
            {
                'file': CONTACT_STATUS,
                'find': '''auto p = QPainter(raw);
		p.fillRect(raw->rect(), st::historyContactStatusButton.bgColor);
		raw->paintRipple(p, 0, 0);''',
                'replace': '''auto p = QPainter(raw);
		if (!Telewhite::GlassUiEnabled()) {
			p.fillRect(raw->rect(), st::historyContactStatusButton.bgColor);
		}
		raw->paintRipple(p, 0, 0);''',
            },
            {
                'file': CONTACT_STATUS,
                'find': ''', _add(
	this,
	QString(),
	st::historyContactStatusButton)
, _unarchive(
	this,
	tr::lng_new_contact_unarchive(tr::now).toUpper(),
	st::historyContactStatusButton)
, _unarchiveIcon(MakeIconButton(this, st::menuIconUnarchive))
, _block(
	this,
	tr::lng_new_contact_block(tr::now).toUpper(),
	st::historyContactStatusBlock)
, _share(
	this,
	tr::lng_new_contact_share(tr::now).toUpper(),
	st::historyContactStatusButton)
, _report(
	this,
	QString(),
	st::historyContactStatusBlock)''',
                'replace': ''', _add(
	this,
	QString(),
	Telewhite::GlassFlat(st::historyContactStatusButton))
, _unarchive(
	this,
	tr::lng_new_contact_unarchive(tr::now).toUpper(),
	Telewhite::GlassFlat(st::historyContactStatusButton))
, _unarchiveIcon(MakeIconButton(this, st::menuIconUnarchive))
, _block(
	this,
	tr::lng_new_contact_block(tr::now).toUpper(),
	Telewhite::GlassFlat(st::historyContactStatusBlock))
, _share(
	this,
	tr::lng_new_contact_share(tr::now).toUpper(),
	Telewhite::GlassFlat(st::historyContactStatusButton))
, _report(
	this,
	QString(),
	Telewhite::GlassFlat(st::historyContactStatusBlock))''',
            },
            {
                'file': CONTACT_STATUS,
                'find': ''', _requestChatBg(this, st::historyContactStatusButton)''',
                'replace': ''', _requestChatBg(
	this,
	Telewhite::GlassFlat(st::historyContactStatusButton))''',
            },
            {
                'file': CONTACT_STATUS,
                'find': '''object_ptr<BgButton>(this, st::historyContactStatusButton))) {''',
                'replace': '''object_ptr<BgButton>(
			this,
			Telewhite::GlassFlat(st::historyContactStatusButton)))) {''',
            },
            {
                'file': CONTACT_STATUS,
                'find': '''_emojiStatusRepaintScheduled = false;
		QPainter(raw).fillRect(clip, st::historyComposeButtonBg);
	}, lifetime());
}''',
                'replace': '''_emojiStatusRepaintScheduled = false;
		if (!Telewhite::GlassUiEnabled()) {
			QPainter(raw).fillRect(clip, st::historyComposeButtonBg);
		}
	}, lifetime());

	// Telewhite, batch 78: the buttons are transparent, the bar is glass.
	const auto telewhiteGlass
		= lifetime().make_state<Telewhite::GlassBackdropCache>();
	paintRequest(
	) | rpl::on_next([=](QRect clip) {
		if (!Telewhite::GlassUiEnabled()) {
			return;
		}
		auto p = QPainter(this);
		Telewhite::PaintGlassStatusBar(
			p,
			this,
			clip,
			*telewhiteGlass,
			st::historyContactStatusButton.bgColor);
	}, lifetime());
}''',
            },
            {
                'file': CONTACT_STATUS,
                'find': '''base::unique_qptr<Ui::PopupMenu> _menu;
	bool _paused = false;''',
                'replace': '''base::unique_qptr<Ui::PopupMenu> _menu;
	bool _paused = false;
	Telewhite::GlassBackdropCache _telewhiteGlass;''',
            },
            {
                'file': CONTACT_STATUS,
                'find': '''void BusinessBotStatus::Bar::paintEvent(QPaintEvent *e) {
	QPainter p(this);
	p.fillRect(e->rect(), st::historyContactStatusButton.bgColor);
}''',
                'replace': '''void BusinessBotStatus::Bar::paintEvent(QPaintEvent *e) {
	QPainter p(this);
	Telewhite::PaintGlassStatusBar(
		p,
		this,
		e->rect(),
		_telewhiteGlass,
		st::historyContactStatusButton.bgColor);
}''',
            },
            {
                'file': CONTACT_STATUS,
                'find': '''object_ptr<Ui::LinkButton> _remove;
	rpl::event_stream<> _removeClicks;''',
                'replace': '''object_ptr<Ui::LinkButton> _remove;
	rpl::event_stream<> _removeClicks;
	Telewhite::GlassBackdropCache _telewhiteGlass;''',
            },
            {
                'file': CONTACT_STATUS,
                'find': '''void PaysStatus::Bar::paintEvent(QPaintEvent *e) {
	QPainter p(this);
	p.fillRect(e->rect(), st::historyContactStatusButton.bgColor);
}''',
                'replace': '''void PaysStatus::Bar::paintEvent(QPaintEvent *e) {
	QPainter p(this);
	Telewhite::PaintGlassStatusBar(
		p,
		this,
		e->rect(),
		_telewhiteGlass,
		st::historyContactStatusButton.bgColor);
}''',
            },
        ],
    },
    {
        'id': 'search-glass',
        'title': 'the bars of the search in a chat are glass islands',
        'pieces': [
            {
                'file': HISTORY_WIDGET,
                'find': '''#include "styles/style_iv.h"
#include "styles/style_layers.h"''',
                'replace': '''#include "styles/style_iv.h"
#include "styles/style_layers.h"
#include "telewhite/telewhite_glass.h"''',
            },
            {
                'file': HISTORY_WIDGET,
                'find': '''if (!_showAnimation) {
		_topShadow->setVisible(_peer != nullptr);
		_topBar->setVisible(_peer != nullptr);
	}
	_cornerButtons.updateJumpDownVisibility();''',
                'replace': '''if (!_showAnimation) {
		_topShadow->setVisible(_peer != nullptr);
		// Telewhite, batch 78: the glass search bar would show the header.
		_topBar->setVisible((_peer != nullptr)
			&& !(_composeSearch && Telewhite::GlassUiEnabled()));
	}
	_cornerButtons.updateJumpDownVisibility();''',
            },
            {
                'file': COMPOSE_SEARCH,
                'find': '''#include "styles/style_dialogs.h"
#include "styles/style_info.h"''',
                'replace': '''#include "styles/style_dialogs.h"
#include "styles/style_info.h"
#include "telewhite/telewhite_glass_parts.h"''',
            },
            {
                'file': COMPOSE_SEARCH,
                'find': '''this,
	st::searchInChatMultiSelect,
	tr::lng_dlg_filter(),''',
                'replace': '''this,
	Telewhite::GlassMultiSelect(st::searchInChatMultiSelect),
	tr::lng_dlg_filter(),''',
            },
            {
                'file': COMPOSE_SEARCH,
                'find': '''paintRequest(
	) | rpl::on_next([=](const QRect &r) {
		auto p = QPainter(this);
		p.fillRect(r, st::dialogsBg);
	}, lifetime());

	_select->setQueryChangedCallback(''',
                'replace': '''// Telewhite, batch 78: an island like the chat header.
	const auto telewhiteGlass
		= lifetime().make_state<Telewhite::GlassBackdropCache>();
	paintRequest(
	) | rpl::on_next([=](const QRect &r) {
		auto p = QPainter(this);
		const auto glassy = Telewhite::GlassUiEnabled()
			&& Telewhite::PaintGlassBar(
				p,
				this,
				rect(),
				*telewhiteGlass,
				st::topBarBg->c,
				true);
		if (!glassy) {
			p.fillRect(r, st::dialogsBg);
		}
	}, lifetime());

	_select->setQueryChangedCallback(''',
            },
            {
                'file': COMPOSE_SEARCH,
                'find': '''auto p = Painter(parent);
		p.fillRect(r, st::dialogsBg);
		_searchTags->paint(p, position, crl::now(), false);''',
                'replace': '''auto p = Painter(parent);
		if (!Telewhite::GlassUiEnabled()) {
			p.fillRect(r, st::dialogsBg);
		}
		_searchTags->paint(p, position, crl::now(), false);''',
            },
            {
                'file': COMPOSE_SEARCH,
                'find': '''QString(),
	st::historyComposeButton))
// Icons are swaped.''',
                'replace': '''QString(),
	Telewhite::GlassFlat(st::historyComposeButton)))
// Icons are swaped.''',
            },
            {
                'file': COMPOSE_SEARCH,
                'find': '''paintRequest(
	) | rpl::on_next([=](const QRect &r) {
		auto p = QPainter(this);
		p.fillRect(r, st::dialogsBg);
	}, lifetime());

	_current.value(''',
                'replace': '''// Telewhite, batch 78: an island like the compose area.
	const auto telewhiteGlass
		= lifetime().make_state<Telewhite::GlassBackdropCache>();
	paintRequest(
	) | rpl::on_next([=](const QRect &r) {
		auto p = QPainter(this);
		const auto glassy = Telewhite::GlassUiEnabled()
			&& Telewhite::PaintGlassBar(
				p,
				this,
				rect(),
				*telewhiteGlass,
				st::historyComposeAreaBg->c,
				false);
		if (!glassy) {
			p.fillRect(r, st::dialogsBg);
		}
	}, lifetime());

	_current.value(''',
            },
        ],
    },
    {
        'id': 'connecting-glass',
        'title': 'the "Connecting..." pill is a glass chip',
        'pieces': [
            {
                'file': CONNECTING,
                'find': '''#include "styles/style_window.h"''',
                'replace': '''#include "styles/style_window.h"
#include "telewhite/telewhite_glass_parts.h"''',
            },
            {
                'file': CONNECTING,
                'find': '''setAttribute(Qt::WA_OpaquePaintEvent);
	setAttribute(Qt::WA_TransparentForMouseEvents);
	resize(st::connectingRadial.size);''',
                'replace': '''setAttribute(Qt::WA_TransparentForMouseEvents);
	resize(st::connectingRadial.size);''',
            },
            {
                'file': CONNECTING,
                'find': '''p.fillRect(e->rect(), st::windowBg);
	const auto &st = st::connectingRadial;''',
                'replace': '''if (!Telewhite::GlassUiEnabled()) {
		p.fillRect(e->rect(), st::windowBg);
	}
	const auto &st = st::connectingRadial;''',
            },
            {
                'file': CONNECTING,
                'find': '''image.setDevicePixelRatio(style::DevicePixelRatio());
		image.fill(st::windowBg->c);''',
                'replace': '''image.setDevicePixelRatio(style::DevicePixelRatio());
		image.fill(Qt::transparent);''',
            },
            {
                'file': CONNECTING,
                'find': '''const auto left = inner.topLeft();
	const auto right = content.topLeft() + QPoint(content.width(), 0);
	st::connectingLeftShadow.paint(p, left, width());
	st::connectingLeft.paint(p, left, width());
	st::connectingRightShadow.paint(p, right, width());
	st::connectingRight.paint(p, right, width());
	st::connectingBodyShadow.fill(p, content);
	st::connectingBody.fill(p, content);''',
                'replace': '''if (Telewhite::GlassUiEnabled()) {
		Telewhite::PaintGlassPill(p, inner, st::windowBg->c);
	} else {
		const auto left = inner.topLeft();
		const auto right = content.topLeft() + QPoint(content.width(), 0);
		st::connectingLeftShadow.paint(p, left, width());
		st::connectingLeft.paint(p, left, width());
		st::connectingRightShadow.paint(p, right, width());
		st::connectingRight.paint(p, right, width());
		st::connectingBodyShadow.fill(p, content);
		st::connectingBody.fill(p, content);
	}''',
            },
        ],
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
