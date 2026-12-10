'''
This file is part of Telewhite, a fork of Telegram Desktop.

For license and copyright information please follow this link:
https://github.com/telegramdesktop/tdesktop/blob/master/LEGAL

Batch 67, by two screenshots of the build b79.

The list of the topics of a forum slides over the chats list. The
picture of the chats list under it was shifted and dimmed while the
strip of the userpics at the left is live and stays in its place: the
names and the word in the search field were cut at the edge of that
strip. The picture under the topics stays in its place now.

A box over a special layer (a help of a mod over the settings) raised
the background over that layer, as Telegram does to dim it. The
background of Telewhite paints a frosted copy of the window: the layer
was covered by it, the settings were gone while the box was shown. The
layer stays over the background, a widget over the layer dims it.

The snow in its own window is paced by an exact timer, the new
telewhite_snow_layer.h is in the same commit.
See telewhite_patch.py for the format and docs/TELEWHITE_BATCH_67.md.
'''
import os
import sys

import telewhite_patch
import telewhite_patch_batch66
from telewhite_patch_batch48 import _place

DIALOGS = 'Telegram/SourceFiles/dialogs/dialogs_widget.cpp'
ANIM = 'Telegram/SourceFiles/window/window_slide_animation.cpp'
ANIM_H = 'Telegram/SourceFiles/window/window_slide_animation.h'
LAYER = 'Telegram/lib_ui/ui/layers/layer_widget.cpp'
LAYER_H = 'Telegram/lib_ui/ui/layers/layer_widget.h'
SNOWFALL = 'Telegram/SourceFiles/telewhite/telewhite_snowfall.cpp'
STALL_H = 'Telegram/SourceFiles/telewhite/telewhite_stall.h'

SLIDE = []

_place(
    SLIDE,
    ANIM_H,
    r'''	void setWithFade(bool withFade);''',
    r'''	void setWithFade(bool withFade);
	// Telewhite, batch 67: the picture under the sliding one stays in
	// its place and is not dimmed, see telewhite_patch_batch67.py.
	void telewhiteSetFlat(bool flat) {
		_telewhiteFlat = flat;
	}''')

_place(
    SLIDE,
    ANIM_H,
    r'''	bool _withFade = false;''',
    r'''	bool _withFade = false;
	bool _telewhiteFlat = false;''')

_place(
    SLIDE,
    ANIM,
    r'''		const auto coordUnder = anim::interpolate(
			0,
			-st::slideShift,
			progress);''',
    r'''		const auto coordUnder = _telewhiteFlat
			? 0
			: anim::interpolate(0, -st::slideShift, progress);''')

_place(
    SLIDE,
    ANIM,
    r'''			p.setOpacity(progress);
			p.fillRect(
				0,
				0,
				coordOver, _cacheUnder.height() / retina,
				st::slideFadeOutBg);''',
    r'''			p.setOpacity(_telewhiteFlat ? 0. : progress);
			p.fillRect(
				0,
				0,
				coordOver, _cacheUnder.height() / retina,
				st::slideFadeOutBg);''')

_place(
    SLIDE,
    DIALOGS,
    r'''		animation->setDirection(Window::SlideDirection::FromLeft);''',
    r'''		animation->setDirection(Window::SlideDirection::FromLeft);
		// Telewhite, batch 67: the strip of the userpics at the left
		// is live and stays in its place, a shifted picture of the
		// list was cut at the edge of that strip.
		animation->telewhiteSetFlat(true);''')

_place(
    SLIDE,
    DIALOGS,
    r'''	_showAnimation->setDirection(direction);''',
    r'''	_showAnimation->setDirection(direction);
	// Telewhite, batch 67: the topics slide over the list that stays.
	_showAnimation->telewhiteSetFlat(_layout == Layout::Child);''')

LAYERS = []

_place(
    LAYERS,
    LAYER_H,
    r'''	rpl::variable<bool> _boxShown = false;''',
    r'''	rpl::variable<bool> _boxShown = false;

	// Telewhite, batch 67: the dim of a special layer that lies under
	// a box, see telewhite_patch_batch67.py.
	RpWidget *_telewhiteDim = nullptr;
	QRect _telewhiteDimBox;''')

_place(
    LAYERS,
    LAYER,
    r'''	void telewhiteSetMenuSheet(bool sheet) {
		_telewhiteMenuSheet = sheet;
	}''',
    r'''	void telewhiteSetMenuSheet(bool sheet) {
		_telewhiteMenuSheet = sheet;
	}
	// Batch 67: a special layer under a box stays over this widget and
	// is dimmed by a widget over it, not by this one.
	void telewhiteSetDimOver(bool over) {
		if (_telewhiteDimOver != over) {
			_telewhiteDimOver = over;
			update();
		}
	}''')

