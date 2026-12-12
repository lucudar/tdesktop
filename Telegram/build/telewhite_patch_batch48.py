'''
This file is part of Telewhite, a fork of Telegram Desktop.

For license and copyright information please follow this link:
https://github.com/telegramdesktop/tdesktop/blob/master/LEGAL

Batch 48: fixes after the builds 58 and 59. The line of the pinned
messages stays inside its glass island. The icons of the round buttons
in the profile header are sharp. The page of the glass profile goes on
till the bottom of its layer, there was a white strip. The color of a
profile (a profile color or the backdrop of a gift) goes on over the
whole page, a toggle of its own, on by default. The header of the
profile collapses as on iPhone: the userpic shrinks to the top and
fades out, the name and the status stay in the center.
See telewhite_patch.py for the format and docs/TELEWHITE_BATCH_48.md.
'''
import os
import re
import sys

import telewhite_patch
import telewhite_patch_more
import telewhite_patch_batch32
import telewhite_patch_batch33
import telewhite_patch_batch34
import telewhite_patch_batch35
import telewhite_patch_batch36
import telewhite_patch_batch37
import telewhite_patch_batch38
import telewhite_patch_batch39
import telewhite_patch_batch40
import telewhite_patch_batch41
import telewhite_patch_batch42
import telewhite_patch_batch43
import telewhite_patch_batch44
import telewhite_patch_batch45
import telewhite_patch_batch46
import telewhite_patch_batch47

BAR = 'Telegram/SourceFiles/ui/chat/message_bar.cpp'
LAYER = 'Telegram/SourceFiles/info/info_layer_widget.cpp'
TOP_BAR = 'Telegram/SourceFiles/info/profile/info_profile_top_bar.cpp'
BUTTON = 'Telegram/SourceFiles/info/profile/info_profile_top_bar_action_button.cpp'
MODS = 'Telegram/SourceFiles/telewhite/telewhite_mods.cpp'
MODS_H = 'Telegram/SourceFiles/telewhite/telewhite_mods.h'
SETTINGS = 'Telegram/SourceFiles/telewhite/telewhite_settings.cpp'
TWEAKS = 'Telegram/SourceFiles/telewhite/telewhite_tweaks.cpp'
TWEAKS_H = 'Telegram/SourceFiles/telewhite/telewhite_tweaks.h'


def _places(path, old):
    '''The places of the text in what the older pieces put into the file.
    Spaces and line breaks of the text don't matter.'''
    pattern = r'\s+'.join(re.escape(part) for part in old.split())
    result = []
    for feature in telewhite_patch.FEATURES:
        for piece in feature['pieces']:
            if piece['file'] == path:
                for match in re.finditer(pattern, piece['replace']):
                    result.append((piece, match))
    return result


def _edit(path, old, new):
    '''Changes the text an older piece puts into the file.'''
    found = _places(path, old)
    if len(found) != 1:
        raise RuntimeError(
            'Telewhite batch 48: %d places to edit in %s: %s'
            % (len(found), path, old[:60]))
    piece, match = found[0]
    piece['replace'] = (piece['replace'][:match.start()]
        + new
        + piece['replace'][match.end():])


def _place(pieces, path, old, new):
    '''Changes the text of an older piece or, when the text is of the
    file itself, adds a piece of this batch.'''
    if _places(path, old):
        _edit(path, old, new)
    else:
        pieces.append({'file': path, 'find': old, 'replace': new})


# The mod: the color of a profile over its page is on by default and
# isn't counted in the banner of the mods.
_edit(
    MODS_H,
    r'''NewsFeed, // The posts of the channels in one feed.''',
    r'''NewsFeed, // The posts of the channels in one feed.
	ProfileTint, // The color of a profile over its whole page.''')
_edit(
    MODS,
    r'''case Mod::NewsFeed: return "telewhite-news-feed";''',
    r'''case Mod::NewsFeed: return "telewhite-news-feed";
	case Mod::ProfileTint: return "telewhite-profile-tint";''')
