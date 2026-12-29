"""Telewhite build-time adaptations for Telegram Desktop 7.6."""
import telewhite_patch
import telewhite_patch_batch80

SOURCE = 'Telegram/SourceFiles/'
UI = 'Telegram/lib_ui/ui/'
_features = {f['id']: f['pieces'] for f in telewhite_patch.FEATURES}


def _change(name, index, before, after):
    piece = _features[name][index]
    for key in ('find', 'replace'):
        if before not in piece[key]:
            raise RuntimeError(f'{name}[{index}] missing {before!r} in {key}')
        piece[key] = piece[key].replace(before, after)


def _patch(path, before, after):
    return {'file': path, 'find': before, 'replace': after}


def _insert(path, before, addition):
    return _patch(path, before, before + '\n' + addition)


for index in (1, 2, 4, 5):
    _change('glass-bars', index, 'Painter', 'QPainter')
_change('glass-sheets', 15, 'drawName(Painter &p)', 'drawName(QPainter &p)')
_change('search-glass', 5, 'Painter(parent)', 'QPainter(parent)')
_change('notify-glass', 2, 'Painter p(this);', 'auto p = QPainter(this);')
_change('notify-glass', 6, 'Painter p(&_cache);', 'auto p = QPainter(&_cache);')
_change('notify-glass', 0, 'platform/platform_notifications_manager.h',
        'base/platform/base_platform_last_input.h')
_change('glass-menu-items', 2, 'ui/qt_object_factory.h', 'ui/widgets/labels.h')
_change('glass-emoji-soft', 0, 'ui/widgets/shadow.h', 'base/options.h')
_change('snow-steady', 3, 'ui/effects/animations.h', 'tgw/tgw_runtime.h')
_change('ghost-read-scope', 7, 'bool generateLocal = true;', 'bool keepReply = false;')
_change('start-file-wait', 1, 'ReportPath.toStdWString()', 'ReportPathNative()')
_change('translate-smart', 2, '#ifndef TDESKTOP_DISABLE_SPELLCHECK',
        '\tconst auto result = Platform::Language::Recognize(text);')
_features['glass-menus'][2]['count'] = 1

# Upstream now moves the composer before resizing the scroll area.
_chat = _features['chat-glass']
_section = _chat[3]['file']
_chat[3] = _patch(_section, 'const auto scrollHeight = bottom - top;',
    '''const auto glassInsetWas = Telewhite::GlassScrollInset(_scroll.get());
	const auto glassTop = Telewhite::GlassScrollTop(
		_scroll.get(),
		top,
		!_subsectionTabs);
	const auto scrollHeight = bottom - glassTop;''')
_chat.append(_patch(_section, '''_scroll->move(tabsLeftSkip, glassTop);
	if (_scroll->size() != scrollSize) {''',
    '''_scroll->move(tabsLeftSkip, glassTop);
	if (_scroll->size() != scrollSize
		|| glassInsetWas != Telewhite::GlassScrollInset(_scroll.get())) {'''))
_chat[9] = _patch(_chat[9]['file'],
    '''(_minHeight > full) ? (_minHeight - full) : 0,
		keptRoom());''',
    '''_minHeight - full,
		std::max(keptRoom(), Telewhite::GlassScrollInset(parentWidget())));''')

for index, field, callback in (
        (0, '_field.data()', 'showSlowmodeError()'),
        (2, '_field', '_showSlowmodeError && _showSlowmodeError()')):
    _before = '}, [=] {\n\t\treturn ' + callback + ';\n\t});'
    _features['dictation'][index] = _patch(
        _features['dictation'][index]['file'], _before,
        '''}, [=] {
		if (Telewhite::StartDictation(
				''' + field + ''',
				_send->type() == Ui::SendButton::Type::Record)) {
			return true;
		}
		return ''' + callback + ''';
	});''')

# This check moved below the dependency scan, next to the language lookup.
_translate = _features['translate-smart']
_translate[6]['find'] = '''if (item->translationShowRequiresCheck(_bunchTranslatedTo)) {
		_switchTranslations[item] = _bunchTranslatedTo;
	}
	''' + _translate[6]['find'].lstrip()
