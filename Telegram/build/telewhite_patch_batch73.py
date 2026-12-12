'''
This file is part of Telewhite, a fork of Telegram Desktop.

For license and copyright information please follow this link:
https://github.com/telegramdesktop/tdesktop/blob/master/LEGAL

Batch 73: a notification on the desktop is a plate of the glass.

Wkn, 12.12.2026: "the notifications in Liquid Glass too, not square".
The window of a notification is translucent now, its corners are the
continuous corners of the glass, the border line is the rim of the
glass. The body is the glass itself: what was on the screen at the
place of the notification right before it is shown, frosted, under
86% of the color of the theme. The userpic, the title and the text lie
on the glass as they did. The "Hide all" button is a capsule of the
same glass. All of it is on with the glass of Telewhite, without it
a notification looks as before.
See telewhite/telewhite_notify_frame.h, telewhite_patch.py for the
format and docs/TELEWHITE_BATCH_73.md.
'''
import os
import sys

import telewhite_patch
import telewhite_patch_batch72
from telewhite_patch_batch48 import _place

NOTIFY = 'Telegram/SourceFiles/window/notifications_manager_default.cpp'
SNOWFALL = 'Telegram/SourceFiles/telewhite/telewhite_snowfall.cpp'
STALL_H = 'Telegram/SourceFiles/telewhite/telewhite_stall.h'

GLASS = []
HEADERS = []

# The window of a notification and of the "Hide all" button.

_place(
    GLASS,
    NOTIFY,
    r'''#include "window/notifications_manager_default.h"

#include "platform/platform_notifications_manager.h"''',
    r'''#include "window/notifications_manager_default.h"

#include "telewhite/telewhite_notify_frame.h"
#include "platform/platform_notifications_manager.h"''')

_place(
    GLASS,
    NOTIFY,
    r'''	setAttribute(Qt::WA_MacAlwaysShowToolWindow);
	setAttribute(Qt::WA_OpaquePaintEvent);

	Ui::Platform::InitOnTopPanel(this);''',
    r'''	setAttribute(Qt::WA_MacAlwaysShowToolWindow);
	// Telewhite, batch 73: a notification is a plate of the glass. Its
	// window is translucent, a child over the content cuts the corners
	// and paints the rim, see telewhite/telewhite_notify_frame.h.
	if (Telewhite::SheetGlassEnabled()
		&& Ui::Platform::TranslucentWindowsSupported()) {
		setAttribute(Qt::WA_TranslucentBackground);
		Telewhite::NotifyFrame::Install(this, [] {
			return Telewhite::NotifyFrameStyle{
				st::notificationBg->c,
				style::ConvertScaleExact(1.),
				double(style::DevicePixelRatio()),
			};
		});
	} else {
		setAttribute(Qt::WA_OpaquePaintEvent);
	}

	Ui::Platform::InitOnTopPanel(this);''')

# The body under the field of the reply.

_place(
    GLASS,
    NOTIFY,
    r'''void Background::paintEvent(QPaintEvent *e) {
	Painter p(this);

	p.fillRect(rect(), st::notificationBg);''',
    r'''void Background::paintEvent(QPaintEvent *e) {
	Painter p(this);

	// Telewhite, batch 73: the glass of the plate goes on under the
	// field of the reply, with no border lines.
	if (Telewhite::NotifyFrame::PaintBody(this, p, rect())) {
		return;
	}
	p.fillRect(rect(), st::notificationBg);''')

# The "Reply" button fades in over the text.

_place(
    GLASS,
    NOTIFY,
    r'''		st::notifyFadeRight.fill(p, style::rtlrect(0, 0, fadeWidth, actionsCacheHeight, actionsCacheWidth));
		p.fillRect(style::rtlrect(fadeWidth, 0, actionsCacheWidth - fadeWidth, actionsCacheHeight, actionsCacheWidth), st::notificationBg);''',
    r'''		// Telewhite, batch 73: the button lies on the glass of the plate,
		// not on a rectangle of the solid color.
		const auto telewhitePlace = QRect(
			width() - st::notifyBorderWidth - actionsCacheWidth,
			actionsTop,
			actionsCacheWidth,
			actionsCacheHeight);
		if (style::RightToLeft()
			|| !Telewhite::NotifyFrame::PaintBodyFading(
				this,
				p,
				telewhitePlace,
				fadeWidth)) {
			st::notifyFadeRight.fill(p, style::rtlrect(0, 0, fadeWidth, actionsCacheHeight, actionsCacheWidth));
			p.fillRect(style::rtlrect(fadeWidth, 0, actionsCacheWidth - fadeWidth, actionsCacheHeight, actionsCacheWidth), st::notificationBg);
		}''')

# The texts are painted again when an animated emoji changes.

_place(
    GLASS,
    NOTIFY,
    r'''	p.fillRect(_titleRect.marginsAdded(margin), st::notificationBg);
	p.fillRect(_textRect.marginsAdded(margin), st::notificationBg);''',
    r'''	// Telewhite, batch 73: the glass of the plate under the texts.
	const auto telewhiteTitle = _titleRect.marginsAdded(margin);
	const auto telewhiteText = _textRect.marginsAdded(margin);
	if (!Telewhite::NotifyFrame::PaintBody(this, p, telewhiteTitle)) {
		p.fillRect(telewhiteTitle, st::notificationBg);
	}
	if (!Telewhite::NotifyFrame::PaintBody(this, p, telewhiteText)) {
		p.fillRect(telewhiteText, st::notificationBg);
	}''')

