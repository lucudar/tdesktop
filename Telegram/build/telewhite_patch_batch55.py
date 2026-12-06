'''
This file is part of Telewhite, a fork of Telegram Desktop.

For license and copyright information please follow this link:
https://github.com/telegramdesktop/tdesktop/blob/master/LEGAL

Batch 55, the speed of the glass and the button under a chat. The glass
of a bar of a chat was made in the floating point for every pixel on
every step of the scroll, now it is made of the reduced backdrop in the
integers, see telewhite/telewhite_liquid_fast.h: the same look, several
times faster. The shadow and the rim of a bar, the rim of the input
capsule and the frame of a layer are kept as pictures instead of being
stroked on every paint. The frost of a window is stretched three times
faster. The bars are left alone when the messages under them did not
change, and a glass that is still slow is made less often than the list
is scrolled. The button that is shown under a chat instead of the field
("Mute", "Join", "Start", "Unblock") lies on the glass capsule.
See telewhite_patch.py for the format and docs/TELEWHITE_BATCH_55.md.
'''
import os
import sys

import telewhite_patch
import telewhite_patch_batch54
from telewhite_patch_batch48 import _edit, _place


BACKDROP = 'Telegram/SourceFiles/telewhite/telewhite_glass_backdrop.h'
SNOWFALL = 'Telegram/SourceFiles/telewhite/telewhite_snowfall.cpp'
SHEET = 'Telegram/SourceFiles/telewhite/telewhite_sheet.h'

SPEED = []

