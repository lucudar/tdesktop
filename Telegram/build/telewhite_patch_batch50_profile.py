'''
This file is part of Telewhite, a fork of Telegram Desktop.

For license and copyright information please follow this link:
https://github.com/telegramdesktop/tdesktop/blob/master/LEGAL

Batch 50, the glass profile with the blurred userpic in a dark theme.
The colors of the userpic were dimmed and lay over the whole page as a
flat dark film. Now they are bright behind the header and melt into a
faint tone below it, the page and the cards are close to the theme. The
header gets the color behind it, so its texts and buttons are chosen as
for a profile with a color of its own.
See telewhite_patch.py for the format and docs/TELEWHITE_BATCH_50.md.
'''
import os
import sys

import telewhite_patch
import telewhite_patch_batch50
from telewhite_patch_batch48 import _edit, _place

LIQUID = 'Telegram/SourceFiles/telewhite/telewhite_liquid.h'
TOP_BAR = 'Telegram/SourceFiles/info/profile/info_profile_top_bar.cpp'
TWEAKS = 'Telegram/SourceFiles/telewhite/telewhite_tweaks.cpp'
TWEAKS_H = 'Telegram/SourceFiles/telewhite/telewhite_tweaks.h'

GLOW = []

# The picture of the backdrop.
_place(
    GLOW,
    LIQUID,
    r'''[[nodiscard]] inline QImage LiquidAmbient(
		const QImage &picture,
		QSize size,
		double ratio,
		bool dark) {
	constexpr auto kSeed = 32;''',
    r'''// Batch 50: how bright the ambient of a dark theme is at the row, one
// behind the header, zero from 1.7 of its height. The header is the part
// of the height of the page it takes.
[[nodiscard]] inline double LiquidAmbientGlow(double down, double header) {
	if (header <= 0.) {
		return 0.;
	}
	const auto from = header * 0.7;
	const auto till = header * 1.7;
	const auto part = std::clamp((down - from) / (till - from), 0., 1.);
	return 1. - part * part * (3. - 2. * part);
}

// Batch 50: the color of the ambient behind the header in a dark theme,
// over the color of the page. The texts of the header are chosen by it.
[[nodiscard]] inline QColor LiquidAmbientEdge(
		const QImage &picture,
		QColor page) {
	constexpr auto kSeed = 32;
	if (picture.isNull()) {
		return page;
	}
	auto seed = QImage(kSeed, kSeed, QImage::Format_ARGB32_Premultiplied);
	seed.fill(QColor(40, 40, 44));
	{
		auto p = QPainter(&seed);
		p.setRenderHint(QPainter::SmoothPixmapTransform);
		p.drawImage(QRect(0, 0, kSeed, kSeed), picture);
	}
	// The colorful parts of the picture weigh more than the gray ones.
	auto red = 0.;
	auto green = 0.;
	auto blue = 0.;
	auto weights = 0.;
	for (auto y = 0; y != kSeed; ++y) {
		const auto row = reinterpret_cast<const quint32*>(
			seed.constScanLine(y));
		for (auto x = 0; x != kSeed; ++x) {
			const auto pixel = row[x];
			const auto r = double((pixel >> 16) & 0xFFU) / 255.;
			const auto g = double((pixel >> 8) & 0xFFU) / 255.;
			const auto b = double(pixel & 0xFFU) / 255.;
			const auto weight = 0.05
				+ std::max({ r, g, b })
				- std::min({ r, g, b });
			red += r * weight;
			green += g * weight;
			blue += b * weight;
			weights += weight;
		}
	}
	red /= weights;
	green /= weights;
	blue /= weights;
	const auto gray = red * 0.299 + green * 0.587 + blue * 0.114;
	const auto vivid = [&](double value) {
		return std::clamp(gray + (value - gray) * 2.2, 0., 1.);
	};
	red = vivid(red);
	green = vivid(green);
	blue = vivid(blue);
	const auto chroma = std::max({ red, green, blue })
		- std::min({ red, green, blue });
	const auto opacity = 0.92 * std::clamp(0.5 + 1.5 * chroma, 0.5, 1.);
	const auto bright = red * 0.299 + green * 0.587 + blue * 0.114;
	const auto wanted = std::clamp(bright * 0.95, 0.1, 0.34);
	const auto change = std::min(wanted / std::max(bright, 0.04), 3.);
	const auto channel = [&](double value, int under) {
		return std::clamp(
			int(std::lround(std::min(value * change, 1.) * opacity * 255.
				+ under * (1. - opacity))),
			0,
			255);
	};
	return QColor(
		channel(red, page.red()),
		channel(green, page.green()),
		channel(blue, page.blue()));
}

[[nodiscard]] inline QImage LiquidAmbient(
		const QImage &picture,
		QSize size,
		double ratio,
		bool dark,
		double header = 0.) {
	constexpr auto kSeed = 32;''')
_place(
    GLOW,
    LIQUID,
    r'''		const auto fading = (dark ? 0.62 : 0.6) * (1. - 0.45 * down);''',
    r'''		// Batch 50: in a dark theme the colors are bright behind the
		// header and melt into a faint tone below it, they were dimmed
		// and lay over the whole page as a flat film.
		const auto lit = dark && (header > 0.);
		const auto glow = lit ? LiquidAmbientGlow(down, header) : 0.;
		const auto fading = lit
			? (0.24 + 0.68 * glow)
			: ((dark ? 0.62 : 0.6) * (1. - 0.45 * down));''')
