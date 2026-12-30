'''
This file is part of Telewhite, a fork of Telegram Desktop.

For license and copyright information please follow this link:
https://github.com/telegramdesktop/tdesktop/blob/master/LEGAL

Batch 66, by three screenshots of the builds b76 and b77.

The list of the topics of a forum slides away when another chat is
chosen in the narrow column. The picture of the chats list that slides
in was taken while the search field was still hidden: the glass over
the list was made without its capsule, the search was seen only in the
strip of 64 px at the left. The glass is made again right before every
picture for a slide.

A page of the settings that ends with a gray footer had a strip of the
color of the layer under that footer.

The fields, the rows, the buttons and the dividers of a glass box
filled themselves with the solid color of the box: darker rectangles
over the glass. A glass box counts as a glass sheet now.
See telewhite_patch.py for the format and docs/TELEWHITE_BATCH_66.md.
'''
import os
import sys

import telewhite_patch
import telewhite_patch_batch65
from telewhite_patch_batch48 import _place

DIALOGS = 'Telegram/SourceFiles/dialogs/dialogs_widget.cpp'
SETTINGS = 'Telegram/SourceFiles/telewhite/telewhite_settings.cpp'
FRAME_H = 'Telegram/SourceFiles/telewhite/telewhite_frame.h'
BOX = 'Telegram/lib_ui/ui/layers/box_layer_widget.cpp'
INPUT = 'Telegram/lib_ui/ui/widgets/fields/input_field.cpp'
MASKED = 'Telegram/lib_ui/ui/widgets/fields/masked_input_field.cpp'
BUTTONS = 'Telegram/lib_ui/ui/widgets/buttons.cpp'
DIVIDER = 'Telegram/lib_ui/ui/widgets/box_content_divider.cpp'
SNOWFALL = 'Telegram/SourceFiles/telewhite/telewhite_snowfall.cpp'
STALL_H = 'Telegram/SourceFiles/telewhite/telewhite_stall.h'

SLIDE = []

_place(
    SLIDE,
    DIALOGS,
    r'''		_hideChildListCanvas->hide();
		auto newContentCache = Ui::GrabWidget(this, geometry);''',
    r'''		_hideChildListCanvas->hide();
		// Telewhite, batch 66: the glass over the list was made while
		// the search field was still hidden, the picture that slides
		// in had no search in it.
		_telewhiteZoneEvent = 0;
		listScrollUpdated();
		auto newContentCache = Ui::GrabWidget(this, geometry);''')

_place(
    SLIDE,
    DIALOGS,
    r'''	const auto rect = QRect(0, 0, width(), rect::bottom(_scroll));
	auto result = Ui::GrabWidget(this, rect);''',
    r'''	// Telewhite, batch 66: the picture for a slide is taken with the
	// glass over the list that fits what is shown now.
	_telewhiteZoneEvent = 0;
	listScrollUpdated();
	const auto rect = QRect(0, 0, width(), rect::bottom(_scroll));
	auto result = Ui::GrabWidget(this, rect);''')

FOOTER = []

_place(
    FOOTER,
    SETTINGS,
    r'''class ModsSection final : public Section<ModsSection> {
public:
	ModsSection(
		QWidget *parent,
		not_null<Window::SessionController*> controller);

	[[nodiscard]] rpl::producer<QString> title() override;

};''',
    r'''class ModsSection final : public Section<ModsSection> {
public:
	ModsSection(
		QWidget *parent,
		not_null<Window::SessionController*> controller);

	[[nodiscard]] rpl::producer<QString> title() override;

	// Batch 66: the page ends with a gray footer, the strip of the
	// layer under it is of the same color.
	[[nodiscard]] const Ui::RoundRect *bottomSkipRounding() const override {
		return &_bottomSkipRounding;
	}

private:
	Ui::RoundRect _bottomSkipRounding{ st::boxRadius, st::boxDividerBg };

};''')

_place(
    FOOTER,
    SETTINGS,
    r'''class GroupSection final : public Section<GroupSection<G>> {
public:
	GroupSection(
		QWidget *parent,
		not_null<Window::SessionController*> controller);

	[[nodiscard]] rpl::producer<QString> title() override;

};''',
    r'''class GroupSection final : public Section<GroupSection<G>> {
public:
	GroupSection(
		QWidget *parent,
		not_null<Window::SessionController*> controller);

	[[nodiscard]] rpl::producer<QString> title() override;

	// Batch 66: only the page of the custom texts has a footer.
	[[nodiscard]] const Ui::RoundRect *bottomSkipRounding() const override {
		if constexpr (G == Group::Texts) {
			return &_bottomSkipRounding;
		} else {
			return nullptr;
		}
	}

private:
	Ui::RoundRect _bottomSkipRounding{ st::boxRadius, st::boxDividerBg };

};''')

