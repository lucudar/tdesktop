'''
This file is part of Telewhite, a fork of Telegram Desktop.

For license and copyright information please follow this link:
https://github.com/telegramdesktop/tdesktop/blob/master/LEGAL

Batch 79: the glass of a chat does not blink and does not switch.

Wkn, 18.12.2026: the glass must work steadily. Two causes were found
in the code of the live glass (batch 56):

1. Whether the bars read the pixels of the window was one flag for the
   whole application. A chat in its own window or on a screen of another
   scale set it to false on every paint and the main window set it back:
   the list was rendered for the glass and dropped again all the time,
   the bars switched between the two kinds of glass. Now the flag is kept
   by each window.
2. When a live island could not be made in this pass (a part of the bar
   is painted, the size or the tint changed, the bars were opaque, a grab
   for an animation) and no island of the same kind was kept, the bar was
   painted by the other kind of glass: the wallpaper without the messages,
   since the list is not rendered for the live bars. That blinked for a
   frame. Now the old island of the same size is shown and the bar is
   painted again once, as a whole, to make the new one.
See telewhite_patch.py for the format and docs/TELEWHITE_BATCH_79.md.
'''
import os
import sys

import telewhite_patch
import telewhite_patch_batch78

BACKDROP = 'Telegram/SourceFiles/telewhite/telewhite_glass_backdrop.h'
SNOWFALL = 'Telegram/SourceFiles/telewhite/telewhite_snowfall.cpp'

FEATURES = [
    {
        'id': 'glass-live-window',
        'title': 'each window knows whether its glass bars are live',
        'pieces': [
            {
                'file': BACKDROP,
                'find': '''[[nodiscard]] inline bool &GlassLiveOk() {
	static auto result = false;
	return result;
}''',
                'replace': '''// Batch 79: kept by each window, not one flag for all of them.
inline constexpr auto kGlassLiveProperty = "telewhiteGlassLive";
inline constexpr auto kGlassRefreshProperty = "telewhiteGlassRefresh";

[[nodiscard]] inline bool GlassLiveOk(const QWidget *widget) {
	const auto window = widget ? widget->window() : nullptr;
	return window && window->property(kGlassLiveProperty).toBool();
}

inline void SetGlassLiveOk(QWidget *widget, bool ok) {
	const auto window = widget ? widget->window() : nullptr;
	if (window && (window->property(kGlassLiveProperty).toBool() != ok)) {
		window->setProperty(kGlassLiveProperty, ok);
	}
}

// Batch 79: one whole repaint of a bar for each new key of its island.
inline void GlassLiveRefresh(QWidget *widget, quint64 key) {
	const auto value = QVariant::fromValue(qulonglong(key));
	if (!widget || (widget->property(kGlassRefreshProperty) == value)) {
		return;
	}
	widget->setProperty(kGlassRefreshProperty, value);
	QTimer::singleShot(16, widget, [=] {
		widget->update();
	});
}''',
            },
            {
                'file': BACKDROP,
                'find': '''// The picture of the window can't be read here at all.
			GlassLiveOk() = false;''',
                'replace': '''// The picture of the window can't be read here at all.
			SetGlassLiveOk(widget.get(), false);''',
            },
            {
                'file': BACKDROP,
                'find': '''// A window of another pixel ratio: as before.
		GlassLiveOk() = false;''',
                'replace': '''// A window of another pixel ratio: as before.
		SetGlassLiveOk(widget.get(), false);''',
            },
            {
                'file': BACKDROP,
                'find': '''const auto hash = LiveHash(reduced);
	GlassLiveOk() = true;''',
                'replace': '''const auto hash = LiveHash(reduced);
	SetGlassLiveOk(widget.get(), true);''',
            },
            {
                'file': SNOWFALL,
                'find': '''GlassLiveOk() ? 0 : std::min(_inset + margin, _scroll->height()));''',
                'replace': '''GlassLiveOk(_section.get())
			? 0
			: std::min(_inset + margin, _scroll->height()));''',
            },
            {
                'file': SNOWFALL,
                'find': '''if (!GlassLiveOk()) {
			widget->update();
		}''',
                'replace': '''if (!GlassLiveOk(_section.get())) {
			widget->update();
		}''',
            },
        ],
    },
    {
        'id': 'glass-live-stale',
        'title': 'a live bar keeps its old island instead of blinking',
        'pieces': [
            {
                'file': BACKDROP,
                'find': '''const auto cached = [&] {
		if (cache.live.isNull() || (cache.liveKey != key)) {
			return false;
		}
		p.drawImage(rect.topLeft(), cache.live);
		return true;
	};''',
                'replace': '''const auto cached = [&] {
		if (!cache.live.isNull() && (cache.liveKey == key)) {
			p.drawImage(rect.topLeft(), cache.live);
			return true;
		}
		// Batch 79: the old island till a whole repaint, not the other glass.
		GlassLiveRefresh(widget.get(), key);
		if (cache.live.isNull() || (cache.live.size() != rect.size() * ratio)) {
			return false;
		}
		p.drawImage(rect.topLeft(), cache.live);
		return true;
	};''',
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