del _translate[5]
_progress = _features['connecting-glass'][1]
_progress['replace'] = '''setAttribute(Qt::WA_OpaquePaintEvent, false);
	''' + _progress['replace']

_folders = _features['glass-folders']
_folders[2] = _patch(_folders[2]['file'],
    '''const auto color = anim::color(
					_st.labelFg,
					_st.labelFgActive,
					active);''',
    '''const auto color = telewhitePill
					? st::activeButtonFg->c
					: anim::color(_st.labelFg, _st.labelFgActive, active);''')
_change('perf-slow-events', 3, 'return QApplication::notify(receiver, e);\n\t}',
    '''return QApplication::notify(receiver, e);
	}
	if (e->type() == QEvent::ApplicationDeactivate
		&& Test::KeepPopupsOnDeactivate()) {
		return true;
	}''')
_audio = _features['audio-close-thread']
_audio[0] = _insert(_audio[0]['file'], '#include <alc.h>',
    '\n#include <atomic>\n#include <chrono>\n#include <thread>')
for key in ('find', 'replace'):
    _audio[1][key] = _audio[1][key].removesuffix('\n}') + (
        '\n\tAudioFrequency = Player::kDefaultFrequency;')

_photo = _features['photo-decode-thread']
_photo[6] = _patch(_photo[6]['file'],
    '''if (!readImage || value.startsWith(kPartialPrefix)) {
				callback(std::move(value), {}, {});
				return;
			}
			crl::async([
				value = std::move(value),
				done = std::move(callback)
			]() mutable {
				auto read = Images::Read({ .content = value });''',
    '''const auto partial = value.startsWith(kPartialPrefix);
			if (!readImage
				|| (partial && value.size() - kPartialPrefixSize < telewhiteLoadSize)) {
				callback(std::move(value), {}, {});
				return;
			}
			crl::async([
				partial,
				telewhiteLoadSize,
				value = std::move(value),
				done = std::move(callback)
			]() mutable {
				const auto bytes = partial
					? QByteArray::fromRawData(
						value.constData() + kPartialPrefixSize,
						value.size() - kPartialPrefixSize)
					: value;
				auto read = Images::Read({
					.content = LoadedImageContent(bytes, telewhiteLoadSize),
				});''')
_streaming = _features['streaming-close-fast']
_streaming[1] = _patch(_streaming[1]['file'],
    '''finalizeCache();
	if (_cacheHelper) {
		_cache->sync();''',
    '''finalizeCache();
	if (_cacheHelper && Core::Quitting()) {
		_cache->sync();''')

_update = _features['update-button']
_button = SOURCE + 'dialogs/ui/dialogs_bottom_button.cpp'
_update[2]['file'] = _button
_update.append(_insert(_button, '#include "ui/painter.h"',
    '''#include "telewhite/telewhite_glass.h"
#include <QtGui/QPainterPath>'''))

_transcribe = _features['transcribe-own']
_transcribe[1] = _patch(_transcribe[1]['file'],
    '''return transcriptionId
		&& _session->settings().isTranscriptionRated(transcriptionId);''',
    '''return !transcriptionId
		|| _session->settings().isTranscriptionRated(transcriptionId);''')
_transcribe[9] = _insert(_transcribe[9]['file'],
    '''requestVoiceMessagesResize();
		}, _lifetime);''',
    '''
		Telewhite::TranscribeChanges(
		) | rpl::on_next([=] {
			requestVoiceMessagesResize();
		}, _lifetime);''')

_contact = _features['contact-status-glass']
_change('contact-status-glass', 2, '(tr::now).toUpper()', '(tr::now, tr::upper)')
for key in ('find', 'replace'):
    _snippet = _contact[2][key]
    _extra = _snippet[_snippet.index(', _share('):_snippet.index(', _report(')]
    _contact[2][key] = _snippet.replace(', _share(',
        _extra.replace(', _share(', ', _notSpam(').replace('contact_share', 'contact_not_spam')
        + ', _share(')
    _snippet = _contact[5][key]
    _line = _snippet[_snippet.index('\n'):_snippet.index('\n\t}, lifetime());')]
    _contact[5][key] = _snippet.replace('\n\t}, lifetime());', '''
	}, lifetime());
	_explanationInfo->paintRequest(
	) | rpl::on_next([raw = _explanationInfo.data()](QRect clip) {'''
        + _line + '\n\t}, lifetime());', 1)