# The glass of a bar and of the input capsule is made of the reduced
# backdrop. All of this text was put into the file by the batch 44.
_edit(
    BACKDROP,
    r'''#include "telewhite/telewhite_glass_scroll.h"''',
    r'''#include "telewhite/telewhite_glass_scroll.h"
#include "telewhite/telewhite_liquid_fast.h"''')
_edit(
    BACKDROP,
    r'''// The glass of an island inside the rect, transparent around it.
[[nodiscard]] inline QImage PrepareGlassBody(
		const GlassSource &source,
		QRect rect,
		QRect island,
		double radius,
		QColor tint,
		double density) {
	auto layers = PrepareGlassLayers(source, rect);
	if (layers.frost.isNull()) {
		return QImage();
	}
	const auto dark = (tint.lightnessF() < 0.5);
	auto look = GlassLook(dark);
	look.tint = std::min(look.tint + density, 0.92);
	return LiquidBody(
		layers.sharp,
		std::move(layers.frost),
		QRectF(island.translated(-rect.topLeft())),
		radius,
		LiquidBodyColor(tint, dark),
		look,
		style::ConvertScaleExact(1.));
}''',
    r'''// Batch 55: the reduced and blurred backdrop of a slice, the first half
// of PrepareGlassBlur(). The glass is made right of it, it is not
// stretched to the size of the bar before that.
[[nodiscard]] inline LiquidBackdrop PrepareGlassReduced(
		const GlassSource &source,
		QRect slice) {
	auto result = LiquidBackdrop();
	const auto margin = style::ConvertScale(kGlassBlurMargin);
	const auto area = slice.marginsAdded(
		QMargins(margin, margin, margin, margin)
	).intersected(QRect(QPoint(), source.fill));
	if (area.isEmpty() || slice.isEmpty()) {
		return result;
	}
	const auto reduced = QSize(
		std::max(area.width() / kGlassDownscale, 1),
		std::max(area.height() / kGlassDownscale, 1));
	const auto fx = reduced.width() / float64(area.width());
	const auto fy = reduced.height() / float64(area.height());
	auto image = QImage(reduced, QImage::Format_ARGB32_Premultiplied);
	image.fill(st::windowBg->c);
	{
		auto q = QPainter(&image);
		q.setRenderHint(QPainter::SmoothPixmapTransform);
		q.scale(fx, fy);
		q.translate(-area.topLeft());
		Window::SectionWidget::PaintBackground(
			q,
			source.theme,
			source.fill,
			area,
			true);
		PaintGlassContent(q, source);
	}
	const auto ratio = float64(style::DevicePixelRatio());
	result.image = Images::BlurLargeImage(
		std::move(image),
		std::max(style::ConvertScale(GlassTuningRef().blurRadius), 1));
	result.kx = fx / ratio;
	result.ky = fy / ratio;
	result.ox = (slice.x() - area.x()) * fx + result.kx / 2. - 0.5;
	result.oy = (slice.y() - area.y()) * fy + result.ky / 2. - 0.5;
	return result;
}

// Batch 55: the sharp backdrop of a rect of the widget, in its pixels.
[[nodiscard]] inline QImage PrepareGlassSharp(
		const GlassSource &source,
		QRect rect) {
	const auto ratio = style::DevicePixelRatio();
	auto result = QImage(
		rect.size() * ratio,
		QImage::Format_ARGB32_Premultiplied);
	result.setDevicePixelRatio(ratio);
	result.fill(st::windowBg->c);
	auto q = QPainter(&result);
	q.translate(-rect.topLeft());
	PaintGlassWallpaper(q, source, rect);
	q.end();
	return result;
}

// The glass of an island inside the rect, transparent around it.
[[nodiscard]] inline QImage PrepareGlassBody(
		const GlassSource &source,
		QRect rect,
		QRect island,
		double radius,
		QColor tint,
		double density) {
	const auto backdrop = PrepareGlassReduced(
		source,
		rect.translated(source.shift));
	if (backdrop.image.isNull()) {
		return QImage();
	}
	const auto dark = (tint.lightnessF() < 0.5);
	auto look = GlassLook(dark);
	look.tint = std::min(look.tint + density, 0.92);
	const auto ratio = style::DevicePixelRatio();
	return LiquidFastBody(
		backdrop,
		rect.size() * ratio,
		float64(ratio),
		QRectF(island.translated(-rect.topLeft())),
		radius,
		LiquidBodyColor(tint, dark),
		look,
		style::ConvertScaleExact(1.));
}''')
_edit(
    BACKDROP,
    r'''	auto layers = PrepareGlassLayers(source, rect);
	if (layers.frost.isNull()) {
		return QImage();
	}
	const auto dark = (tint.lightnessF() < 0.5);
	// Batch 45: the bars carry texts, their glass is denser.
	auto look = GlassLook(dark);
	look.tint = std::min(look.tint + 0.1, 0.92);
	const auto line = style::ConvertScaleExact(1.);
	const auto shape = QRectF(island.translated(-rect.topLeft()));
	auto result = layers.sharp;
	const auto body = LiquidBody(
		layers.sharp,
		std::move(layers.frost),
		shape,
		radius,
		LiquidBodyColor(tint, dark),
		look,
		line);
	if (body.isNull()) {
		return QImage();
	}
	auto q = QPainter(&result);
	LiquidShadow(q, shape, radius, dark, line);
	q.drawImage(0, 0, body);
	LiquidRim(q, shape, radius, look, line);
	q.end();
	return result;
}''',
    r'''	// Batch 55: the glass is made of the reduced backdrop, the shadow
	// and the rim are kept as a picture, see telewhite_liquid_fast.h.
	const auto backdrop = PrepareGlassReduced(
		source,
		rect.translated(source.shift));
	if (backdrop.image.isNull()) {
		return QImage();
	}
	auto result = PrepareGlassSharp(source, rect);
	const auto dark = (tint.lightnessF() < 0.5);
	// Batch 45: the bars carry texts, their glass is denser.
	auto look = GlassLook(dark);
	look.tint = std::min(look.tint + 0.1, 0.92);
	if (!LiquidFastIsland(
			result,
			backdrop,
			QRectF(island.translated(-rect.topLeft())),
			radius,
			LiquidBodyColor(tint, dark),
			look,
			style::ConvertScaleExact(1.))) {
		return QImage();
	}
	return result;
}''')
# The time of the glass is counted for GlassScroll::schedule().
_edit(
    BACKDROP,
    r'''		auto image = PrepareGlassIsland(*source, rect, tint, top);''',
    r'''		auto timer = QElapsedTimer();
		timer.start();
		auto image = PrepareGlassIsland(*source, rect, tint, top);
		LiquidSpent() += timer.nsecsElapsed();''')
