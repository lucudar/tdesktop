'''
This file is part of Telewhite, a fork of Telegram Desktop.

For license and copyright information please follow this link:
https://github.com/telegramdesktop/tdesktop/blob/master/LEGAL

Batch 51: after the screenshot of the members card of the build 61. In a
dark theme the blurred userpic was added over a card of the profile and
over its content as well: the card looked like a whitish film, the
userpics of the list in it were washed out. Now the cards of a dark
theme are solid as in Telegram for iOS. The color of the userpic stays
behind the header: it ends right under it, is boosted less and goes up
with the header when the profile is scrolled.
See telewhite_patch.py for the format and docs/TELEWHITE_BATCH_51.md.
'''
import os
import sys

import telewhite_patch
import telewhite_patch_batch50_profile
from telewhite_patch_batch48 import _edit, _place

LIQUID = 'Telegram/SourceFiles/telewhite/telewhite_liquid.h'
SETTINGS = 'Telegram/SourceFiles/telewhite/telewhite_settings.cpp'
TOP_BAR = 'Telegram/SourceFiles/info/profile/info_profile_top_bar.cpp'
TWEAKS = 'Telegram/SourceFiles/telewhite/telewhite_tweaks.cpp'
TWEAKS_H = 'Telegram/SourceFiles/telewhite/telewhite_tweaks.h'

HEADER = []

# The picture of the backdrop: the color ends under the header.
_edit(
    LIQUID,
    r'''// Batch 50: how bright the ambient of a dark theme is at the row, one
// behind the header, zero from 1.7 of its height. The header is the part
// of the height of the page it takes.
[[nodiscard]] inline double LiquidAmbientGlow(double down, double header) {
	if (header <= 0.) {
		return 0.;
	}
	const auto from = header * 0.7;
	const auto till = header * 1.7;''',
    r'''// Batch 51: in a dark theme the color of the userpic is behind the header
// only, as the color of a profile in Telegram for iOS: full down to
// kLiquidGlowFrom of the header, gone at kLiquidGlowTill of it. Behind
// the header the colors are boosted less than in the dim backdrop, with
// the same boost a letter userpic gave an acid header.
inline constexpr auto kLiquidGlowFrom = 0.92;
inline constexpr auto kLiquidGlowTill = 1.32;
inline constexpr auto kLiquidGlowOpacity = 0.92;
inline constexpr auto kLiquidVivid = 2.2;
inline constexpr auto kLiquidGlowVivid = 1.5;

// Batch 50: how bright the ambient of a dark theme is at the row, one
// behind the header, zero under it. The header is the part of the height
// of the page it takes.
[[nodiscard]] inline double LiquidAmbientGlow(double down, double header) {
	if (header <= 0.) {
		return 0.;
	}
	const auto from = header * kLiquidGlowFrom;
	const auto till = header * kLiquidGlowTill;''')
_edit(
    LIQUID,
    r'''		return std::clamp(gray + (value - gray) * 2.2, 0., 1.);''',
    r'''		return std::clamp(
			gray + (value - gray) * kLiquidGlowVivid,
			0.,
			1.);''')
_edit(
    LIQUID,
    r'''	const auto opacity = 0.92 * std::clamp(0.5 + 1.5 * chroma, 0.5, 1.);''',
    r'''	const auto opacity = kLiquidGlowOpacity
		* std::clamp(0.5 + 1.5 * chroma, 0.5, 1.);''')
_edit(
    LIQUID,
    r'''		// Batch 50: in a dark theme the colors are bright behind the
		// header and melt into a faint tone below it, they were dimmed
		// and lay over the whole page as a flat film.
		const auto lit = dark && (header > 0.);
		const auto glow = lit ? LiquidAmbientGlow(down, header) : 0.;
		const auto fading = lit
			? (0.24 + 0.68 * glow)
			: ((dark ? 0.62 : 0.6) * (1. - 0.45 * down));''',
    r'''		// Batch 50: in a dark theme the colors are bright behind the
		// header, they were dimmed and lay over the whole page as a flat
		// film. Batch 51: under the header they are gone, the page there
		// is of the theme.
		const auto lit = dark && (header > 0.);
		const auto glow = lit ? LiquidAmbientGlow(down, header) : 0.;
		const auto fading = lit
			? (kLiquidGlowOpacity * glow)
			: ((dark ? 0.62 : 0.6) * (1. - 0.45 * down));''')
_place(
    HEADER,
    LIQUID,
    r'''				return std::clamp(gray + (value - gray) * 2.2, 0., 1.);
			};
			red = vivid(red);
			green = vivid(green);
			blue = vivid(blue);
			// A gray picture gives a weak backdrop, a colorful one - a full.''',
    r'''				// Batch 51: behind the header the colors are boosted less.
				const auto boost = kLiquidVivid
					- (kLiquidVivid - kLiquidGlowVivid) * glow;
				return std::clamp(gray + (value - gray) * boost, 0., 1.);
			};
			red = vivid(red);
			green = vivid(green);
			blue = vivid(blue);
			// A gray picture gives a weak backdrop, a colorful one - a full.''')

# The backdrop of the profile: no tint for the cards of a dark theme,
# the picture follows the header.
_edit(
    TWEAKS,
    r'''	[[nodiscard]] std::optional<QColor> edge();
	[[nodiscard]] rpl::producer<> edgeChanges() const;''',
    r'''	[[nodiscard]] std::optional<QColor> edge();
	[[nodiscard]] rpl::producer<> edgeChanges() const;

	// Batch 51: the height of the header of the profile, the full one
	// and the one it has now. In a dark theme the blurred userpic is
	// behind the header only and goes up with it on scrolling.
	void setHeader(int full, int now);
	[[nodiscard]] int shift() const;''')
