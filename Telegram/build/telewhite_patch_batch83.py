"""Shared liquid surfaces in the UI library and Info stack."""
import telewhite_patch

UI = 'Telegram/lib_ui/ui/widgets/'
_features = {f['id']: f['pieces'] for f in telewhite_patch.FEATURES}


def _patch(path, before, after):
    return {'file': path, 'find': before, 'replace': after}


def _include(path, header, extra):
    before = '#include "' + header + '"'
    return _patch(path, before, before + '\n\n#include "' + extra + '"')


# Override the older rectangular highlights in place. Earlier patches
# still match when configure is run again on the same checkout.
_items = _features['glass-menu-items']
_action = UI + 'menu/menu_action.cpp'
_multi = UI + 'menu/menu_multiline_action.cpp'
_menu = '../../../../SourceFiles/telewhite/telewhite_menu.h'
_surface = '../../../SourceFiles/telewhite/telewhite_surface.h'
_items[0] = _include(_action, 'ui/widgets/menu/menu_action.h', _menu)
_items[1]['replace'] = '''void Action::paintBackground(QPainter &p, bool selected) {
	if (Telewhite::GlassMenuItem(this)) {
		if (selected) {
			Telewhite::GlassSurface(
				QRect(0, 0, width(), _height),
				st::roundRadiusLarge,
				Telewhite::SurfaceKind::Row).paint(p, _st.itemBgOver->c, true);
		}
		return;
	}
	if (selected && _st.itemBgOver->c.alpha() < 255) {'''
_items[2] = _include(_multi, 'ui/widgets/menu/menu_multiline_action.h', _menu)
_items[3]['replace'] = '''if (Telewhite::GlassMenuItem(this)) {
		Telewhite::PaintMenuItem(p, this, height(), _st, selected, [&] {
			RippleButton::paintRipple(p, 0, 0);
		});
	} else {
		p.fillRect(rect(), selected ? _st.itemBgOver : _st.itemBg);
		RippleButton::paintRipple(p, 0, 0);
	}'''
_items.append(_patch(_action,
    '''QImage Action::prepareRippleMask() const {
	return Ui::RippleAnimation::RectMask(size());''',
    '''QImage Action::prepareRippleMask() const {
	if (Telewhite::GlassMenuItem(this)) {
		return Ui::RippleAnimation::MaskByDrawer(size(), false, [&](QPainter &p) {
			const auto surface = Telewhite::GlassSurface(
				QRect(0, 0, width(), _height),
				st::roundRadiusLarge,
				Telewhite::SurfaceKind::Row);
			p.drawPath(surface.path());
		});
	}
	return Ui::RippleAnimation::RectMask(size());'''))

# The layer already owns the blurred backdrop. Sample the correct
# subrect instead of capturing the Settings widgets on every scroll.
for _piece in _features['glass-profile-page']:
    if _piece['file'].endswith('/info_content_widget.cpp'):
        for _rect in ('e->rect()', 'r + padding'):
            _old = 'Telewhite::PaintProfileBackdrop(p, this, ' + _rect + ');\n\t\t}'
            _new = _old + ''' else if (_controller->section().type() == Section::Type::Settings) {
			Telewhite::SheetFrame::PaintUnder(this, p, ''' + _rect + ''');
		}'''
            _piece['replace'] = _piece['replace'].replace(_old, _new)

_rows = _features['glass-sheets']
_rows.append(_include(UI + 'buttons.cpp', 'ui/widgets/checkbox.h', _surface))
_rows.append(_include(UI + 'box_content_divider.cpp',
                      'ui/widgets/box_content_divider.h', _surface))
_settings = next(piece for piece in _rows if 'SheetRowCapsule' in piece['replace'])
_settings['replace'] = '''if (Telewhite::GlassUiEnabled()) {
		const auto transparent = Telewhite::InsideGlassSheet(this)
			|| Telewhite::InsideSettingsPage(this);
		if (!transparent) {
			paintBg(p, e->rect(), false);
		}
		auto color = _st.textFg->c;
		color.setAlphaF(0.1f);
		Telewhite::PaintSurfaceRow(
			p,
			rect(),
			st::roundRadiusLarge,
			transparent ? color : _st.textBgOver->c,
			paintOver,
			[&] { paintRipple(p, 0, 0, transparent ? &color : nullptr); });
	} else {
		paintBg(p, e->rect(), paintOver);
		paintRipple(p, 0, 0);
	}

	const auto outerw = width();
	paintText(p, paintOver, outerw);'''

# The later sort patch edits the last callback and the rescan after
# it together. Both anchors must include that tail on repeat configure.
for _key in ('find', 'replace'):
    _features['news-channels'][4][_key] += '\n\n\trescan();\n}'

_tip = UI + 'tooltip.cpp'
telewhite_patch.FEATURES.append({
    'id': 'glass-hints',
    'title': 'round tooltips with a legible tint and continuous corners',
    'pieces': [
        _include(_tip, 'ui/widgets/tooltip.h', _surface),
        _patch(_tip,
            '''if (_useTransparency) {
		p.setPen(_st->textBorder);''',
            '''if (_useTransparency && Telewhite::GlassUiEnabled()) {
		Telewhite::GlassSurface(
			rect(),
			st::roundRadiusLarge,
			Telewhite::SurfaceKind::Hint).paint(p, _st->textBg->c);
	} else if (_useTransparency) {
		p.setPen(_st->textBorder);'''),
        _patch(_tip,
            '''p.drawRoundedRect(inner, _st.radius, _st.radius);''',
            '''if (Telewhite::GlassUiEnabled()) {
			Telewhite::GlassSurface(
				inner,
				st::roundRadiusLarge,
				Telewhite::SurfaceKind::Hint).paint(p, _st.bg->c);
		} else {
			p.drawRoundedRect(inner, _st.radius, _st.radius);
		}'''),
    ],
})
