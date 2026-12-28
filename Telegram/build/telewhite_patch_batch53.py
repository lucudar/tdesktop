'''
This file is part of Telewhite, a fork of Telegram Desktop.

For license and copyright information please follow this link:
https://github.com/telegramdesktop/tdesktop/blob/master/LEGAL

Batch 53, the sheets, the second half of the full glass. A frosted copy
of the window lies under the layers of a main window: the main menu, the
settings and the boxes. The main menu is a floating glass sheet cut out
of that copy, its rows have no background of their own and are rounded
capsules under the cursor. The emoji panel is of the soft material: the
messages are seen through it, the corners are cut for real, there is no
opaque area around its search. A toast is a capsule with the rim of the
glass. The material is in telewhite/telewhite_sheet.h, a file without
dependencies that lib_ui includes by a relative path.
See telewhite_patch.py for the format and docs/TELEWHITE_BATCH_53.md.
'''
import os
import sys

import telewhite_patch
import telewhite_patch_batch52
from telewhite_patch_batch48 import _edit, _place

LAYERS = 'Telegram/lib_ui/ui/layers/layer_widget.cpp'
BUTTONS = 'Telegram/lib_ui/ui/widgets/buttons.cpp'
TOAST = 'Telegram/lib_ui/ui/toast/toast_widget.cpp'
WINDOW = 'Telegram/SourceFiles/mainwindow.cpp'
MENU = 'Telegram/SourceFiles/window/window_main_menu.cpp'
MENU_H = 'Telegram/SourceFiles/window/window_main_menu.h'
PANEL = 'Telegram/SourceFiles/chat_helpers/tabbed_panel.cpp'
PANEL_H = 'Telegram/SourceFiles/chat_helpers/tabbed_panel.h'
SELECTOR = 'Telegram/SourceFiles/chat_helpers/tabbed_selector.cpp'
SETTINGS = 'Telegram/SourceFiles/telewhite/telewhite_settings.cpp'

SHEETS = []
TOASTS = []
EMOJI = []

# The background of the layers keeps the frost of the window.
_place(
    SHEETS,
    LAYERS,
    r'''#include "styles/palette.h"

#include <QtGui/QtEvents>

namespace Ui {

class LayerStackWidget::BackgroundWidget : public RpWidget {
public:
	using RpWidget::RpWidget;
''',
    r'''#include "styles/palette.h"

// Telewhite: the sheets, see Telegram/build/telewhite_patch_batch53.py.
#include "../../../SourceFiles/telewhite/telewhite_sheet.h"

#include <QtGui/QtEvents>

namespace Ui {

class LayerStackWidget::BackgroundWidget : public RpWidget {
public:
	using RpWidget::RpWidget;

	// Telewhite: a frosted copy of the window lies under the layers,
	// the main menu may be a floating glass sheet.
	void telewhiteSetFrost(QImage frost) {
		_telewhiteFrost = std::move(frost);
		update();
	}
	[[nodiscard]] bool telewhiteHasFrost() const {
		return !_telewhiteFrost.isNull();
	}
	void telewhiteSetMenuSheet(bool sheet) {
		_telewhiteMenuSheet = sheet;
	}
''')
_place(
    SHEETS,
    LAYERS,
    r'''	QPixmap _bodyCache;
	QPixmap _mainMenuCache;
	int _mainMenuCacheWidth = 0;''',
    r'''	QPixmap _bodyCache;
	QPixmap _mainMenuCache;
	int _mainMenuCacheWidth = 0;
	QImage _telewhiteFrost;
	bool _telewhiteMenuSheet = false;''')

# The cache of a glass main menu is taken without the box shadow.
_place(
    SHEETS,
    LAYERS,
    r'''	_mainMenuCacheWidth = (_mainMenuCache.width() / style::DevicePixelRatio())
		- st::boxRoundShadow.extend.right();''',
    r'''	_mainMenuCacheWidth = (_mainMenuCache.width() / style::DevicePixelRatio())
		- (_telewhiteMenuSheet ? 0 : st::boxRoundShadow.extend.right());''')