_edit(
    MODS,
    r'''case Mod::NewsFeed:
	case Mod::UnlimitedSearch:''',
    r'''case Mod::NewsFeed:
	case Mod::ProfileTint:
	case Mod::UnlimitedSearch:''')
_edit(
    MODS,
    r'''case Mod::NewsFeed:
	case Mod::GlassUi: return false;''',
    r'''case Mod::NewsFeed:
	case Mod::ProfileTint:
	case Mod::GlassUi: return false;''')

# The settings: a toggle under "The profile as on iPhone".
_edit(
    SETTINGS,
    r'''AddToggle(builder, std::move(profileIos));''',
    r'''AddToggle(builder, std::move(profileIos));
	auto profileTint = ModToggleText(
		u"telewhite/design/profile-tint"_q,
		u"Цвет профиля на всю страницу"_q,
		Mod::ProfileTint,
		Scene::GlassProfile,
		{ u"профиль"_q, u"цвет"_q, u"фон"_q, u"подарок"_q, u"tint"_q });
	profileTint.sub = true;
	profileTint.preview = false;
	profileTint.about = u"Если у\u00A0человека свой цвет профиля или фон от\u00A0подарка, этот цвет идёт под всей страницей: у\u00A0шапки в\u00A0полную силу, ниже мягким тоном, карточки лежат поверх светлее. Профиль без своего цвета выглядит как раньше. Работает вместе со\u00A0«Стеклянным профилем», применится при следующем открытии профиля."_q;
	profileTint.shown = EnabledValue(Mod::GlassUi);
	AddToggle(builder, std::move(profileTint));''')

# The round buttons of the header: the icon keeps its own size and
# stands on whole pixels, scaled down to 0.87 it was jagged.
_edit(
    BUTTON,
    r'''const auto telewhiteScale = iconScale
			* (telewhiteIos ? Telewhite::kIosActionIconScale : 1.);
		p.scale(telewhiteScale, telewhiteScale);''',
    r'''// Telewhite, batch 48: the icon keeps its own size, a scaled
		// down one was jagged. While the header collapses it is smoothed.
		if (iconScale < 1.) {
			p.setRenderHint(QPainter::SmoothPixmapTransform);
		}
		p.scale(iconScale, iconScale);''')
_edit(
    BUTTON,
    r'''? ((telewhiteShape.height() - iconSize) / 2.)''',
    r'''? float64((telewhiteShape.height() - iconSize) / 2)''')

# The backdrop of the glass profile: the color of the header instead of
# the blurred userpic, the page and a lighter tint for the cards.
_edit(
    TWEAKS,
    r'''[[nodiscard]] const QImage &image();''',
    r'''[[nodiscard]] const QImage &image();

	// Batch 48: the color of the header instead of the userpic, the
	// page and the lighter tint for the cards.
	[[nodiscard]] const QImage &card();
	[[nodiscard]] bool tinted() const;
	void setTint(QColor center, QColor edge, int headerBottom);
	void prepareTint(QSize size, bool dark);''')
_edit(
    TWEAKS,
    r'''InMemoryKey _key;''',
    r'''InMemoryKey _key;
	QColor _tintCenter;
	QColor _tintEdge;
	int _tintBottom = 0;
	QSize _tintSize;
	bool _tintDark = false;
	QImage _tintPage;
	QImage _tintCard;''')
_edit(
    TWEAKS,
    r'''if (_peer->userpicUniqueKey(_view) != _key) {''',
    r'''if (!tinted() && (_peer->userpicUniqueKey(_view) != _key)) {''')
_edit(
    TWEAKS,
    r'''const auto key = _peer->userpicUniqueKey(_view);''',
    r'''if (tinted()) {
		prepareTint(size, dark);
		return _tintPage;
	}
	const auto key = _peer->userpicUniqueKey(_view);''')