# The zero-width guard is already in 7.5.4. Avoid regenerating the random
# length when the parent reports the same width during a relayout.
_features['skeleton-thin-width'][:] = [_patch(
    SOURCE + 'ui/effects/skeleton_rows.cpp',
    '''widget->widthValue(
	) | rpl::on_next([=](int width) {
		state->lastLineWidth = (width < 2)''',
    '''widget->widthValue(
	) | rpl::distinct_until_changed() | rpl::on_next([=](int width) {
		state->lastLineWidth = (width < 2)''')]

# The old SectionStack became a shared widget. Supply the card wrapper
# only for profile pages. Keep the original part as the visibility source.
_blocks = UI + 'wrap/vertical_blocks.cpp'
_profile = SOURCE + 'info/profile/info_profile_inner_widget.cpp'
_stories = SOURCE + 'info/stories/info_stories_inner_widget.cpp'
_features['glass-profile'][:3] = [
    _insert(UI + 'wrap/vertical_blocks.h', 'bool closingDivider = false;',
        '''		Fn<object_ptr<RpWidget>(object_ptr<RpWidget>)> wrapPart;
		int partGap = 0;'''),
    _patch(_blocks, 'const auto raw = layout->add(std::move(part.widget));',
        '''const auto raw = part.widget.data();
	layout->add(args.wrapPart
		? args.wrapPart(std::move(part.widget))
		: std::move(part.widget));'''),
    _insert(_blocks, '[[nodiscard]] FlatLabel *label() const;',
        '\tvoid setTransparent() { _transparent = true; }'),
    _insert(_blocks, 'bool _resizing = false;', '\tbool _transparent = false;'),
    _insert(_blocks, 'void Divider::paintEvent(QPaintEvent *e) {',
        '''	if (_transparent) {
		return;
	}'''),
    _insert(_blocks, 'object_ptr<Divider>(layout, args.skip, text)));',
        '''	if (args.wrapPart) {
		wrap->entity()->setTransparent();
	}'''),
]
_page = _features['glass-page-stack']
_page.clear()
for path, owner in ((_profile, 'result.data()'), (_stories, '_top')):
    _page.append(_insert(path, '#include "ui/wrap/vertical_layout.h"',
        '#include "telewhite/telewhite_profile_ios.h"'))
    _page.append(_patch(path, '''auto blocks = Ui::VerticalBlocks(''' + owner + ''', {
		.skip = skip,
		.duration = st::infoSlideDuration,
	});''',
        '''auto blocks = Telewhite::MakeProfileBlocks(
		''' + owner + ''',
		skip,
		st::infoSlideDuration);'''))

_features['profile-card-gaps'][:] = [
    _insert(_blocks, 'QPointer<SlideWrap<Divider>> divider;',
        '\t\tQPointer<SlideWrap<>> gap;'),
    _patch(_blocks, 'const auto raw = part.widget.data();',
        '''auto gap = static_cast<SlideWrap<>*>(nullptr);
	if (args.partGap > 0 && !items.empty()) {
		gap = layout->add(object_ptr<SlideWrap<>>(
			layout,
			CreateSkipWidget(layout, args.partGap)));
		if (args.duration) {
			gap->setDuration(*args.duration);
		}
		gap->hide(anim::type::instant);
	}
	const auto raw = part.widget.data();'''),
    _patch(_blocks, 'items.push_back({ .kind = Kind::Part, .part = raw, .slide = slide });',
        'items.push_back({ .kind = Kind::Part, .part = raw, .slide = slide, .gap = gap });'),
    _patch(_blocks, '''auto changed = false;
	for (const auto &item : items) {
		const auto wrap = item.divider.data();''',
        '''auto changed = false;
	auto precedingPart = false;
	for (const auto &item : items) {
		if (const auto gap = item.gap.data()) {
			const auto show = item.visible && precedingPart;
			if (gap->toggled() != show) {
				gap->toggle(show, animated);
				changed = true;
			}
		}
		if (item.visible) {
			precedingPart = (item.kind == Kind::Part);
		}
		const auto wrap = item.divider.data();'''),
]