# The frost is under the fade, the fade is over the whole window when
# the main menu floats.
_place(
    SHEETS,
    LAYERS,
    r'''	p.setOpacity(bgOpacity);
	auto overSpecialOpacity = (layerOpacity * specialLayerOpacity);
	auto bg = myrtlrect(mainMenuRight, 0, width() - mainMenuRight, height());

	if (_mainMenuCache.isNull() && mainMenuRight > 0) {''',
    r'''	p.setOpacity(bgOpacity);
	auto overSpecialOpacity = (layerOpacity * specialLayerOpacity);
	// Telewhite: the layers lie over a frosted copy of the window, the
	// main menu is a floating sheet with the window seen around it.
	const auto telewhiteSheet = _telewhiteMenuSheet;
	if (!_telewhiteFrost.isNull() && Telewhite::SheetGlassEnabled()) {
		p.drawImage(rect(), _telewhiteFrost);
	}
	auto bg = telewhiteSheet
		? rect()
		: myrtlrect(mainMenuRight, 0, width() - mainMenuRight, height());

	if (!telewhiteSheet && _mainMenuCache.isNull() && mainMenuRight > 0) {''')
_place(
    SHEETS,
    LAYERS,
    r'''	if (!_mainMenuCache.isNull() && mainMenuRight > 0) {
		p.setOpacity(1.);
		auto shownWidth = mainMenuRight + st::boxRoundShadow.extend.right();''',
    r'''	if (telewhiteSheet && mainMenuRight > 0) {
		// The sheet slides in from the left edge with its soft shadow.
		const auto skip = style::ConvertScale(Telewhite::kSheetSkip);
		const auto line = style::ConvertScaleExact(1.);
		const auto hidden = _mainMenuCacheWidth - mainMenuRight;
		const auto left = skip
			- hidden
			- ((_mainMenuCacheWidth > 0)
				? (skip * hidden / _mainMenuCacheWidth)
				: 0);
		const auto sheet = myrtlrect(
			left,
			skip,
			_mainMenuCacheWidth,
			height() - 2 * skip);
		p.setOpacity(bgOpacity);
		Telewhite::LiquidShadow(
			p,
			QRectF(sheet),
			Telewhite::kSheetRadius * line,
			(st::windowBg->c.lightnessF() < 0.5),
			line * 2.5);
		if (!_mainMenuCache.isNull()) {
			p.setOpacity(1.);
			p.drawPixmap(sheet.topLeft(), _mainMenuCache);
		}
	} else if (!_mainMenuCache.isNull() && mainMenuRight > 0) {
		p.setOpacity(1.);
		auto shownWidth = mainMenuRight + st::boxRoundShadow.extend.right();''')

# The stack: the frost goes away with the old colors.
_place(
    SHEETS,
    LAYERS,
    r'''	setGeometry(parentWidget()->rect());
	hide();
	_background->setDoneCallback([this] { animationDone(); });
}''',
    r'''	setGeometry(parentWidget()->rect());
	hide();
	_background->setDoneCallback([this] { animationDone(); });

	// Telewhite: a frost of the old colors would stay under the layers.
	style::PaletteChanged(
	) | rpl::on_next([=] {
		if (_background->telewhiteHasFrost()) {
			setProperty(Telewhite::kSheetFrostProperty, QVariant());
			_background->telewhiteSetFrost(QImage());
			if (_mainMenu) {
				_mainMenu->update();
			}
		}
	}, lifetime());
}''')