_edit(
    TWEAKS,
    r'''struct ProfileBackdropPlace {''',
    r'''bool ProfileBackdrop::tinted() const {
	return _tintEdge.isValid() && Enabled(Mod::ProfileTint);
}

void ProfileBackdrop::setTint(QColor center, QColor edge, int headerBottom) {
	if ((_tintCenter == center)
		&& (_tintEdge == edge)
		&& (_tintBottom == headerBottom)) {
		return;
	}
	_tintCenter = center;
	_tintEdge = edge;
	_tintBottom = headerBottom;
	_tintPage = QImage();
	_tintCard = QImage();
	_root->update();
}

void ProfileBackdrop::prepareTint(QSize size, bool dark) {
	if (!_tintPage.isNull() && (_tintSize == size) && (_tintDark == dark)) {
		return;
	}
	_tintSize = size;
	_tintDark = dark;
	auto images = ProfileTintAmbient(
		_tintCenter,
		_tintEdge,
		size,
		_tintBottom,
		style::DevicePixelRatio(),
		dark);
	_tintPage = std::move(images.page);
	_tintCard = std::move(images.card);
}

const QImage &ProfileBackdrop::card() {
	const auto &page = image();
	return tinted() ? _tintCard : page;
}

// The backdrop of the profile the widget is in, whatever the mods are.
[[nodiscard]] ProfileBackdrop *LookupProfileBackdrop(
		not_null<const QWidget*> widget) {
	const QWidget *parent = widget.get();
	for (; parent; parent = parent->parentWidget()) {
		if (parent->property(kProfileBackdropProperty).toBool()) {
			return dynamic_cast<ProfileBackdrop*>(
				parent->findChild<QObject*>(
					u"telewhiteProfileBackdrop"_q,
					Qt::FindDirectChildrenOnly));
		}
	}
	return nullptr;
}

struct ProfileBackdropPlace {''')
_edit(
    TWEAKS,
    r'''if (!ProfileBlurShown()) {''',
    r'''if (!GlassProfileShown()) {''')
_edit(
    TWEAKS,
    r'''return { found, widget->mapTo(parent, QPoint()) };''',
    r'''// Batch 48: the color of the header is shown without
				// the blurred userpic as well.
				if (!found->tinted() && !ProfileBlurShown()) {
					return {};
				}
				return { found, widget->mapTo(parent, QPoint()) };''')
_edit(
    TWEAKS,
    r'''LiquidCardTint(p, ambient, card, radius, place.origin, dark);''',
    r'''// Batch 48: over the color of the profile the cards have a
	// lighter tint of their own, the page in the corners stays as is.
	LiquidCardTint(
		p,
		place.backdrop ? place.backdrop->card() : QImage(),
		card,
		radius,
		place.origin,
		dark);''')

# The header melts into the color that goes on under it, the page color
# isn't mixed in between them.
_edit(
    TOP_BAR,
    r'''gradient.setColorAt(1., page);''',
    r'''gradient.setColorAt(
				1.,
				Telewhite::ProfileBackdropTinted(this) ? clear : page);''')

