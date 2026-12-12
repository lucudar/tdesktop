'''
This file is part of Telewhite, a fork of Telegram Desktop.

For license and copyright information please follow this link:
https://github.com/telegramdesktop/tdesktop/blob/master/LEGAL

Batch 46: the profile as in Telegram for iOS. The action buttons of the
header are circles with the text under them, the pills go above the
buttons, the cards are flat and rounded more, the label of a row is above
its value, the rows are divided by thin lines, "Add to contacts" and
"Block user" share a card. A toggle of its own, on by default, the
blurred userpic of the batch 45 is off by default now.
See telewhite_patch.py for the format and docs/TELEWHITE_BATCH_46.md.
'''
import os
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

TWEAKS = 'Telegram/SourceFiles/telewhite/telewhite_tweaks.cpp'
ACTIONS = 'Telegram/SourceFiles/info/profile/info_profile_actions.cpp'
TOP_BAR = 'Telegram/SourceFiles/info/profile/info_profile_top_bar.cpp'
BUTTON = (
    'Telegram/SourceFiles/info/profile/'
    'info_profile_top_bar_action_button.cpp')


def _edit(feature_id, name, old, new):
    '''Changes the text an older piece puts into the file.'''
    for feature in telewhite_patch.FEATURES:
        if feature['id'] != feature_id:
            continue
        for piece in feature['pieces']:
            if piece['file'].endswith(name) and old in piece['replace']:
                if piece['replace'].count(old) != 1:
                    break
                piece['replace'] = piece['replace'].replace(old, new)
                return
    raise RuntimeError(
        'Telewhite batch 46: no text to edit in ' + feature_id
        + ' (' + name + '): ' + old[:60])


def _retext(name, old, new, expected):
    '''Changes a text in the older pieces that put it and that find it.'''
    changed = 0
    for feature in telewhite_patch.FEATURES:
        for piece in feature['pieces']:
            if not piece['file'].endswith(name):
                continue
            for key in ('find', 'replace'):
                if old in piece[key]:
                    piece[key] = piece[key].replace(old, new)
                    changed += 1
    if changed != expected:
        raise RuntimeError(
            'Telewhite batch 46: ' + str(changed) + ' of '
            + str(expected) + ' texts changed in ' + name + ': ' + old[:60])


# The mods: the iOS-like profile is on by default, the blurred userpic
# behind the profile is off by default.
_edit(
    'profile-backdrop',
    'telewhite_mods.h',
    '''	ProfileBlur, // The blurred userpic behind the glass profile.''',
    '''	ProfileBlur, // The blurred userpic behind the glass profile.
	ProfileIos, // The profile as in Telegram for iOS.''')
_edit(
    'profile-backdrop',
    'telewhite_mods.cpp',
    '''	case Mod::ProfileBlur: return "telewhite-profile-blur";''',
    '''	case Mod::ProfileBlur: return "telewhite-profile-blur";
	case Mod::ProfileIos: return "telewhite-profile-ios";''')
_edit(
    'profile-backdrop',
    'telewhite_mods.cpp',
    '''	case Mod::GlassProfile:
	case Mod::ProfileBlur:
	case Mod::UnlimitedSearch:''',
    '''	case Mod::GlassProfile:
	case Mod::ProfileIos:
	case Mod::UnlimitedSearch:''')
_edit(
    'profile-backdrop',
    'telewhite_mods.cpp',
    '''	case Mod::ProfileBlur:
	case Mod::GlassUi: return false;''',
    '''	case Mod::ProfileBlur:
	case Mod::ProfileIos:
	case Mod::GlassUi: return false;''')

# The settings: a toggle right under the glass profile.
_edit(
    'settings-batch-32',
    'telewhite_settings.cpp',
    '''	AddToggle(builder, std::move(glassProfile));
	auto profileBlur = ModToggleText(''',
    '''	AddToggle(builder, std::move(glassProfile));
	auto profileIos = ModToggleText(
		u"telewhite/design/profile-ios"_q,
		u"Профиль как на iPhone"_q,
		Mod::ProfileIos,
		Scene::GlassProfile,
		{ u"профиль"_q, u"айфон"_q, u"iphone"_q, u"ios"_q, u"кнопки"_q });
	profileIos.sub = true;
	profileIos.preview = false;
	profileIos.about = u"Профиль выглядит как в\\u00A0Telegram для iPhone: круглые кнопки с\\u00A0подписью под ними, плашка музыки над кнопками, плоские карточки, подпись над значением и\\u00A0тонкие линии между строками, «Добавить в\\u00A0контакты» и\\u00A0«Заблокировать» в\\u00A0одной карточке. Работает вместе со\\u00A0«Стеклянным профилем», применится при следующем открытии профиля."_q;
	profileIos.shown = EnabledValue(Mod::GlassUi);
	AddToggle(builder, std::move(profileIos));
	auto profileBlur = ModToggleText(''')