# The stack: the frost is taken when the first layer is shown and each
# time the main menu is, the window is grabbed for the menu anyway.
_place(
    SHEETS,
    LAYERS,
    r'''	if (_mainMenu) {
		removeBodyCache();
		hideChildren();
		bodyCache = Ui::GrabWidget(parentWidget());
		showChildren();
		mainMenuCache = Ui::Shadow::grab(_mainMenu, st::boxRoundShadow, RectPart::Right);
	}
	setAttribute(Qt::WA_OpaquePaintEvent, !bodyCache.isNull());''',
    r'''	// Telewhite: a frosted copy of the window lies under the layers of
	// a main window, a glass main menu is cut out of that copy.
	const auto telewhiteSheets = property(
		Telewhite::kSheetStackProperty).toBool()
		&& Telewhite::SheetGlassEnabled();
	const auto telewhiteMenuSheet = _mainMenu
		&& _mainMenu->property(Telewhite::kSheetWidgetProperty).toBool();
	const auto telewhiteFrost = [&](const QPixmap &body) {
		auto frost = Telewhite::SheetFrost(body.toImage());
		setProperty(
			Telewhite::kSheetFrostProperty,
			QVariant::fromValue(frost));
		_background->telewhiteSetFrost(std::move(frost));
	};
	_background->telewhiteSetMenuSheet(telewhiteMenuSheet);
	if (_mainMenu) {
		removeBodyCache();
		hideChildren();
		bodyCache = Ui::GrabWidget(parentWidget());
		showChildren();
		if (telewhiteSheets) {
			telewhiteFrost(bodyCache);
		}
		mainMenuCache = telewhiteMenuSheet
			? Ui::GrabWidget(_mainMenu.data())
			: Ui::Shadow::grab(_mainMenu, st::boxRoundShadow, RectPart::Right);
	} else if (telewhiteSheets && isHidden()) {
		telewhiteFrost(Ui::GrabWidget(parentWidget()));
	}
	setAttribute(Qt::WA_OpaquePaintEvent, !bodyCache.isNull());''')
_place(
    SHEETS,
    LAYERS,
    r'''		_mainMenu = std::move(layer);
		initChildLayer(_mainMenu);
		_mainMenu->moveToLeft(0, 0);''',
    r'''		_mainMenu = std::move(layer);
		initChildLayer(_mainMenu);
		// Telewhite: a glass sheet floats with a gap around it.
		const auto telewhiteSkip = _mainMenu->property(
			Telewhite::kSheetWidgetProperty).toBool()
			? style::ConvertScale(Telewhite::kSheetSkip)
			: 0;
		_mainMenu->moveToLeft(telewhiteSkip, telewhiteSkip);''')

# Only the layers of a main window get the frost.
_place(
    SHEETS,
    WINDOW,
    r'''#include "mainwindow.h"''',
    r'''#include "mainwindow.h"

#include "telewhite/telewhite_sheet.h"''')
_place(
    SHEETS,
    WINDOW,
    r'''		crl::guard(this, [=] { return controller().uiShow(); }));''',
    r'''		crl::guard(this, [=] { return controller().uiShow(); }));

	// Telewhite: the layers of a main window lie over its frosted copy.
	_layer->setProperty(Telewhite::kSheetStackProperty, true);''')

# The main menu: a floating glass sheet.
_place(
    SHEETS,
    MENU_H,
    r'''	Ui::Text::String _name;
	int _nameVersion = 0;''',
    r'''	Ui::Text::String _name;
	int _nameVersion = 0;

	// Telewhite: the main menu as a floating glass sheet.
	bool telewhitePaintSheet(QPainter &p, QRect clip);
	bool _telewhiteSheet = false;
	QImage _telewhiteSheetImage;
	qint64 _telewhiteSheetFrost = 0;
	QRect _telewhiteSheetPlace;
	QSize _telewhiteSheetOuter;
	quint64 _telewhiteSheetDesign = 0;
	int _telewhiteSheetVersion = -1;''')
_place(
    SHEETS,
    MENU,
    r'''#include "boxes/about_box.h"''',
    r'''#include "boxes/about_box.h"
#include "telewhite/telewhite_glass.h"
#include "telewhite/telewhite_mods.h"
#include "telewhite/telewhite_sheet.h"''')
_place(
    SHEETS,
    MENU,
    r'''	setAttribute(Qt::WA_OpaquePaintEvent);

	setupUserpicButton();''',
    r'''	// Telewhite: a floating glass sheet over the frosted window, the
	// rows inside of it paint no background of their own.
	_telewhiteSheet = Telewhite::Enabled(Telewhite::Mod::GlassUi);
	if (_telewhiteSheet) {
		setProperty(Telewhite::kSheetWidgetProperty, true);
		Telewhite::GlassSheetCount(1);
		lifetime().add([] {
			Telewhite::GlassSheetCount(-1);
		});
	} else {
		setAttribute(Qt::WA_OpaquePaintEvent);
	}

	setupUserpicButton();''')