_smtc = 'Telegram/lib_base/base/platform/'
_win = _smtc + 'win/base_system_media_controls_win.cpp'
telewhite_patch.FEATURES.append({
    'id': 'media-cover-worker',
    'title': 'encode Windows media artwork away from the UI thread',
    'pieces': [
        _insert(_win, '#include "base/weak_ptr.h"',
            '\n#include <crl/crl_async.h>\n#include <crl/crl_on_main.h>'),
        _insert(_smtc + 'base_platform_system_media_controls.h',
            'private:\n\tstruct Private;', '''
#ifdef Q_OS_WIN
	void setThumbnailBytes(const QByteArray &bytes);
#endif'''),
        _patch(_win, '''auto thumbStream = winrt::Streams::InMemoryRandomAccessStream();
	_private->iconDataWriter = winrt::Streams::DataWriter(thumbStream);

	const auto bitmapRawData = [&] {
		QByteArray bytes;
		QBuffer buffer(&bytes);
		buffer.open(QIODevice::WriteOnly);
		thumbnail.save(&buffer, "JPG", 87);
		buffer.close();
		return std::vector<unsigned char>(bytes.begin(), bytes.end());
	}();

	WinRT::Try([&] {
		_private->iconDataWriter.WriteBytes(bitmapRawData);''',
            '''crl::async([=] {
		constexpr auto kMaxSide = 512;
		const auto cover = (thumbnail.width() > kMaxSide
				|| thumbnail.height() > kMaxSide)
			? thumbnail.scaled(
				kMaxSide,
				kMaxSide,
				Qt::KeepAspectRatio,
				Qt::SmoothTransformation)
			: thumbnail;
		auto bytes = QByteArray();
		auto buffer = QBuffer(&bytes);
		if (!buffer.open(QIODevice::WriteOnly)
			|| !cover.save(&buffer, "JPG", 87)) {
			return;
		}
		buffer.close();
		crl::on_main(weak, [=, bytes = std::move(bytes)] {
			setThumbnailBytes(bytes);
		});
	});
}

void SystemMediaControls::setThumbnailBytes(const QByteArray &bytes) {
	const auto weak = base::make_weak(&_private->thumbnailGuard);
	WinRT::Try([&] {
		auto thumbStream = winrt::Streams::InMemoryRandomAccessStream();
		_private->iconDataWriter = winrt::Streams::DataWriter(thumbStream);
		_private->iconDataWriter.WriteBytes(
			winrt::array_view<const uint8_t>(
				reinterpret_cast<const uint8_t*>(bytes.constData()),
				uint32_t(bytes.size())));'''),
    ],
})

_tweaks = SOURCE + 'telewhite/telewhite_tweaks.cpp'
_glass = SOURCE + 'telewhite/telewhite_glass_backdrop.h'
telewhite_patch.FEATURES.append({
    'id': 'rounded-glass',
    'title': 'align live and fallback glass edges and refresh on scale changes',
    'pieces': [
        _patch(_tweaks, 'constexpr auto kGlassRowRadius = 12;',
            'constexpr auto kGlassRowRadius = 16;'),
        _patch(_tweaks, 'constexpr auto kCardRadius = 14;',
            'constexpr auto kCardRadius = 18;'),
        _patch(_tweaks, 'constexpr auto kIosCardRadius = 20;',
            'constexpr auto kIosCardRadius = 23;'),
        _patch(UI + 'widgets/popup_menu.cpp',
            'copy.radius = std::max(copy.radius, st::roundRadiusLarge * 7 / 3);',
            'copy.radius = std::max(copy.radius, st::roundRadiusLarge * 3);'),
        dict(_patch(_glass,
            '''std::clamp(chosen, 8, top ? 22 : 16)
		: (top ? 18 : 15)''',
            '''std::clamp(chosen, 8, top ? 26 : 22)
		: (top ? 22 : 18)'''), count=2),
        _insert(_glass, 'key = GlassKeyMix(key, GlassTuningRef().revision);',
            '''	key = GlassKeyMix(key, quint64(style::PaletteVersion()));
	key = GlassKeyMix(key, quint64(style::Scale()));
	key = GlassKeyMix(key, quint64(style::DevicePixelRatio()));'''),
        _insert(_glass,
            'auto key = GlassKeyMix(GlassTuningRef().revision, quint64(tint.rgba()));',
            '''	key = GlassKeyMix(key, quint64(style::PaletteVersion()));
	key = GlassKeyMix(key, quint64(reinterpret_cast<quintptr>(section)));'''),
    ],
})