# The headers of Telewhite in the files of the profile.
_edit(
    'glass-profile',
    'info_profile_top_bar_action_button.cpp',
    '''#include "telewhite/telewhite_tweaks.h"''',
    '''#include "telewhite/telewhite_profile_ios.h"
#include "telewhite/telewhite_tweaks.h"''')
_edit(
    'glass-profile-page',
    'info_profile_top_bar.cpp',
    '''#include "telewhite/telewhite_tweaks.h"''',
    '''#include "telewhite/telewhite_profile_ios.h"
#include "telewhite/telewhite_tweaks.h"''')

# The action button: the glass shine goes over the circle.
_edit(
    'glass-profile',
    'info_profile_top_bar_action_button.cpp',
    '''		p.drawRoundedRect(rect(), st::boxRadius, st::boxRadius);
		Telewhite::PaintGlassButtonShine(p, rect(), st::boxRadius);''',
    '''		p.drawRoundedRect(telewhiteShape, telewhiteRadius, telewhiteRadius);
		Telewhite::PaintGlassButtonShine(p, telewhiteShape, telewhiteRadius);''')

# The cards: rounded more and flat on the iOS-like profile.
_retext(
    'telewhite_tweaks.cpp',
    '''float64(UiRadiusOr(kCardRadius))''',
    '''float64(CardRadius())''',
    3)
_edit(
    'glass-profile-cards',
    'telewhite_tweaks.cpp',
    '''style::ConvertScale(kCardGap)''',
    '''style::ConvertScale(
			Enabled(Mod::ProfileIos) ? kIosCardGap : kCardGap)''')
_edit(
    'profile-backdrop',
    'telewhite_tweaks.cpp',
    '''	LiquidCardTint(p, ambient, card, radius, place.origin, dark);''',
    '''	LiquidCardTint(p, ambient, card, radius, place.origin, dark);

	// Batch 46: the cards of the iOS-like profile are flat, over a black
	// page (AMOLED) they are lifted to a dark gray.
	const auto ios = Enabled(Mod::ProfileIos);
	if (ios && dark) {
		constexpr auto kLift = 17.;
		constexpr auto kBlack = 0.08;
		const auto lift = int(kLift * std::clamp(
			1. - st::windowBg->c.lightnessF() / kBlack,
			0.,
			1.));
		if (lift > 0) {
			p.fillPath(rounded, QColor(255, 255, 255, lift));
		}
	}''')
_edit(
    'profile-backdrop',
    'telewhite_tweaks.cpp',
    '''	if (dark) {
		const auto stop = std::min(''',
    '''	if (dark && !ios) {
		const auto stop = std::min(''')
_edit(
    'profile-backdrop',
    'telewhite_tweaks.cpp',
    '''	LiquidRim(
		p,
		card,
		radius,
		GlassLook(dark),
		style::ConvertScaleExact(1.));''',
    '''	if (!ios) {
		LiquidRim(
			p,
			card,
			radius,
			GlassLook(dark),
			style::ConvertScaleExact(1.));
	}''')

BLOCK_CODE = r'''	if (Telewhite::IosProfileShown()
		&& !user->isSelf()
		&& !user->isBot()
		&& !user->isSupport()
		&& !user->isVerifyCodes()) {
		// Telewhite: as on iOS, "Block user" is in the same card.
		const auto controller = _controller->parentController();
		const auto window = &controller->window();
		auto blockText = user->session().changes().peerFlagsValue(
			user,
			Data::PeerUpdate::Flag::IsBlocked
		) | rpl::map([=] {
			return (user->isBlocked()
				? tr::lng_profile_unblock_user
				: tr::lng_profile_block_user)();
		}) | rpl::flatten_latest();
		const auto block = AddActionButton(
			raw->entity(),
			std::move(blockText),
			rpl::single(true),
			[=] {
				if (user->isBlocked()) {
					Window::PeerMenuUnblockUserWithBotRestart(
						controller->uiShow(),
						user);
				} else {
					window->show(Box(
						Window::PeerMenuBlockUserBox,
						window,
						user,
						v::null,
						v::null));
				}
			},
			nullptr,
			st::infoMainButtonAttention);
		Telewhite::IosProfileDivider(block);
	}
	raw->toggleOn(CanAddContactValue(user));'''