PROFILE = [
    {
        'file': TOP_BAR,
        'find': r'''	_solidBg = (colorProfile && colorProfile->bg.size() == 1)
		? std::make_optional(colorProfile->bg.front())
		: std::nullopt;''',
        'replace': r'''	_solidBg = (colorProfile && colorProfile->bg.size() == 1)
		? std::make_optional(colorProfile->bg.front())
		: std::nullopt;
	// Telewhite, batch 48: the color of the header goes on over the
	// whole page of the glass profile.
	if (collectible) {
		Telewhite::SetProfileBackdropTint(
			this,
			collectible->centerColor,
			collectible->edgeColor,
			st::infoProfileTopBarHeightMax);
	} else if (colorProfile && !colorProfile->bg.empty()) {
		Telewhite::SetProfileBackdropTint(
			this,
			colorProfile->bg.back(),
			colorProfile->bg.front(),
			st::infoProfileTopBarHeightMax);
	} else {
		Telewhite::SetProfileBackdropTint(this, QColor(), QColor(), 0);
	}''',
    },
    {
        'file': LAYER,
        'find': r'''#include "info/info_layer_widget.h"''',
        'replace': r'''#include "info/info_layer_widget.h"

#include "telewhite/telewhite_tweaks.h"''',
    },
    {
        'file': LAYER,
        'find': r'''			if (const auto rounding = _contentWrap->bottomSkipRounding()) {
				rounding->paint(p, rect(), RectPart::FullBottom);
			} else {''',
        'replace': r'''			if (Telewhite::PaintProfileLayerBottom(p, this, bottom, radius)) {
				// Telewhite, batch 48: the page of the glass profile goes
				// on till the bottom of the layer, there was a white strip.
			} else if (const auto rounding = _contentWrap->bottomSkipRounding()) {
				rounding->paint(p, rect(), RectPart::FullBottom);
			} else {''',
    },
    {
        'file': LAYER,
        'find': r'''		const auto rounding = _contentWrap->bottomSkipRounding();
		const auto &color = rounding ? rounding->color() : st::boxBg;
		p.fillRect(0, height() - radius, width(), radius, color);''',
        'replace': r'''		const auto telewhiteBottom = QRect(
			0,
			height() - radius,
			width(),
			radius);
		if (!Telewhite::PaintProfileLayerBottom(p, this, telewhiteBottom, 0)) {
			const auto rounding = _contentWrap->bottomSkipRounding();
			const auto &color = rounding ? rounding->color() : st::boxBg;
			p.fillRect(0, height() - radius, width(), radius, color);
		}''',
    },
]

_place(
    PROFILE,
    TWEAKS,
    r'''#include "ui/userpic_view.h"''',
    r'''#include "telewhite/telewhite_profile_tint.h"
#include "ui/userpic_view.h"''')
_place(
    PROFILE,
    TWEAKS_H,
    r'''void PaintProfileBackdropFade(
	QPainter &p,
	not_null<const QWidget*> widget,
	QRect rect);''',
    r'''void PaintProfileBackdropFade(
	QPainter &p,
	not_null<const QWidget*> widget,
	QRect rect);

// Batch 48, the color of a profile over its whole page. The header
// tells its colors and where it ends, the page goes on with them. The
// layer paints the page under its round bottom, false when it shows no
// glass profile.
void SetProfileBackdropTint(
	not_null<const QWidget*> widget,
	QColor center,
	QColor edge,
	int headerBottom);
[[nodiscard]] bool ProfileBackdropTinted(not_null<const QWidget*> widget);
bool PaintProfileLayerBottom(
	QPainter &p,
	not_null<const QWidget*> layer,
	QRect rect,
	int radius);''')