PARTS = []

_place(
    PARTS,
    FRAME_H,
    r'''	p.drawImage(position, zone);
	return true;
}

} // namespace Telewhite''',
    r'''	p.drawImage(position, zone);
	return true;
}

// Batch 66: a field inside of a glass box paints the part of the body
// of the box that is under it, so it stays an opaque widget and no
// rectangle of the solid color is seen over the glass.
[[nodiscard]] inline bool PaintSheetBodyUnder(
		QWidget *widget,
		QPainter &p,
		QRect clip) {
	const auto app = QCoreApplication::instance();
	if (!widget
		|| !app
		|| app->property(kSheetCountProperty).toInt() <= 0) {
		return false;
	}
	for (auto parent = widget->parentWidget()
		; parent
		; parent = parent->parentWidget()) {
		if (parent->property(kSheetWidgetProperty).toBool()) {
			const auto shift = widget->mapTo(parent, QPoint());
			p.save();
			p.translate(-shift);
			const auto result = SheetFrame::PaintBody(
				parent,
				p,
				QRegion(clip.translated(shift)));
			p.restore();
			return result;
		}
	}
	return false;
}

} // namespace Telewhite''')

_place(
    PARTS,
    BOX,
    r'''BoxLayerWidget::~BoxLayerWidget() = default;''',
    r'''BoxLayerWidget::~BoxLayerWidget() {
	// Telewhite, batch 66: a glass box was counted as a glass sheet.
	if (property(Telewhite::kSheetWidgetProperty).toBool()) {
		Telewhite::GlassSheetCount(-1);
	}
}''')

_place(
    PARTS,
    BOX,
    r'''		_content->setAttribute(Qt::WA_OpaquePaintEvent, false);
		_content->update();
	}
	const auto paintTopRounded = !telewhiteBody''',
    r'''		_content->setAttribute(Qt::WA_OpaquePaintEvent, false);
		_content->update();
	}
	// Batch 66: a glass box counts as a glass sheet, the fields, the
	// rows, the buttons and the dividers inside of it paint no solid
	// background of their own.
	if (telewhiteBody
		!= property(Telewhite::kSheetWidgetProperty).toBool()) {
		setProperty(Telewhite::kSheetWidgetProperty, telewhiteBody);
		Telewhite::GlassSheetCount(telewhiteBody ? 1 : -1);
		update();
	}
	const auto paintTopRounded = !telewhiteBody''')

_place(
    PARTS,
    INPUT,
    r'''#include "styles/palette.h"''',
    r'''#include "styles/palette.h"

// Telewhite: the glass boxes, see Telegram/build/telewhite_patch_batch66.py.
#include "../../../../SourceFiles/telewhite/telewhite_frame.h"''')

_place(
    PARTS,
    INPUT,
    r'''	if (_st.textBg->c.alphaF() > 0.) {
		p.fillRect(clip, _st.textBg);
	}''',
    r'''	// Telewhite, batch 66: a field of the color of a glass box shows
	// the glass that is under it instead of that color.
	const auto telewhiteGlass = (_st.textBg->c == st::boxBg->c)
		&& Telewhite::PaintSheetBodyUnder(this, p, clip);
	if (!telewhiteGlass && (_st.textBg->c.alphaF() > 0.)) {
		p.fillRect(clip, _st.textBg);
	}''')

_place(
    PARTS,
    MASKED,
    r'''#include "styles/palette.h"''',
    r'''#include "styles/palette.h"

// Telewhite: the glass boxes, see Telegram/build/telewhite_patch_batch66.py.
#include "../../../../SourceFiles/telewhite/telewhite_frame.h"''')

_place(
    PARTS,
    MASKED,
    r'''	auto r = rect().intersected(e->rect());
	p.fillRect(r, _st.textBg);''',
    r'''	auto r = rect().intersected(e->rect());
	// Telewhite, batch 66: a field of the color of a glass box shows
	// the glass that is under it instead of that color.
	if ((_st.textBg->c != st::boxBg->c)
		|| !Telewhite::PaintSheetBodyUnder(this, p, r)) {
		p.fillRect(r, _st.textBg);
	}''')

_place(
    PARTS,
    BUTTONS,
    r'''#include "../../../SourceFiles/telewhite/telewhite_sheet.h"''',
    r'''#include "../../../SourceFiles/telewhite/telewhite_sheet.h"
#include "styles/palette.h"''')