# The plate itself.

_place(
    GLASS,
    NOTIFY,
    r'''		p.fillRect(0, 0, w - st::notifyBorderWidth, st::notifyBorderWidth, st::notifyBorder);
		p.fillRect(w - st::notifyBorderWidth, 0, st::notifyBorderWidth, h - st::notifyBorderWidth, st::notifyBorder);
		p.fillRect(st::notifyBorderWidth, h - st::notifyBorderWidth, w - st::notifyBorderWidth, st::notifyBorderWidth, st::notifyBorder);
		p.fillRect(0, st::notifyBorderWidth, st::notifyBorderWidth, h - st::notifyBorderWidth, st::notifyBorder);''',
    r'''		// Telewhite, batch 73: the plate of the glass has no border
		// lines, its rim is painted over the content.
		if (!Telewhite::NotifyFrame::PaintBody(this, p, rect())) {
			p.fillRect(0, 0, w - st::notifyBorderWidth, st::notifyBorderWidth, st::notifyBorder);
			p.fillRect(w - st::notifyBorderWidth, 0, st::notifyBorderWidth, h - st::notifyBorderWidth, st::notifyBorder);
			p.fillRect(st::notifyBorderWidth, h - st::notifyBorderWidth, w - st::notifyBorderWidth, st::notifyBorderWidth, st::notifyBorder);
			p.fillRect(0, st::notifyBorderWidth, st::notifyBorderWidth, h - st::notifyBorderWidth, st::notifyBorder);
		}''')

# The userpic that is loaded after the notification is shown.

_place(
    GLASS,
    NOTIFY,
    r'''	Painter p(&_cache);
	p.fillRect(
		style::rtlrect(
			QRect(
				st::notifyPhotoPos,
				QSize(st::notifyPhotoSize, st::notifyPhotoSize)),
			width()),
		st::notificationBg);''',
    r'''	Painter p(&_cache);
	// Telewhite, batch 73: the glass of the plate under the userpic.
	const auto telewhitePhoto = style::rtlrect(
		QRect(
			st::notifyPhotoPos,
			QSize(st::notifyPhotoSize, st::notifyPhotoSize)),
		width());
	if (!Telewhite::NotifyFrame::PaintBody(this, p, telewhitePhoto)) {
		p.fillRect(telewhitePhoto, st::notificationBg);
	}''')

# The "Hide all" button.

_place(
    GLASS,
    NOTIFY,
    r'''	p.fillRect(rect(), _mouseOver ? st::lightButtonBgOver : st::lightButtonBg);
	p.fillRect(0, 0, width(), st::notifyBorderWidth, st::notifyBorder);
	p.fillRect(0, height() - st::notifyBorderWidth, width(), st::notifyBorderWidth, st::notifyBorder);
	p.fillRect(0, st::notifyBorderWidth, st::notifyBorderWidth, height() - 2 * st::notifyBorderWidth, st::notifyBorder);
	p.fillRect(width() - st::notifyBorderWidth, st::notifyBorderWidth, st::notifyBorderWidth, height() - 2 * st::notifyBorderWidth, st::notifyBorder);''',
    r'''	// Telewhite, batch 73: the button is a capsule of the same glass.
	if (Telewhite::NotifyFrame::PaintBody(this, p, rect())) {
		if (_mouseOver) {
			p.fillRect(
				rect(),
				Telewhite::NotifyOverColor(st::notificationBg->c));
		}
	} else {
		p.fillRect(rect(), _mouseOver ? st::lightButtonBgOver : st::lightButtonBg);
		p.fillRect(0, 0, width(), st::notifyBorderWidth, st::notifyBorder);
		p.fillRect(0, height() - st::notifyBorderWidth, width(), st::notifyBorderWidth, st::notifyBorder);
		p.fillRect(0, st::notifyBorderWidth, st::notifyBorderWidth, height() - 2 * st::notifyBorderWidth, st::notifyBorder);
		p.fillRect(width() - st::notifyBorderWidth, st::notifyBorderWidth, st::notifyBorderWidth, height() - 2 * st::notifyBorderWidth, st::notifyBorder);
	}''')

# The headers of the logs.

_place(
    HEADERS,
    SNOWFALL,
    r'''perf.header = u"batch 72, scale %1, ratio %2"_q.arg(''',
    r'''perf.header = u"batch 73, scale %1, ratio %2"_q.arg(''')

_place(
    HEADERS,
    STALL_H,
    r'''"# Telewhite, the stacks of the long events: batch 72."''',
    r'''"# Telewhite, the stacks of the long events: batch 73."''')

FEATURES = [
    {
        'id': 'notify-glass',
        'title': 'a notification on the desktop is a plate of the glass',
        'pieces': GLASS,
    },
    {
        'id': 'log-headers-73',
        'title': 'the headers of the logs: batch 73',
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
