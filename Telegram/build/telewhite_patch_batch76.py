'''
This file is part of Telewhite, a fork of Telegram Desktop.

For license and copyright information please follow this link:
https://github.com/telegramdesktop/tdesktop/blob/master/LEGAL

Batch 76: a small glass menu does not crash Telewhite.

Wkn, 18.12.2026: a right click on some members of a group closes
Telewhite at once, on others it works; without Liquid Glass it never
does. tdata/last_crash.txt of b89 and six minidumps of 16-18.12 say the
same: Assertion "corner.height <= _startHeight" panel_animation.cpp:315,
PopupMenu::showPrepared -> startShowAnimation -> prepareShowAnimation ->
PanelAnimation::start, from PeerListContent::showRowMenu and once from
the accounts menu of UrlAuthBox.

The glass copy of a menu style has a larger radius (batch 52, "soft
menus"). The show animation of a menu starts with a part of its height
(the "startHeight" of the style) and its corner masks must fit in that
part. A menu with one item (the member you can't edit has only "View
profile") is too low for the corners of the glass radius, lib_ui asserts.
Now the corner masks of the show animation are limited by the start
size of the animation, the menu itself keeps its glass radius.
See telewhite_patch.py for the format and docs/TELEWHITE_BATCH_76.md.
'''
import os
import sys

import telewhite_patch
import telewhite_patch_batch75

POPUP_MENU = 'Telegram/lib_ui/ui/widgets/popup_menu.cpp'

FEATURES = [
    {
        'id': 'menu-animation-corners',
        'title': 'the corners of a menu animation fit its start size',
        'pieces': [
            {
                'file': POPUP_MENU,
                'find': '''	if (_useTransparency) {
		_showAnimation->setCornerMasks(Images::CornersMask(_st.radius));''',
                'replace': '''	if (_useTransparency) {
		// Telewhite, batch 76: the glass radius is larger, the corner
		// masks of the animation must fit in its start size, otherwise
		// PanelAnimation::start() asserts for a low menu.
		auto telewhiteRadius = int(_st.radius);
		const auto telewhiteFit = [&](double share, int size) {
			if (share < 0.) {
				return;
			}
			const auto start = int(share * size * pixelRatio + 0.5);
			telewhiteRadius = std::min(telewhiteRadius, start / pixelRatio);
		};
		telewhiteFit(_st.animation.startHeight, _inner.height());
		telewhiteFit(_st.animation.startWidth, _inner.width());
		telewhiteRadius = std::max(telewhiteRadius, 0);
		_showAnimation->setCornerMasks(
			Images::CornersMask(telewhiteRadius));''',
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