_edit(
    SNOWFALL,
    r'''		auto image = PrepareGlassBody(
			*source,
			rect(),
			capsule,
			ComposeRadius(capsule),
			bg,
			0.1);''',
    r'''		auto timer = QElapsedTimer();
		timer.start();
		auto image = PrepareGlassBody(
			*source,
			rect(),
			capsule,
			ComposeRadius(capsule),
			bg,
			0.1);
		LiquidSpent() += timer.nsecsElapsed();''')

# The rim of the input capsule is a part of its frame.
_place(
    SPEED,
    SNOWFALL,
    r'''#include <QtCore/QPointer>
#include <QtGui/QtEvents>

#include <cmath>

namespace Telewhite {''',
    r'''#include <QtCore/QElapsedTimer>
#include <QtCore/QPointer>
#include <QtGui/QtEvents>

#include <cmath>
#include <cstring>

namespace Telewhite {''')
_place(
    SPEED,
    SNOWFALL,
    r'''constexpr auto kComposeMinHeight = 24;''',
    r'''constexpr auto kComposeMinHeight = 24;

// Batch 55: the glass of a chat that took longer than the budget is
// made again not sooner than in three of its times.
constexpr auto kGlassBudget = crl::time(5);
constexpr auto kGlassWaitMax = crl::time(120);''')
_place(
    SPEED,
    SNOWFALL,
    r'''void ValidateComposeFrame(
		ComposeFrame &frame,
		not_null<QWidget*> widget,
		QRect capsule) {''',
    r'''void PaintComposeRim(QPainter &p, QRect capsule);

void ValidateComposeFrame(
		ComposeFrame &frame,
		not_null<QWidget*> widget,
		QRect capsule) {''')
_place(
    SPEED,
    SNOWFALL,
    r'''		q.setCompositionMode(QPainter::CompositionMode_DestinationOut);
		q.setBrush(QColor(0, 0, 0));
		q.drawRoundedRect(shape, radius, radius);
	}
	frame.image = std::move(image);''',
    r'''		q.setCompositionMode(QPainter::CompositionMode_DestinationOut);
		q.setBrush(QColor(0, 0, 0));
		q.drawRoundedRect(shape, radius, radius);

		// Batch 55: the rim was stroked on every paint of the capsule.
		q.setCompositionMode(QPainter::CompositionMode_SourceOver);
		q.setBrush(Qt::NoBrush);
		PaintComposeRim(q, capsule);
	}
	frame.image = std::move(image);''')
SPEED.append({
    'file': SNOWFALL,
    'find': r'''	p.drawImage(0, 0, _frame.image);
	PaintComposeRim(p, capsule);''',
    'replace': r'''	// Batch 55: the rim is in the frame.
	p.drawImage(0, 0, _frame.image);''',
    'count': 2,
})

# A slow glass is made less often than the list is scrolled, the bars
# are left alone when the messages under them are the same.
_place(
    SPEED,
    SNOWFALL,
    r'''	const not_null<Ui::ElasticScroll*> _scroll;
	GlassContent _content;
	int _inset = 0;
	bool _scheduled = false;
	rpl::lifetime _lifetime;''',
    r'''	const not_null<Ui::ElasticScroll*> _scroll;
	base::Timer _delayed;
	crl::time _started = 0;
	qint64 _spent = 0;
	GlassContent _content;
	int _inset = 0;
	bool _scheduled = false;
	rpl::lifetime _lifetime;''')