_place(
    SHEETS,
    MENU,
    r'''void MainMenu::parentResized() {
	resize(st::mainMenuWidth, parentWidget()->height());
}''',
    r'''void MainMenu::parentResized() {
	// Telewhite: the glass sheet keeps a gap around itself.
	const auto skip = _telewhiteSheet
		? style::ConvertScale(Telewhite::kSheetSkip)
		: 0;
	resize(st::mainMenuWidth, parentWidget()->height() - 2 * skip);
}''')
_place(
    SHEETS,
    MENU,
    r'''p.fillRect(clip, st::mainMenuBg);''',
    r'''if (!telewhitePaintSheet(p, clip)) {
		p.fillRect(clip, st::mainMenuBg);
	}''')
_place(
    SHEETS,
    MENU,
    r'''void MainMenu::drawName(Painter &p) {''',
    r'''// Telewhite: the main menu is a glass sheet made of the frosted copy
// of the window that the stack of the layers keeps in its property.
bool MainMenu::telewhitePaintSheet(QPainter &p, QRect clip) {
	if (!_telewhiteSheet) {
		return false;
	}
	const auto stack = parentWidget();
	const auto frost = stack
		? stack->property(Telewhite::kSheetFrostProperty).value<QImage>()
		: QImage();
	const auto frostKey = frost.isNull() ? qint64(0) : frost.cacheKey();
	const auto place = geometry();
	const auto outer = stack ? stack->size() : size();
	const auto version = style::PaletteVersion();
	const auto &design = Telewhite::GlassTuningRef();
	const auto ratio = style::DevicePixelRatio();
	if (_telewhiteSheetImage.isNull()
		|| _telewhiteSheetDesign != design.revision
		|| _telewhiteSheetImage.devicePixelRatio() != ratio
		|| _telewhiteSheetFrost != frostKey
		|| _telewhiteSheetPlace != place
		|| _telewhiteSheetOuter != outer
		|| _telewhiteSheetVersion != version) {
		const auto bg = st::mainMenuBg->c;
		_telewhiteSheetImage = Telewhite::SheetGlass(
			frost,
			place,
			outer,
			ratio,
			style::ConvertScaleExact(Telewhite::kSheetRadius),
			bg,
			(bg.lightnessF() < 0.5),
			style::ConvertScaleExact(1.),
			design.tint,
			design.shine,
			design.blurRadius);
		if (_telewhiteSheetImage.isNull()) {
			return false;
		}
		_telewhiteSheetDesign = design.revision;
		_telewhiteSheetFrost = frostKey;
		_telewhiteSheetPlace = place;
		_telewhiteSheetOuter = outer;
		_telewhiteSheetVersion = version;
	}
	p.drawImage(
		clip.topLeft(),
		_telewhiteSheetImage,
		QRect(clip.topLeft() * ratio, clip.size() * ratio));
	return true;
}

void MainMenu::drawName(Painter &p) {''')

# A row of a glass sheet: no background, a capsule under the cursor.
_place(
    SHEETS,
    BUTTONS,
    r'''#include "ui/round_rect.h"

#include <QtGui/QtEvents>''',
    r'''#include "ui/round_rect.h"

// Telewhite: the sheets, see Telegram/build/telewhite_patch_batch53.py.
#include "../../../SourceFiles/telewhite/telewhite_sheet.h"

#include <QtGui/QtEvents>''')
_place(
    SHEETS,
    BUTTONS,
    r'''	paintBg(p, e->rect(), paintOver);

	paintRipple(p, 0, 0);

	const auto outerw = width();
	paintText(p, paintOver, outerw);''',
    r'''	if (Telewhite::InsideGlassSheet(this)) {
		// Telewhite: a row of a glass sheet has no background of its
		// own, under the cursor it is a rounded capsule.
		const auto capsule = Telewhite::SheetRowCapsule(
			QRectF(rect()),
			style::ConvertScaleExact(1.));
		auto color = _st.textFg->c;
		auto hq = PainterHighQualityEnabler(p);
		if (paintOver) {
			color.setAlphaF(0.08f);
			p.fillPath(capsule, color);
		}
		color.setAlphaF(0.1f);
		p.setClipPath(capsule);
		paintRipple(p, 0, 0, &color);
		p.setClipping(false);
	} else {
		paintBg(p, e->rect(), paintOver);

		paintRipple(p, 0, 0);
	}

	const auto outerw = width();
	paintText(p, paintOver, outerw);''')