_place(
    PROFILE,
    TWEAKS,
    r'''bool GlassProfileShown() {''',
    r'''void SetProfileBackdropTint(
		not_null<const QWidget*> widget,
		QColor center,
		QColor edge,
		int headerBottom) {
	if (const auto backdrop = LookupProfileBackdrop(widget)) {
		backdrop->setTint(center, edge, headerBottom);
	}
}

bool ProfileBackdropTinted(not_null<const QWidget*> widget) {
	const auto place = FindProfileBackdrop(widget);
	return place.backdrop && place.backdrop->tinted();
}

bool PaintProfileLayerBottom(
		QPainter &p,
		not_null<const QWidget*> layer,
		QRect rect,
		int radius) {
	if (!GlassProfileShown() || rect.isEmpty()) {
		return false;
	}
	const auto backdrop = dynamic_cast<ProfileBackdrop*>(
		layer->findChild<QObject*>(u"telewhiteProfileBackdrop"_q));
	if (!backdrop) {
		return false;
	}
	p.save();
	if (radius > 0) {
		// Only the bottom corners of the layer are round here.
		auto shape = QPainterPath();
		shape.addRoundedRect(
			QRectF(rect).adjusted(0., -2. * radius, 0., 0.),
			radius,
			radius);
		p.setRenderHint(QPainter::Antialiasing);
		p.setClipPath(shape);
	}
	p.fillRect(rect, GlassProfilePage());
	if (backdrop->tinted() || ProfileBlurShown()) {
		// The last row of the backdrop goes on down.
		const auto &ambient = backdrop->image();
		if (!ambient.isNull()) {
			p.drawImage(
				QRectF(rect),
				ambient,
				QRectF(
					0.,
					ambient.height() - 1.,
					std::min(
						rect.width() * ambient.devicePixelRatio(),
						double(ambient.width())),
					1.));
		}
	}
	p.restore();
	return true;
}

bool GlassProfileShown() {''')

# The header while the profile is scrolled: the userpic shrinks to the
# top and fades out, the name and the status stay in the center.
COLLAPSE = []
_place(
    COLLAPSE,
    TOP_BAR,
    r'''	const auto y = anim::interpolate(minY, maxY, progressCurrent);
	return QRect(x, y, size, size);''',
    r'''	const auto y = anim::interpolate(minY, maxY, progressCurrent);
	if (Telewhite::IosProfileShown()) {
		// Telewhite, batch 48: as on iPhone the userpic shrinks to the
		// top above the name, the top edge doesn't cut it.
		return Telewhite::IosUserpicGeometry(
			width(),
			fullSize,
			maxY,
			st::infoProfileTopBarTitleTop,
			_st.titleWithSubtitlePosition.y(),
			progressCurrent);
	}
	return QRect(x, y, size, size);''')
_place(
    COLLAPSE,
    TOP_BAR,
    r'''	if (clipBounds.intersects(geometry)) {
		paintUserpic(p, geometry);
		paintStoryOutline(p, geometry);
	}''',
    r'''	if (clipBounds.intersects(geometry)) {
		// Telewhite, batch 48: the userpic fades out while it shrinks to
		// the top, the outline of the stories has a fade of its own.
		const auto telewhiteOpacity = Telewhite::IosProfileShown()
			? Telewhite::IosUserpicOpacity(_progress.current())
			: 1.;
		if (telewhiteOpacity > 0.) {
			p.setOpacity(telewhiteOpacity);
			paintUserpic(p, geometry);
			p.setOpacity(1.);
		}
		paintStoryOutline(p, geometry);
	}''')
_place(
    COLLAPSE,
    TOP_BAR,
    r'''	auto titleLeft = anim::interpolate(
		titleMostLeft,
		(width() - totalElementsWidth) / 2,
		progressCurrent);''',
    r'''	auto titleLeft = anim::interpolate(
		titleMostLeft,
		(width() - totalElementsWidth) / 2,
		progressCurrent);
	if (Telewhite::IosProfileShown()) {
		// Telewhite, batch 48: as on iPhone the name stays in the center
		// while the header collapses, it only keeps off the buttons.
		titleLeft = Telewhite::IosCenteredLeft(
			width(),
			totalElementsWidth,
			titleMostLeft,
			reservedRight,
			progressCurrent);
	}''')