_place(
    SPEED,
    SNOWFALL,
    r''': _section(section)
, _scroll(scroll) {
	// The bars and the header are over the list now.''',
    r''': _section(section)
, _scroll(scroll)
, _delayed([=] { capture(); }) {
	// The bars and the header are over the list now.''')
_place(
    SPEED,
    SNOWFALL,
    r'''	_scheduled = true;
	crl::on_main(_scroll.get(), [=] {
		capture();
	});
}''',
    r'''	_scheduled = true;
	// Batch 55: when the glass took long the last time it is made again
	// later, the list itself is scrolled without the jerks then: the
	// glass takes a third of the time at most.
	const auto cost = crl::time((_spent + LiquidSpent()) / 1000000);
	const auto wait = (cost > kGlassBudget)
		? (_started + std::min(3 * cost, kGlassWaitMax) - crl::now())
		: crl::time(0);
	if (wait > 0) {
		_delayed.callOnce(wait);
		return;
	}
	crl::on_main(_scroll.get(), [=] {
		capture();
	});
}''')
_edit(
    SNOWFALL,
    r'''void GlassScroll::capture() {
	_scheduled = false;''',
    r'''void GlassScroll::capture() {
	_scheduled = false;
	// Batch 55: the time of the glass is counted, see schedule().
	auto timer = QElapsedTimer();
	timer.start();
	_started = crl::now();
	_spent = 0;
	LiquidSpent() = 0;''')
_place(
    SPEED,
    SNOWFALL,
    r'''	const auto margin = style::ConvertScale(kGlassBlurMargin);
	const auto local = QRect(
		0,
		0,
		_scroll->width(),
		std::min(_inset + margin, _scroll->height()));''',
    r'''	const auto before = _content;
	const auto margin = style::ConvertScale(kGlassBlurMargin);
	const auto local = QRect(
		0,
		0,
		_scroll->width(),
		std::min(_inset + margin, _scroll->height()));''')
_edit(
    SNOWFALL,
    r'''	captureBelow(inner, margin);
	++_content.revision;
	updateBars();''',
    r'''	captureBelow(inner, margin);
	// Batch 55: the same pictures as before, the bars stay as they are.
	const auto same = [](const QImage &a, const QImage &b) {
		return (a.isNull() && b.isNull())
			|| (!a.isNull()
				&& !b.isNull()
				&& (a.size() == b.size())
				&& (a.sizeInBytes() == b.sizeInBytes())
				&& (std::memcmp(
					a.constBits(),
					b.constBits(),
					size_t(a.sizeInBytes())) == 0));
	};
	if ((before.rect == _content.rect)
		&& (before.belowRect == _content.belowRect)
		&& same(before.image, _content.image)
		&& same(before.below, _content.below)) {
		_spent = timer.nsecsElapsed();
		return;
	}
	++_content.revision;
	updateBars();
	_spent = timer.nsecsElapsed();''')

# The frost of a window: QImage::scaled() took three times longer.
_place(
    SPEED,
    SHEET,
    r'''#include "telewhite_liquid.h"

#include <QtCore/QCoreApplication>''',
    r'''#include "telewhite_liquid.h"
#include "telewhite_liquid_fast.h"

#include <QtCore/QCoreApplication>''')
_place(
    SPEED,
    SHEET,
    r'''	auto result = reduced.scaled(
		source.size(),
		Qt::IgnoreAspectRatio,
		Qt::SmoothTransformation);
	if (result.format() != QImage::Format_ARGB32_Premultiplied) {
		result = result.convertToFormat(
			QImage::Format_ARGB32_Premultiplied);
	}
	result.setDevicePixelRatio(ratio);
	return result;''',
    r'''	// Batch 55: QImage::scaled() took three times longer.
	auto result = LiquidStretch(reduced, source.size());
	if (result.isNull()) {
		return QImage();
	}
	result.setDevicePixelRatio(ratio);
	return result;''')