_place(
    PARTS,
    BUTTONS,
    r'''	if (_penOverride && !_rippleOverride) {
		paintRipple(p, rounded.topLeft());
	}
	drawRect(_roundRect);

	auto over = isOver();
	auto down = isDown();
	if (!_brushOverride && (over || down)) {
		drawRect(_roundRectOver);
	}

	if (!_penOverride || _rippleOverride) {
		paintRipple(
			p,
			rounded.topLeft(),
			_rippleOverride ? &*_rippleOverride : nullptr);
	}''',
    r'''	// Telewhite, batch 66: a button of the color of a box paints no
	// plate of its own in a glass box, under the cursor it is a soft
	// plate of the color of its text.
	const auto telewhiteFlat = !_brushOverride
		&& !_penOverride
		&& !_cornerRadii
		&& (_st.textBg->c == st::boxBg->c)
		&& Telewhite::InsideGlassSheet(this);
	if (_penOverride && !_rippleOverride) {
		paintRipple(p, rounded.topLeft());
	}
	if (!telewhiteFlat) {
		drawRect(_roundRect);
	}

	auto over = isOver();
	auto down = isDown();
	if (telewhiteFlat) {
		if (over || down) {
			auto plate = _st.textFg->c;
			plate.setAlphaF(0.08f);
			const auto radius = _fullRadius
				? (rounded.height() / 2)
				: _st.radius
				? _st.radius
				: st::buttonRadius;
			PainterHighQualityEnabler hq(p);
			p.setPen(Qt::NoPen);
			p.setBrush(plate);
			p.drawRoundedRect(myrtlrect(rounded), radius, radius);
		}
	} else if (!_brushOverride && (over || down)) {
		drawRect(_roundRectOver);
	}

	if (!_penOverride || _rippleOverride) {
		auto telewhiteRipple = _st.textFg->c;
		telewhiteRipple.setAlphaF(0.1f);
		paintRipple(
			p,
			rounded.topLeft(),
			(_rippleOverride
				? &*_rippleOverride
				: telewhiteFlat
				? &telewhiteRipple
				: nullptr));
	}''')

_place(
    PARTS,
    DIVIDER,
    r'''#include "styles/palette.h"''',
    r'''#include "styles/palette.h"

// Telewhite: the glass boxes, see Telegram/build/telewhite_patch_batch66.py.
#include "../../../SourceFiles/telewhite/telewhite_sheet.h"''')

_place(
    PARTS,
    DIVIDER,
    r'''	QPainter p(this);

	p.fillRect(e->rect(), _st.bg);''',
    r'''	QPainter p(this);

	// Telewhite, batch 66: in a glass box a band from edge to edge
	// cut the sheet in two, hairlines with insets are there.
	if (Telewhite::InsideGlassSheet(this) || Telewhite::InsideSettingsPage(this)) {
		auto color = (_st.bg->c.lightnessF() < 0.5)
			? QColor(255, 255, 255)
			: QColor(0, 0, 0);
		color.setAlphaF(0.12f);
		const auto inset = st::boxRowPadding.left();
		const auto line = st::lineWidth;
		const auto length = width() - 2 * inset;
		if (length <= 0) {
			return;
		} else if (height() <= 3 * st::boxDividerHeight) {
			p.fillRect(inset, (height() - line) / 2, length, line, color);
			return;
		}
		if (_parts & RectPart::Top) {
			p.fillRect(inset, 0, length, line, color);
		}
		if (_parts & RectPart::Bottom) {
			p.fillRect(inset, height() - line, length, line, color);
		}
		return;
	}
	p.fillRect(e->rect(), _st.bg);''')

HEADERS = []

_place(
    HEADERS,
    SNOWFALL,
    r'''perf.header = u"batch 65, scale %1, ratio %2"_q.arg(''',
    r'''perf.header = u"batch 66, scale %1, ratio %2"_q.arg(''')

_place(
    HEADERS,
    STALL_H,
    r'''"# Telewhite, the stacks of the long events: batch 65."''',
    r'''"# Telewhite, the stacks of the long events: batch 66."''')

FEATURES = [
    {
        'id': 'slide-with-glass',
        'title': 'a slide of the chats list keeps the glass search',
        'pieces': SLIDE,
    },
    {
        'id': 'mods-page-footer',
        'title': 'no strip under the footer of the page of the mods',
        'pieces': FOOTER,
    },
    {
        'id': 'box-parts-glass',
        'title': 'fields, rows, buttons and dividers of a glass box',
        'pieces': PARTS,
    },
    {
        'id': 'log-headers-66',
        'title': 'the headers of the logs: batch 66',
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