# A toast: a capsule with the rim of the glass.
_place(
    TOASTS,
    TOAST,
    r'''#include "styles/style_widgets.h"''',
    r'''#include "styles/style_widgets.h"

// Telewhite: the sheets, see Telegram/build/telewhite_patch_batch53.py.
#include "../../../SourceFiles/telewhite/telewhite_sheet.h"''')
_place(
    TOASTS,
    TOAST,
    r'''	auto hq = PainterHighQualityEnabler(p);
	_roundRect.paint(p, rect());''',
    r'''	auto hq = PainterHighQualityEnabler(p);
	if (Telewhite::SheetGlassEnabled()) {
		// Telewhite: a capsule of the lifted color with a thin rim.
		Telewhite::SheetToast(
			p,
			QRectF(rect()),
			st::toastBg->c,
			style::ConvertScaleExact(1.));
		return;
	}
	_roundRect.paint(p, rect());''')

# The emoji panel: the soft material over what lies under the panel.
_edit(
    PANEL_H,
    r'''	void telewhitePaintGlass(QPainter &p, bool full);''',
    r'''	void telewhitePaintGlass(QPainter &p, bool full);
	void telewhiteGrabBehind();
	[[nodiscard]] int telewhiteRadius() const;''')
_edit(
    PANEL_H,
    r'''	QImage _telewhiteGlassFrame;''',
    r'''	QImage _telewhiteGlassFrame;
	QImage _telewhiteBehind;''')
_place(
    EMOJI,
    PANEL,
    r'''#include "chat_helpers/tabbed_panel.h"

#include "ui/widgets/shadow.h"''',
    r'''#include "chat_helpers/tabbed_panel.h"

#include "telewhite/telewhite_sheet.h"
#include "ui/widgets/shadow.h"''')
_place(
    EMOJI,
    PANEL,
    r'''	_selector->setParent(this);
	_selector->setRoundRadius(st::emojiPanRadius);''',
    r'''	_selector->setParent(this);
	_selector->setRoundRadius(telewhiteRadius());''')
_place(
    EMOJI,
    PANEL,
    r'''			st::emojiPanRadius);
		_showAnimation->setCornerMasks(Images::CornersMask(st::emojiPanRadius));''',
    r'''			telewhiteRadius());
		_showAnimation->setCornerMasks(Images::CornersMask(telewhiteRadius()));''')
_place(
    EMOJI,
    PANEL,
    r'''		_selector->showStarted();
		moveHorizontally();
		raise();
		show();
		startShowAnimation();''',
    r'''		_selector->showStarted();
		moveHorizontally();
		telewhiteGrabBehind();
		raise();
		show();
		startShowAnimation();''')
_place(
    EMOJI,
    PANEL,
    r'''		moveHorizontally();
		startShowAnimation();
		show();''',
    r'''		moveHorizontally();
		telewhiteGrabBehind();
		startShowAnimation();
		show();''')
_edit(
    PANEL,
    r'''		_shadow.paint(p, innerRect(), st::emojiPanRadius);''',
    r'''		_shadow.paint(p, innerRect(), telewhiteRadius());''')