_place(
    SPEED,
    SHEET,
    r'''	auto result = LiquidBody(
		back,
		back,
		island,
		radius,
		LiquidBodyColor(body, dark),
		look,
		line);
	if (result.isNull()) {
		return back;
	}''',
    r'''	// Batch 55: the same glass, made faster.
	auto backdrop = LiquidBackdrop();
	backdrop.image = back;
	auto result = LiquidFastBody(
		backdrop,
		size,
		ratio,
		island,
		radius,
		LiquidBodyColor(body, dark),
		look,
		line);
	if (result.isNull()) {
		return back;
	}''')

BUTTONS = 'Telegram/lib_ui/ui/widgets/buttons.cpp'
HISTORY = 'Telegram/SourceFiles/history/history_widget.cpp'

CAPSULE = []

# The capsule is shown for a button that is shown instead of the field.
_place(
    CAPSULE,
    SNOWFALL,
    r'''#include "ui/style/style_core_scale.h"
#include "ui/widgets/elastic_scroll.h"''',
    r'''#include "ui/style/style_core_scale.h"
#include "ui/widgets/buttons.h"
#include "ui/widgets/elastic_scroll.h"''')
_place(
    CAPSULE,
    SNOWFALL,
    r'''	void ensureField();
	void refresh();
	[[nodiscard]] bool shouldPaint() const;
	[[nodiscard]] QRect capsuleRect() const;

	const not_null<Ui::RpWidget*> _owner;''',
    r'''	void ensureField();
	void watchButtons();
	void markButtons();
	void refresh();
	[[nodiscard]] bool buttonShown() const;
	[[nodiscard]] bool shouldPaint() const;
	[[nodiscard]] QRect capsuleRect() const;

	const not_null<Ui::RpWidget*> _owner;
	std::vector<QPointer<Ui::FlatButton>> _buttons;''')
_place(
    CAPSULE,
    SNOWFALL,
    r'''	hide();

	ensureField();

	std::move(
		scrollGeometry''',
    r'''	hide();

	ensureField();
	watchButtons();

	std::move(
		scrollGeometry''')
_place(
    CAPSULE,
    SNOWFALL,
    r'''	const auto wanted = Enabled(Mod::GlassUi)
		&& input
		&& !input->isHidden()
		&& !_scroll.isEmpty()
		&& (top > 0)
		&& (bottom - top >= style::ConvertScale(kComposeMinHeight));
	if (!wanted) {
		if (!isHidden()) {
			hide();
		}
		return;
	}
	setGeometry(0, top, _owner->width(), bottom - top);
	if (isHidden()) {
		show();
	}
	lower();
	update();
}''',
    r'''	const auto wanted = Enabled(Mod::GlassUi)
		&& ((input && !input->isHidden()) || buttonShown())
		&& !_scroll.isEmpty()
		&& (top > 0)
		&& (bottom - top >= style::ConvertScale(kComposeMinHeight));
	if (!wanted) {
		if (!isHidden()) {
			hide();
		}
		markButtons();
		return;
	}
	setGeometry(0, top, _owner->width(), bottom - top);
	if (isHidden()) {
		show();
	}
	lower();
	markButtons();
	update();
}

// Batch 55: "Mute", "Join", "Start", "Unblock" are shown under a chat
// instead of the field, they lie on the same glass capsule. The chat
// paints the glass, the button paints its text only.
void ComposeGlass::watchButtons() {
	for (const auto child : _owner->children()) {
		const auto button = dynamic_cast<Ui::FlatButton*>(child);
		if (!button) {
			continue;
		}
		_buttons.push_back(button);
		rpl::merge(
			button->shownValue() | rpl::skip(1) | rpl::to_empty,
			button->geometryValue() | rpl::skip(1) | rpl::to_empty
		) | rpl::on_next([=] {
			refresh();
		}, lifetime());
	}
}

bool ComposeGlass::buttonShown() const {
	for (const auto &button : _buttons) {
		if (button && !button->isHidden()) {
			return true;
		}
	}
	return false;
}

void ComposeGlass::markButtons() {
	const auto capsule = (!isHidden() && buttonShown() && shouldPaint())
		? capsuleRect()
		: QRect();
	for (const auto &button : _buttons) {
		if (!button) {
			continue;
		}
		const auto local = capsule.isEmpty()
			? QRect()
			: capsule.translated(pos() - button->pos());
		if (button->property("telewhiteGlassCapsule").toRect() == local) {
			continue;
		}
		button->setProperty(
			"telewhiteGlassCapsule",
			local.isEmpty() ? QVariant() : QVariant(local));
		button->setProperty(
			"telewhiteGlassRadius",
			double(ComposeRadius(capsule)));
		button->update();
	}
}''')
_place(
    CAPSULE,
    SNOWFALL,
    r'''bool ComposeGlass::shouldPaint() const {
	const auto input = _field.data();
	return Enabled(Mod::GlassUi) && input && !input->isHidden();
}''',
    r'''bool ComposeGlass::shouldPaint() const {
	const auto input = _field.data();
	return Enabled(Mod::GlassUi)
		&& ((input && !input->isHidden()) || buttonShown());
}''')