_edit(
    TWEAKS,
    r'''	InMemoryKey _edgeKey;
	rpl::event_stream<> _edgeChanges;''',
    r'''	InMemoryKey _edgeKey;
	rpl::event_stream<> _edgeChanges;
	int _headerFull = 0;
	int _headerShift = 0;
	QImage _noCard;''')
_edit(
    TWEAKS,
    r'''			(_tintBottom > 0)
				? std::clamp(_tintBottom / double(size.height()), 0., 1.)
				: 0.);''',
    r'''			std::clamp(
				((_headerFull > 0) ? _headerFull : _tintBottom)
					/ double(size.height()),
				0.,
				1.));''')
_edit(
    TWEAKS,
    r'''	return tinted() ? _tintCard : page;''',
    r'''	// Batch 51: in a dark theme the cards are solid as in Telegram for
	// iOS. The blurred userpic was added over a card and over its
	// content as well, the userpics of a list in it were washed out.
	if (tinted()) {
		return _tintCard;
	} else if (st::windowBg->c.lightnessF() < 0.5) {
		return _noCard;
	}
	return page;''')
_edit(
    TWEAKS,
    r'''rpl::producer<> ProfileBackdrop::edgeChanges() const {
	return _edgeChanges.events();
}''',
    r'''rpl::producer<> ProfileBackdrop::edgeChanges() const {
	return _edgeChanges.events();
}

void ProfileBackdrop::setHeader(int full, int now) {
	const auto up = std::clamp(full - now, 0, std::max(full, 0));
	if ((_headerFull == full) && (_headerShift == up)) {
		return;
	}
	if (_headerFull != full) {
		_headerFull = full;
		_image = QImage();
	}
	_headerShift = up;
	_root->update();
}

int ProfileBackdrop::shift() const {
	// The picture of a light theme and the color of a profile go on to
	// the bottom of the page, they stay where they are.
	return (tinted() || (st::windowBg->c.lightnessF() >= 0.5))
		? 0
		: _headerShift;
}''')
_edit(
    TWEAKS,
    r'''				return { found, widget->mapTo(parent, QPoint()) };''',
    r'''				return {
					found,
					(widget->mapTo(parent, QPoint())
						+ QPoint(0, found->shift())),
				};''')
_edit(
    TWEAKS,
    r'''	return rpl::never<rpl::empty_value>();
}''',
    r'''	return rpl::never<rpl::empty_value>();
}

void SetProfileBackdropHeader(
		not_null<const QWidget*> widget,
		int full,
		int now) {
	if (const auto backdrop = LookupProfileBackdrop(widget)) {
		backdrop->setHeader(full, now);
	}
}''')
_edit(
    TWEAKS,
    r'''	// Batch 48: over the color of the profile the cards have a
	// lighter tint of their own, the page in the corners stays as is.''',
    r'''	// Batch 48: over the color of the profile the cards have a
	// lighter tint of their own, the page in the corners stays as is.
	// Batch 51: no tint from the blurred userpic in a dark theme.''')
_edit(
    TWEAKS_H,
    r'''[[nodiscard]] rpl::producer<> ProfileBackdropEdgeChanges(
	not_null<const QWidget*> widget);''',
    r'''[[nodiscard]] rpl::producer<> ProfileBackdropEdgeChanges(
	not_null<const QWidget*> widget);

// Batch 51: the full height of the header of the profile and the height
// it has now, the blurred userpic of a dark theme follows the header.
void SetProfileBackdropHeader(
	not_null<const QWidget*> widget,
	int full,
	int now);''')

# The header tells its height.
_edit(
    TOP_BAR,
    r'''			adjustColors(Telewhite::ProfileBackdropEdge(this));
		}
	}, lifetime());''',
    r'''			adjustColors(Telewhite::ProfileBackdropEdge(this));
		}
	}, lifetime());

	// Telewhite, batch 51: in a dark theme the color of the blurred
	// userpic is behind the header only and follows it when the profile
	// is scrolled.
	heightValue(
	) | rpl::on_next([=](int now) {
		Telewhite::SetProfileBackdropHeader(this, maximumHeight(), now);
	}, lifetime());''')

# The description of the mod.
_edit(
    SETTINGS,
    r'''	profileBlur.about = u"За карточками стеклянного профиля лежит аватарка, размытая до цветных пятен, и карточки окрашиваются её цветами, как стекло. Работает вместе со «Стеклянным профилем»."_q;''',
    r'''	profileBlur.about = u"Цвет аватарки на\u00A0фоне стеклянного профиля. В\u00A0тёмной теме он\u00A0светится за\u00A0шапкой, как цвет профиля в\u00A0Telegram для iPhone, и\u00A0уходит вверх вместе с\u00A0ней при прокрутке; карточки остаются тёмными, их\u00A0содержимое не\u00A0перекрашивается. В\u00A0светлой теме за\u00A0всей страницей лежат мягкие цветные пятна, карточки слегка окрашиваются ими. Работает вместе со\u00A0«Стеклянным профилем»."_q;''')

# The build 63 of the batch 50 failed in this file: the rows of the
# translation settings use LanguageId by value, the headers of the boxes
# only declare it.
_edit(
    SETTINGS,
    r'''#include "boxes/translate_box.h"
#include "ui/boxes/choose_font_box.h"
#include "ui/boxes/choose_language_box.h"''',
    r'''#include "boxes/translate_box.h"
#include "spellcheck/spellcheck_types.h"
#include "ui/boxes/choose_font_box.h"
#include "ui/boxes/choose_language_box.h"''')

FEATURES = [
    {
        'id': 'profile-blur-header',
        'title': 'the color of the blurred userpic stays in the header',
        'pieces': HEADER,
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