ACTIONS_GEOMETRY_CODE = r'''		const auto progress = progressForHeight(size.height());
		// Telewhite: on the iOS-like profile the pills are above the
		// buttons and the buttons stay a group in the center.
		const auto telewhiteIos = Telewhite::IosProfileShown();
		const auto telewhiteShift = int(base::SafeRound(reserve * progress));
		const auto telewhiteFull = size.width() - rect::m::sum::h(padding);
		const auto telewhiteWidth = telewhiteIos
			? std::min(
				telewhiteFull,
				Telewhite::IosActionsWidth(
					int(buttons.size()),
					st::infoProfileTopBarActionButtonsSpace))
			: telewhiteFull;
		const auto bottom = size.height()
			- padding.bottom()
			- (telewhiteIos ? 0 : telewhiteShift);
		_actions->setGeometry(
			(telewhiteIos
				? ((size.width() - telewhiteWidth) / 2)
				: padding.left()),
			bottom - resultHeight,
			telewhiteWidth,
			resultHeight);
		if (_pills) {
			_pills->place(
				(telewhiteIos
					? (bottom
						- resultHeight
						- st::infoProfileTopBarPillsSkip
						- st::infoProfileBalancePillHeight)
					: (bottom + st::infoProfileTopBarPillsSkip)),
				progress);
		}'''