# The chat paints the glass of the capsule under such a button.
_place(
    CAPSULE,
    HISTORY,
    r'''			if (!isSearching()) {
				drawField(p, clip);
			}
		}
	} else {''',
    r'''			if (!isSearching()) {
				drawField(p, clip);
			}
		} else {
			// Telewhite, batch 55: the glass capsule under a button that
			// is shown instead of the field: "Mute", "Join", "Start".
			[[maybe_unused]] const auto telewhiteCapsule
				= Telewhite::PaintComposeBody(this, p);
		}
	} else {''')

# The button paints no background of its own on the capsule.
_place(
    CAPSULE,
    BUTTONS,
    r'''	const auto inner = QRect(0, height() - _st.height, width(), _st.height);
	p.fillRect(inner, isOver() ? _st.overBgColor : _st.bgColor);

	paintRipple(p, 0, 0);

	p.setFont(isOver() ? _st.overFont : _st.font);''',
    r'''	const auto inner = QRect(0, height() - _st.height, width(), _st.height);
	// Telewhite, batch 55: a button on a glass capsule (under a chat:
	// "Mute", "Join", "Start") paints no background of its own, the
	// capsule is in the properties, see telewhite_patch_batch55.py.
	const auto telewhiteCapsule = property(
		"telewhiteGlassCapsule").toRect();
	if (telewhiteCapsule.isEmpty()) {
		p.fillRect(inner, isOver() ? _st.overBgColor : _st.bgColor);

		paintRipple(p, 0, 0);
	} else {
		const auto telewhiteRadius = property(
			"telewhiteGlassRadius").toDouble();
		auto telewhiteShape = QPainterPath();
		telewhiteShape.addRoundedRect(
			QRectF(telewhiteCapsule),
			telewhiteRadius,
			telewhiteRadius);
		p.save();
		p.setRenderHint(QPainter::Antialiasing);
		p.setClipPath(telewhiteShape);
		if (isOver()) {
			p.fillRect(
				telewhiteCapsule,
				(_st.bgColor->c.lightnessF() < 0.5)
					? QColor(255, 255, 255, 14)
					: QColor(0, 0, 0, 10));
		}
		paintRipple(p, 0, 0);
		p.restore();
	}

	p.setFont(isOver() ? _st.overFont : _st.font);''')

# QPainterPath is not seen in buttons.cpp otherwise.
CAPSULE.append({
    'file': BUTTONS,
    'find': r'''#include "ui/widgets/buttons.h"''',
    'replace': r'''#include "ui/widgets/buttons.h"

#include <QtGui/QPainterPath>''',
})

FEATURES = [
    {
        'id': 'glass-speed',
        'title': 'the glass of a chat is made several times faster',
        'pieces': SPEED,
    },
    {
        'id': 'glass-bottom-button',
        'title': 'the button under a chat lies on the glass capsule',
        'pieces': CAPSULE,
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