_place(
    LAYERS,
    LAYER,
    r'''	bool _telewhiteMenuSheet = false;''',
    r'''	bool _telewhiteMenuSheet = false;
	bool _telewhiteDimOver = false;''')

_place(
    LAYERS,
    LAYER,
    r'''	} else {
		p.fillRect(bg, st::layerBg);
	}''',
    r'''	} else if (_telewhiteDimOver
		&& _specialLayerCache.isNull()
		&& !specialLayerBox.isEmpty()
		&& !layerBox.isEmpty()) {
		// Telewhite, batch 67: the special layer lies over this widget
		// and is dimmed together with its corners by a widget over it.
		const auto region = QRegion(bg) - specialLayerBox;
		for (const auto &rect : region) {
			p.fillRect(rect, st::layerBg);
		}
	} else {
		p.fillRect(bg, st::layerBg);
	}''')

_place(
    LAYERS,
    LAYER,
    r'''void LayerStackWidget::prepareForAnimation() {
	if (isHidden()) {
		show();
	}''',
    r'''void LayerStackWidget::prepareForAnimation() {
	if (isHidden()) {
		show();
	}
	if (_telewhiteDim) {
		_telewhiteDim->hide();
	}''')

_place(
    LAYERS,
    LAYER,
    r'''	_background->setLayerBoxes(specialLayerBox, layerBox);''',
    r'''	_background->setLayerBoxes(specialLayerBox, layerBox);
	// Telewhite, batch 67: the dim over a special layer under a box
	// and the shadow of that box.
	if (_telewhiteDim) {
		_telewhiteDim->setGeometry(specialLayerBox);
		_telewhiteDimBox = layerBox.translated(
			-specialLayerBox.topLeft());
		_telewhiteDim->update();
	}''')

_place(
    LAYERS,
    LAYER,
    r'''void LayerStackWidget::fixOrder() {
	if (const auto layer = currentLayer()) {
		_background->raise();
		layer->raise();
	} else if (_specialLayer) {''',
    r'''void LayerStackWidget::fixOrder() {
	// Telewhite, batch 67: Telegram raises the background over a
	// special layer when a box is shown, to dim the layer. The
	// background of a main window paints a frosted copy of the window
	// here: the layer was covered by it, the settings were gone while
	// a help box was shown. The layer stays over the background and a
	// widget over the layer dims it.
	const auto telewhiteDim = _specialLayer
		&& currentLayer()
		&& property(Telewhite::kSheetStackProperty).toBool()
		&& Telewhite::SheetGlassEnabled();
	if (telewhiteDim && !_telewhiteDim) {
		const auto raw = new RpWidget(this);
		_telewhiteDim = raw;
		raw->paintRequest(
		) | rpl::on_next([=] {
			auto p = QPainter(raw);
			p.fillRect(raw->rect(), st::layerBg);
			if (!_telewhiteDimBox.isEmpty()) {
				Ui::Shadow::paint(
					p,
					_telewhiteDimBox,
					raw->width(),
					st::boxRoundShadow);
			}
		}, raw->lifetime());
	}
	if (_telewhiteDim) {
		_telewhiteDim->setVisible(telewhiteDim);
	}
	_background->telewhiteSetDimOver(telewhiteDim);
	if (const auto layer = currentLayer()) {
		if (telewhiteDim) {
			_specialLayer->raise();
			_telewhiteDim->raise();
		} else {
			_background->raise();
		}
		layer->raise();
	} else if (_specialLayer) {''')

HEADERS = []

_place(
    HEADERS,
    SNOWFALL,
    r'''perf.header = u"batch 66, scale %1, ratio %2"_q.arg(''',
    r'''perf.header = u"batch 67, scale %1, ratio %2"_q.arg(''')

_place(
    HEADERS,
    STALL_H,
    r'''"# Telewhite, the stacks of the long events: batch 66."''',
    r'''"# Telewhite, the stacks of the long events: batch 67."''')

FEATURES = [
    {
        'id': 'slide-flat-under',
        'title': 'the list under the sliding topics stays in its place',
        'pieces': SLIDE,
    },
    {
        'id': 'layer-under-box',
        'title': 'a special layer is seen under a box',
        'pieces': LAYERS,
    },
    {
        'id': 'log-headers-67',
        'title': 'the headers of the logs: batch 67',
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