_edit(
    PANEL,
    r'''		{
			auto q = QPainter(&frame);
			q.translate(-inner.x(), -inner.y());
			const auto painted = Telewhite::PaintGlassPanel(
				q,
				this,
				inner,
				_telewhiteGlass,
				st::emojiPanBg->c,
				true);
			if (!painted) {
				q.fillRect(inner, st::emojiPanBg);
			}
			q.resetTransform();
			q.setCompositionMode(QPainter::CompositionMode_DestinationIn);
			auto hq = PainterHighQualityEnabler(q);
			q.setPen(Qt::NoPen);
			q.setBrush(Qt::white);
			const auto radius = float64(st::emojiPanRadius);
			q.drawRoundedRect(
				QRectF(0., 0., inner.width(), inner.height()),
				radius,
				radius);
		}
		_telewhiteGlassFrame = std::move(frame);
	}
	p.drawImage(inner.topLeft(), _telewhiteGlassFrame);
}''',
    r'''		{
			// Batch 53: the soft material over what lies under the
			// panel, the corners are cut for real, the rim is the last.
			auto q = QPainter(&frame);
			const auto area = QRectF(0., 0., inner.width(), inner.height());
			auto frosted = !_telewhiteBehind.isNull();
			if (frosted) {
				q.setRenderHint(QPainter::SmoothPixmapTransform);
				q.drawImage(area, _telewhiteBehind);
			} else {
				q.translate(-inner.x(), -inner.y());
				frosted = Telewhite::PaintGlassBackdrop(
					q,
					this,
					inner,
					_telewhiteGlass);
				q.resetTransform();
			}
			const auto bg = st::emojiPanBg->c;
			auto look = Telewhite::GlassLook(bg.lightnessF() < 0.5);
			look.tint = std::min(look.tint + 0.2, 1.);
			Telewhite::SheetPanel(
				q,
				area,
				double(telewhiteRadius()),
				bg,
				look,
				frosted,
				style::ConvertScaleExact(1.));
		}
		_telewhiteGlassFrame = std::move(frame);
	}
	p.drawImage(inner.topLeft(), _telewhiteGlassFrame);
}

// Batch 53: the glass shows what lies under the panel, a frosted copy
// of that part of the window is taken right before the panel is shown.
void TabbedPanel::telewhiteGrabBehind() {
	_telewhiteBehind = QImage();
	const auto outer = parentWidget();
	if (!outer || !_selector->property("telewhiteGlass").toBool()) {
		return;
	}
	const auto place = innerRect().translated(pos());
	if (place.isEmpty() || !outer->rect().contains(place)) {
		return;
	}
	_telewhiteBehind = Telewhite::SheetFrost(
		Ui::GrabWidgetToImage(outer, place),
		4);
}

int TabbedPanel::telewhiteRadius() const {
	return _selector->property("telewhiteGlass").toBool()
		? std::max(
			int(st::emojiPanRadius),
			style::ConvertScale(Telewhite::kSheetPanelRadius))
		: int(st::emojiPanRadius);
}''')

# The search of the glass panel floats, there is no opaque area around
# its pill, and no lines go across the panel.
_edit(
    SELECTOR,
    r'''	static const auto result = [] {
		auto copy = st::defaultEmojiPan;
		copy.bg = st::transparent;
		copy.categoriesBg = st::transparent;
		return copy;
	}();''',
    r'''	// Batch 53: the search is a floating pill of a neutral gray, the
	// opaque area around it was seen over the glass.
	static const auto pill = style::owned_color(QColor(127, 127, 127, 46));
	static const auto result = [] {
		auto copy = st::defaultEmojiPan;
		copy.bg = st::transparent;
		copy.categoriesBg = st::transparent;
		copy.search.outer = st::transparent;
		copy.search.bg = pill.color();
		return copy;
	}();''')
_edit(
    SELECTOR,
    r'''	if (&_st == &TelewhiteGlassEmojiPan()) {
		setProperty("telewhiteGlass", true);
	}''',
    r'''	if (&_st == &TelewhiteGlassEmojiPan()) {
		setProperty("telewhiteGlass", true);
		// Batch 53: no lines across the glass panel.
		if (_topShadow) {
			_topShadow->setProperty("telewhiteGlassLine", true);
		}
		_bottomShadow->setProperty("telewhiteGlassLine", true);
	}''')

# The description of the toggle names the new places.
_edit(
    SETTINGS,
    r'''капсулы в\u00A0списке чатов и\u00A0профиль. Сквозь стекло видны сообщения и\u00A0обои.''',
    r'''капсулы в\u00A0списке чатов, профиль, левое меню, панель эмодзи и\u00A0уведомления. Окна настроек и\u00A0диалоги лежат над размытым окном. Сквозь стекло видны сообщения и\u00A0обои.''')

FEATURES = [
    {
        'id': 'glass-sheets',
        'title': 'the frosted window under the layers, the main menu as a glass sheet',
        'pieces': SHEETS,
    },
    {
        'id': 'glass-toast',
        'title': 'a toast: a capsule with the rim of the glass',
        'pieces': TOASTS,
    },
    {
        'id': 'glass-emoji-soft',
        'title': 'the emoji panel: the soft material over the messages',
        'pieces': EMOJI,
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