_place(
    COLLAPSE,
    TOP_BAR,
    r'''	const auto statusLeft = anim::interpolate(
		statusMostLeft(),
		(width() - totalElementsWidth) / 2,
		progressCurrent);''',
    r'''	// Telewhite, batch 48: the status stays in the center as well, the
	// rating and the "show" link fade out and leave its width.
	const auto telewhiteShown = std::clamp(progressCurrent / 0.15, 0., 1.);
	const auto telewhiteWidth = _status->width()
		+ int((_starsRating ? _starsRating->width() : 0) * telewhiteShown)
		+ (_showLastSeen->toggled()
			? int(_showLastSeen->width() * progressCurrent)
			: 0);
	const auto statusLeft = Telewhite::IosProfileShown()
		? Telewhite::IosCenteredLeft(
			width(),
			telewhiteWidth,
			statusMostLeft(),
			anim::interpolate(
				0,
				calculateRightButtonsWidth(),
				1. - progressCurrent),
			progressCurrent)
		: anim::interpolate(
			statusMostLeft(),
			(width() - totalElementsWidth) / 2,
			progressCurrent);''')

FEATURES = [
    {
        'id': 'pin-line-island',
        'title': 'the line of the pinned messages inside its glass island',
        'pieces': [
            {
                'file': BAR,
                'find': r'''#include "ui/chat/message_bar.h"''',
                'replace': r'''#include "ui/chat/message_bar.h"

#include "telewhite/telewhite_glass.h"''',
            },
            {
                'file': BAR,
                'find': r'''	p.setPen(Qt::NoPen);
	const auto activeBrush = QBrush(st::msgInReplyBarColor);
	const auto inactiveBrush = QBrush(QColor(''',
                'replace': r'''	// Telewhite, batch 48: the glass island is lower than the bar and
	// its corners are round, so the line of the pinned messages is
	// squeezed into the island and fades out to its ends.
	const auto telewhiteGlass = Telewhite::GlassUiEnabled();
	const auto telewhiteBrush = [&](QColor color) {
		if (!telewhiteGlass || (barSkip <= 0)) {
			return QBrush(color);
		}
		const auto edge = std::min(barSkip / float64(fullHeight), 0.5);
		auto clear = color;
		clear.setAlpha(0);
		auto gradient = QLinearGradient(
			QPointF(0., 0.),
			QPointF(0., fullHeight));
		gradient.setColorAt(0., clear);
		gradient.setColorAt(edge, color);
		gradient.setColorAt(1. - edge, color);
		gradient.setColorAt(1., clear);
		return QBrush(gradient);
	};
	if (telewhiteGlass) {
		constexpr auto kSqueeze = 0.82;
		p.save();
		p.translate(0., fullHeight / 2.);
		p.scale(1., kSqueeze);
		p.translate(0., -fullHeight / 2.);
	}
	p.setPen(Qt::NoPen);
	const auto activeBrush = telewhiteBrush(st::msgInReplyBarColor->c);
	const auto inactiveBrush = telewhiteBrush(QColor(''',
            },
            {
                'file': BAR,
                'find': r'''	p.setClipping(false);
	if (_content.count > 4) {
		const auto firstScroll = countBarState(2).scroll;''',
                'replace': r'''	p.setClipping(false);
	if (telewhiteGlass) {
		// The gradients of the bar color would be seen over the glass.
		p.restore();
	} else if (_content.count > 4) {
		const auto firstScroll = countBarState(2).scroll;''',
            },
        ],
    },
    {
        'id': 'profile-tint',
        'title': 'the color of a profile over its whole page',
        'pieces': PROFILE,
    },
]

if COLLAPSE:
    FEATURES.append({
        'id': 'profile-ios-collapse',
        'title': 'the header of the profile collapses as on iPhone',
        'pieces': COLLAPSE,
    })

_known = {feature['id'] for feature in telewhite_patch.FEATURES}
telewhite_patch.FEATURES.extend(
    feature for feature in FEATURES if feature['id'] not in _known)


if __name__ == '__main__':
    arguments = sys.argv[1:]
    root = os.path.dirname(os.path.dirname(os.path.dirname(
        os.path.abspath(__file__))))
    if '--root' in arguments:
        root = arguments[arguments.index('--root') + 1]
    ok = telewhite_patch.run(root, check=('--check' in arguments))
    sys.exit(0 if ok else 1)