_place(
    GLOW,
    LIQUID,
    r'''				const auto wanted = std::clamp(bright * 0.62, 0.07, 0.22);''',
    r'''				const auto side = (width > 1)
					? std::abs(2. * x / double(width - 1) - 1.)
					: 0.;
				const auto wanted = std::clamp(
					bright * (0.62 + 0.33 * glow),
					0.07 + 0.03 * glow,
					0.22 + 0.12 * glow) * (1. - 0.2 * side * side * glow);''')

# The backdrop of the profile.
_place(
    GLOW,
    TWEAKS,
    r'''	void prepareTint(QSize size, bool dark);''',
    r'''	void prepareTint(QSize size, bool dark);

	// Batch 50: the color behind the header for its texts, only of the
	// blurred userpic in a dark theme.
	[[nodiscard]] std::optional<QColor> edge();
	[[nodiscard]] rpl::producer<> edgeChanges() const;''')
_place(
    GLOW,
    TWEAKS,
    r'''	int _tintBottom = 0;''',
    r'''	int _tintBottom = 0;
	InMemoryKey _edgeKey;
	rpl::event_stream<> _edgeChanges;''')
_place(
    GLOW,
    TWEAKS,
    r'''		if (!tinted() && (_peer->userpicUniqueKey(_view) != _key)) {
			_root->update();
		}''',
    r'''		const auto key = _peer->userpicUniqueKey(_view);
		if (!tinted() && (key != _key)) {
			_root->update();
		}
		if (key != _edgeKey) {
			_edgeKey = key;
			_edgeChanges.fire({});
		}''')
_place(
    GLOW,
    TWEAKS,
    r'''			style::DevicePixelRatio(),
			dark);
	}
	return _image;''',
    r'''			style::DevicePixelRatio(),
			dark,
			(_tintBottom > 0)
				? std::clamp(_tintBottom / double(size.height()), 0., 1.)
				: 0.);
	}
	return _image;''')
_place(
    GLOW,
    TWEAKS,
    r'''	_tintPage = QImage();
	_tintCard = QImage();
	_root->update();''',
    r'''	_tintPage = QImage();
	_tintCard = QImage();
	_image = QImage();
	_root->update();''')
_place(
    GLOW,
    TWEAKS,
    r'''	return tinted() ? _tintCard : page;
}''',
    r'''	return tinted() ? _tintCard : page;
}

std::optional<QColor> ProfileBackdrop::edge() {
	_edgeKey = _peer->userpicUniqueKey(_view);
	if (tinted() || (st::windowBg->c.lightnessF() >= 0.5)) {
		return std::nullopt;
	}
	return LiquidAmbientEdge(
		PeerData::GenerateUserpicImage(
			_peer,
			_view,
			kProfileBackdropPicture,
			0),
		GlassProfilePage());
}

rpl::producer<> ProfileBackdrop::edgeChanges() const {
	return _edgeChanges.events();
}''')
_place(
    GLOW,
    TWEAKS,
    r'''	return place.backdrop && place.backdrop->tinted();
}''',
    r'''	return place.backdrop && place.backdrop->tinted();
}

std::optional<QColor> ProfileBackdropEdge(not_null<const QWidget*> widget) {
	if (!ProfileBlurShown()) {
		return std::nullopt;
	} else if (const auto backdrop = LookupProfileBackdrop(widget)) {
		return backdrop->edge();
	}
	return std::nullopt;
}

rpl::producer<> ProfileBackdropEdgeChanges(
		not_null<const QWidget*> widget) {
	if (const auto backdrop = LookupProfileBackdrop(widget)) {
		return backdrop->edgeChanges();
	}
	return rpl::never<rpl::empty_value>();
}''')
_place(
    GLOW,
    TWEAKS_H,
    r'''[[nodiscard]] bool ProfileBackdropTinted(not_null<const QWidget*> widget);''',
    r'''[[nodiscard]] bool ProfileBackdropTinted(not_null<const QWidget*> widget);

// Batch 50: the color of the blurred userpic behind the header in a
// dark theme, the header picks its texts and buttons by it. The changes
// come when the userpic is loaded.
[[nodiscard]] std::optional<QColor> ProfileBackdropEdge(
	not_null<const QWidget*> widget);
[[nodiscard]] rpl::producer<> ProfileBackdropEdgeChanges(
	not_null<const QWidget*> widget);''')

# The header: it tells its height and takes the color behind it.
_place(
    GLOW,
    TOP_BAR,
    r'''		Telewhite::SetProfileBackdropTint(this, QColor(), QColor(), 0);''',
    r'''		Telewhite::SetProfileBackdropTint(
			this,
			QColor(),
			QColor(),
			st::infoProfileTopBarHeightMax);''')
_place(
    GLOW,
    TOP_BAR,
    r'''		? std::optional<QColor>(colorProfile->bg.front())
		: std::nullopt);
}''',
    r'''		? std::optional<QColor>(colorProfile->bg.front())
		: Telewhite::ProfileBackdropEdge(this));
}''')
_place(
    GLOW,
    TOP_BAR,
    r'''		} else {
			updateCollectibleStatus();
		}
	}, lifetime());''',
    r'''		} else {
			updateCollectibleStatus();
		}
	}, lifetime());

	// Telewhite, batch 50: the userpic is loaded, the color behind the
	// header is another one. Only the colors are refreshed, the whole
	// status would drop the gifts pinned around the userpic.
	Telewhite::ProfileBackdropEdgeChanges(
		this
	) | rpl::on_next([=] {
		const auto colorProfile = effectiveColorProfile();
		if (!effectiveCollectible()
			&& (!colorProfile || colorProfile->bg.empty())) {
			adjustColors(Telewhite::ProfileBackdropEdge(this));
		}
	}, lifetime());''')

FEATURES = [
    {
        'id': 'profile-blur-glow',
        'title': 'the blurred userpic is bright behind the header',
        'pieces': GLOW,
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