FEATURES = [
    {
        'id': 'profile-ios',
        'title': 'the profile as in Telegram for iOS',
        'pieces': [
            {
                'file': TWEAKS,
                'find': r'''constexpr auto kCardRadius = 14;
constexpr auto kCardShineHeight = 44.;''',
                'replace': r'''constexpr auto kCardRadius = 14;
constexpr auto kCardShineHeight = 44.;
constexpr auto kIosCardRadius = 20;
constexpr auto kIosCardGap = 12;

// Batch 46: the cards of the iOS-like profile are rounded more.
[[nodiscard]] int CardRadius() {
	return UiRadiusOr(Enabled(Mod::ProfileIos)
		? kIosCardRadius
		: kCardRadius);
}''',
            },
            {
                'file': BUTTON,
                'find': r'''	p.setPen(Qt::NoPen);
	p.setBrush(_bgColor);''',
                'replace': r'''	// Telewhite: on the iOS-like profile the button is a circle with
	// the text under it.
	const auto telewhiteIos = Telewhite::IosProfileShown();
	const auto telewhiteShape = telewhiteIos
		? Telewhite::IosActionCircle(size())
		: rect();
	const auto telewhiteRadius = telewhiteIos
		? (telewhiteShape.height() / 2)
		: st::boxRadius;
	p.setPen(Qt::NoPen);
	p.setBrush(_bgColor);''',
            },
            {
                'file': BUTTON,
                'find': r'''			p.setBrush(*_rippleColor);
			p.drawRoundedRect(rect(), st::boxRadius, st::boxRadius);''',
                'replace': r'''			p.setBrush(*_rippleColor);
			p.drawRoundedRect(
				telewhiteShape,
				telewhiteRadius,
				telewhiteRadius);''',
            },
            {
                'file': BUTTON,
                'find': r'''	const auto iconTop = st::infoProfileTopBarActionButtonIconTop;''',
                'replace': r'''	const auto iconTop = telewhiteIos
		? ((telewhiteShape.height() - iconSize) / 2.)
		: float64(st::infoProfileTopBarActionButtonIconTop);''',
            },
            {
                'file': BUTTON,
                'find': r'''		p.scale(iconScale, iconScale);''',
                'replace': r'''		const auto telewhiteScale = iconScale
			* (telewhiteIos ? Telewhite::kIosActionIconScale : 1.);
		p.scale(telewhiteScale, telewhiteScale);''',
            },
            {
                'file': BUTTON,
                'find': r'''	const auto skip = st::infoProfileTopBarActionButtonTextSkip;''',
                'replace': r'''	const auto skip = telewhiteIos
		? 0
		: st::infoProfileTopBarActionButtonTextSkip;''',
            },
            {
                'file': BUTTON,
                'find': r'''		- QMargins(0, st::infoProfileTopBarActionButtonTextTop, 0, 0);''',
                'replace': r'''		- QMargins(
			0,
			(telewhiteIos
				? Telewhite::IosActionTextTop(size())
				: st::infoProfileTopBarActionButtonTextTop),
			0,
			0);''',
            },
            {
                'file': BUTTON,
                'find': r'''	return Ui::RippleAnimation::RoundRectMask(size(), st::boxRadius);''',
                'replace': r'''	if (Telewhite::IosProfileShown()) {
		const auto circle = Telewhite::IosActionCircle(size());
		return Ui::RippleAnimation::MaskByDrawer(
			size(),
			false,
			[&](QPainter &p) { p.drawEllipse(circle); });
	}
	return Ui::RippleAnimation::RoundRectMask(size(), st::boxRadius);''',
            },
            {
                'file': TOP_BAR,
                'find': r'''		if (!*shadowShown) {''',
                'replace': r'''		if (!*shadowShown || Telewhite::IosProfileShown()) {''',
            },
            {
                'file': TOP_BAR,
                'find': r'''		const auto progress = progressForHeight(size.height());
		const auto bottom = size.height()
			- padding.bottom()
			- int(base::SafeRound(reserve * progress));
		_actions->setGeometry(
			padding.left(),
			bottom - resultHeight,
			size.width() - rect::m::sum::h(padding),
			resultHeight);
		if (_pills) {
			_pills->place(bottom + st::infoProfileTopBarPillsSkip, progress);
		}''',
                'replace': ACTIONS_GEOMETRY_CODE,
            },
            {
                'file': ACTIONS,
                'find': r'''#include "telewhite/telewhite_peer_info.h"''',
                'replace': r'''#include "telewhite/telewhite_peer_info.h"
#include "telewhite/telewhite_profile_ios.h"''',
            },
            {
                'file': ACTIONS,
                'find': r'''		std::move(text) | rpl::map(tr::upper),''',
                'replace': r'''		std::move(text) | rpl::map([](const QString &value) {
			// Telewhite: the iOS-like profile keeps the case.
			return Telewhite::IosProfileShown()
				? value
				: tr::upper(value);
		}),''',
            },
            {
                'file': ACTIONS,
                'find': r'''		tracker.track(result->add(std::move(line.wrap)));''',
                'replace': r'''		Telewhite::IosProfileLabelFirst(line.wrap->entity());
		Telewhite::IosProfileDivider(line.wrap.data());
		tracker.track(result->add(std::move(line.wrap)));''',
            },
            {
                'file': ACTIONS,
                'find': r'''		st::birthdayLabel));
	result->finishAnimating();''',
                'replace': r'''		st::birthdayLabel));
	Telewhite::IosProfileLabelFirst(layout);
	Telewhite::IosProfileDivider(result.data());
	result->finishAnimating();''',
            },
            {
                'file': ACTIONS,
                'find': r'''	notesContainer->add(std::move(notesLine.wrap));''',
                'replace': r'''	Telewhite::IosProfileLabelFirst(notesLine.wrap->entity());
	Telewhite::IosProfileDivider(result.data());
	notesContainer->add(std::move(notesLine.wrap));''',
            },
            {
                'file': ACTIONS,
                'find': r'''		return bool(data);
	}));''',
                'replace': r'''		return bool(data);
	}));
	Telewhite::IosProfileDivider(result.data());''',
            },
            {
                'file': ACTIONS,
                'find': r'''	raw->toggleOn(CanAddContactValue(user));''',
                'replace': BLOCK_CODE,
            },
            {
                'file': ACTIONS,
                'find': r'''	auto toggleOn = rpl::duplicate(
		text
	) | rpl::map([](const QString &text) {
		return !text.isEmpty();
	});
	auto callback = [=] {
		if (user->isBlocked()) {''',
                'replace': r'''	// Telewhite: on the iOS-like profile "Block user" of a user that
	// can be added to the contacts is in the card with that button.
	auto toggleOn = rpl::combine(
		rpl::duplicate(text),
		CanAddContactValue(user)
	) | rpl::map([](const QString &text, bool canAdd) {
		return !text.isEmpty()
			&& !(canAdd && Telewhite::IosProfileShown());
	});
	auto callback = [=] {
		if (user->isBlocked()) {''',
            },
        ],
    },
]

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