_snowfall = SOURCE + 'telewhite/telewhite_snowfall.cpp'
_stalls = SOURCE + 'telewhite/telewhite_stall.h'
_version_headers = '''#include "telewhite/telewhite_build_info.h"
#include "telewhite/telewhite_build_number.h"'''
telewhite_patch.FEATURES.append({
    'id': 'perf-build-identity',
    'title': 'identify the exact build and matching linker map in timing logs',
    'pieces': [
        _insert(_snowfall, '#include "telewhite/telewhite_snowfall.h"', _version_headers),
        _insert(_stalls, '#include "telewhite/telewhite_live.h"', _version_headers),
        _patch(_snowfall, 'perf.header = u"batch 75, scale %1, ratio %2"_q.arg(',
            '''perf.header = QStringLiteral("build b" TELEWHITE_BUILD_NUMBER
				", source " TELEWHITE_SOURCE_SHA ", scale %1, ratio %2").arg('''),
        _patch(_stalls, '"# Telewhite, the stacks of the long events: batch 75."',
            '''"# Telewhite, the stacks of the long events: build b"
		TELEWHITE_BUILD_NUMBER ", source " TELEWHITE_SOURCE_SHA "."'''),
    ],
})

# Telegram 7.6 stores the right panel state per window.
_third = _features['third-column-later'][2]
_third['replace'] = _third['replace'].replace(
    'const auto &settings = Core::App().settings();',
    'const auto &columns = _controller->columns();'
).replace('settings.tabbedSelectorSectionEnabled()', 'columns.tabbedSelectorSectionEnabled()'
).replace('settings.thirdSectionInfoEnabled()', 'columns.thirdSectionInfoEnabled()')

_change('hide-blocked', 1, 'return isHiddenByGroup()',
        'return isHiddenByGroup() || PendingRemoval(data())')
_change('ghost-read-scope', 7, 'bool keepReply = false;', 'bool fromOutsideChat = false;')
_change('profile-ios-collapse', 1, '\n\t\tpaintStoryOutline(p, geometry);\n\t}', '')
_change('translate-smart', 1, 'Core::App().settings().translateButtonEnabled()',
        'TranslateButtonEnabled(session)')
_tracker = _features['translate-smart']
_tracker[5] = _patch(_tracker[5]['file'],
    'const auto to = excluded ? LanguageId() : _shownTo;',
    """const auto own = !news
		&& _shownTo
		&& entry.language
		&& Telewhite::Enabled(Telewhite::Mod::TranslateSmart)
		&& Telewhite::TranslateOwn(
			*entry.language,
			Core::App().settings().skipTranslationLanguages());
	const auto to = (excluded || own) ? LanguageId() : _shownTo;""")
_tracker[6] = _patch(_tracker[6]['file'],
    'entry.language = Platform::Language::Recognize(entry.text);',
    'entry.language = TelewhiteRecognize(entry.text);')
_change('search-glass', 4, '_select->setQueryChangedCallback(', 'setupQueryChangedCallback();')
_change('search-glass', 7, '_current.value(',
        'const auto nextStep = [=] { return _currentRemoved ? 0 : 1; };')
_change('update-button', 1,
        'if (!Core::UpdaterDisabled()) {\n\t\tCore::UpdateChecker checker;',
        'if (_layout != Layout::Child && !Core::UpdaterDisabled()) {\n\t\tusing Checker = Core::UpdateChecker;')
