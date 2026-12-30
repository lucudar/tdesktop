"""One glass preference, quiet row feedback and a single layer per sheet."""
import telewhite_patch

_features = {f['id']: f['pieces'] for f in telewhite_patch.FEATURES}


def _piece(group, marker):
    matches = [piece for piece in _features[group] if marker in piece['replace']]
    if len(matches) != 1:
        raise ValueError(f'Expected one {group} piece containing {marker!r}')
    return matches[0]


def _change(piece, old, new):
    if piece['replace'].count(old) != 1:
        raise ValueError(f"Unexpected glass anchor in {piece['file']}: {old[:50]}")
    piece['replace'] = piece['replace'].replace(old, new)


# Batch 32 has already absorbed the later profile controls at this point.
# Omit that insertion altogether, including the two previously hidden rows.
_controls = _piece('settings-batch-32', 'auto glassChats =')
_features['settings-batch-32'].remove(_controls)
_piece('glass-one-toggle', 'glass.about =')['replace'] = (
    '\tglass.about = u"Единое оформление чатов, меню, настроек и профилей. '
    'Стекло, подсветка строк и цвет фона профиля включаются вместе. '
    'Уже открытый профиль нужно открыть заново. Панель эмодзи обновится '
    'после перезапуска."_q;')
for _marker in ('bool Enabled(Mod mod)', 'rpl::producer<bool> EnabledValue(Mod mod)'):
    _change(_piece('glass-one-toggle', _marker), '''	if (mod == Mod::GlassChats || mod == Mod::GlassProfile) {
		mod = Mod::GlassUi;
	}''', '''	mod = EffectiveMod(mod);''')

# Access the master directly on hot paint paths. Keep only the cutout
# above a profile card. Its material is now painted below the content.
_change(_piece('profile-backdrop', 'bool GlassProfileShown() {'),
        'Enabled(Mod::GlassUi) && Enabled(Mod::GlassProfile)', 'GlassUiEnabled()')
_backdrop = _piece('profile-backdrop', 'bool ProfileBlurShown() {')
_change(_backdrop, 'GlassProfileShown() && Enabled(Mod::ProfileBlur)', 'GlassProfileShown()')
_change(_backdrop, '_tintEdge.isValid() && Enabled(Mod::ProfileTint)',
        '_tintEdge.isValid() && GlassUiEnabled()')
_change(_piece('profile-ios', 'int CardRadius()'),
        'Enabled(Mod::ProfileIos)', 'GlassUiEnabled()')
_change(_piece('glass-profile-cards', 'Enabled(Mod::ProfileIos)'),
        'Enabled(Mod::ProfileIos)', 'GlassUiEnabled()')
_overlay = _piece('profile-backdrop', 'void ProfileCard::paintOverlay')
_body = _overlay['replace']
_begin = _body.index('\t// Batch 45:')
_end = _body.index('\tp.fillPath(corners, GlassProfilePage());', _begin)
_change(_overlay, _body[_begin:_end], '''	const auto place = FindProfileBackdrop(_overlay.data());
	const auto ambient = place.backdrop
		? place.backdrop->image()
		: QImage();
''')
_body = _overlay['replace']
_change(_overlay, _body[_body.index('\n\tif (dark && !ios)'):], '}')
_change(_overlay, '\tconst auto dark = (st::windowBg->c.lightnessF() < 0.5);\n', '')
_change(_overlay, 'p.setClipPath(corners);', 'p.setClipPath(corners, Qt::IntersectClip);')

# RippleButton owns the animation. Do not construct a rounded path or
# allocate an antialiased clip for every idle button during a scroll.
_rows = _features['glass-sheets']
_anchor = '''	bool forceRippled() const {
		return _forceRippled;
	}'''
_rows.append({
    'file': 'Telegram/lib_ui/ui/widgets/buttons.h',
    'find': _anchor,
    'replace': _anchor + '''
	[[nodiscard]] bool hasActiveRipple() const {
		return _ripple != nullptr;
	}''',
})
_settings = _piece('glass-sheets', 'Telewhite::PaintSurfaceRow(')
_settings['replace'] = '''Telewhite::PaintSettingsRow(
		p,
		this,
		st::roundRadiusLarge,
		_st.textFg->c,
		_st.textBgOver->c,
		paintOver,
		hasActiveRipple(),
		[&](bool hovered) { paintBg(p, e->rect(), hovered); },
		[&](const QColor *color) { paintRipple(p, 0, 0, color); });

	const auto outerw = width();
	paintText(p, paintOver, outerw);'''
