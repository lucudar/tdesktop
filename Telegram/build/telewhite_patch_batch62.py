'''
This file is part of Telewhite, a fork of Telegram Desktop.

For license and copyright information please follow this link:
https://github.com/telegramdesktop/tdesktop/blob/master/LEGAL

Batch 62, by telewhite_stalls.txt of the build b74 (2.5 hours, 337
events over 12 ms, 11 s in all).

The sound of a notification opens the audio device and half a second
after the sound the device is closed in the main thread, the close
waits for the thread of WASAPI: 37 times by 28 ms. The device is closed
by a thread now, at the quit as before.

The glass zone above the chats list was made again on every call of
Dialogs::Widget::listScrollUpdated(), and a bunch of updates calls it
many times in one event. Now the first call of an event makes the
zone, the rest of them make it once more after the event.

The language of a message for the translation was recognized again
every time a chat was opened, the answers are kept now.
See telewhite_patch.py for the format and docs/TELEWHITE_BATCH_62.md.
'''
import os
import sys

import telewhite_patch
import telewhite_patch_batch61
from telewhite_patch_batch48 import _place

AUDIO = 'Telegram/SourceFiles/media/audio/media_audio.cpp'
DIALOGS_H = 'Telegram/SourceFiles/dialogs/dialogs_widget.h'
DIALOGS = 'Telegram/SourceFiles/dialogs/dialogs_widget.cpp'
LIVE_H = 'Telegram/SourceFiles/telewhite/telewhite_live.h'
STALL_H = 'Telegram/SourceFiles/telewhite/telewhite_stall.h'
SNOWFALL = 'Telegram/SourceFiles/telewhite/telewhite_snowfall.cpp'
TRACKER = ('Telegram/SourceFiles/history/view/'
           'history_view_translate_tracker.cpp')

SOUND = []

_place(
    SOUND,
    AUDIO,
    r'''#include <al.h>
#include <alc.h>

#include <numeric>''',
    r'''#include <al.h>
#include <alc.h>

#include <atomic>
#include <chrono>
#include <numeric>
#include <thread>''')

_place(
    SOUND,
    AUDIO,
    r'''	if (AudioDevice) {
		alcCloseDevice(AudioDevice);
		AudioDevice = nullptr;
	}
}''',
    r'''	if (AudioDevice) {
		// Telewhite, batch 62: the close waits for the thread of the
		// audio backend, 28 ms in the main thread after every sound of
		// a notification. A thread closes the device, at the quit it is
		// closed here after the devices that are still being closed.
		static std::atomic<int> TelewhiteClosing = 0;
		const auto device = AudioDevice;
		AudioDevice = nullptr;
		if (Core::Quitting()) {
			for (auto i = 0; (i != 3000) && (TelewhiteClosing > 0); ++i) {
				std::this_thread::sleep_for(std::chrono::milliseconds(1));
			}
			alcCloseDevice(device);
		} else {
			++TelewhiteClosing;
			std::thread([device] {
				alcCloseDevice(device);
				--TelewhiteClosing;
			}).detach();
		}
	}
}''')

ZONE = []

_place(
    ZONE,
    LIVE_H,
    r'''int eventDepth = 0;''',
    r'''int eventDepth = 0;
	// Batch 62: the number of the event that is handled now.
	quint64 eventSerial = 0;''')

_place(
    ZONE,
    LIVE_H,
    r'''		if ((++perf.eventDepth == 1)
			&& receiver''',
    r'''		if (++perf.eventDepth == 1) {
			++perf.eventSerial;
		}
		if ((perf.eventDepth == 1)
			&& receiver''')

_place(
    ZONE,
    DIALOGS_H,
    r'''	void listScrollUpdated();''',
    r'''	void listScrollUpdated();
	// Telewhite, batch 62: see listScrollUpdated().
	quint64 _telewhiteZoneEvent = 0;
	int _telewhiteZoneTop = -1;
	bool _telewhiteZoneQueued = false;''')

_place(
    ZONE,
    DIALOGS,
    r'''	if (_showAnimation) {
		return;
	}
	const auto telewhiteStarted = Telewhite::PerfNow();''',
    r'''	if (_showAnimation) {
		return;
	}
	// Batch 62: a bunch of updates calls this many times in one event
	// and every call rendered the rows and made the zone. The first
	// call of an event makes it, the rest make it once after the event.
	const auto telewhiteEvent = Telewhite::Perf().eventSerial;
	if (telewhiteEvent
		&& (telewhiteEvent == _telewhiteZoneEvent)
		&& (scrollTop == _telewhiteZoneTop)) {
		if (!_telewhiteZoneQueued) {
			_telewhiteZoneQueued = true;
			InvokeQueued(this, [=] {
				_telewhiteZoneQueued = false;
				// A nested loop of events keeps the number of the event.
				_telewhiteZoneEvent = 0;
				listScrollUpdated();
			});
		}
		return;
	}
	_telewhiteZoneEvent = telewhiteEvent;
	_telewhiteZoneTop = scrollTop;
	const auto telewhiteStarted = Telewhite::PerfNow();''')

_place(
    ZONE,
    SNOWFALL,
    r'''perf.header = u"batch 61, scale %1, ratio %2"_q.arg(''',
    r'''perf.header = u"batch 62, scale %1, ratio %2"_q.arg(''')

_place(
    ZONE,
    STALL_H,
    r'''"# Telewhite, the stacks of the long events: batch 61."''',
    r'''"# Telewhite, the stacks of the long events: batch 62."''')

LANGUAGE = []

_place(
    LANGUAGE,
    TRACKER,
    r'''#include "telewhite/telewhite_translate_smart.h"''',
    r'''#include "telewhite/telewhite_translate_smart.h"

#include <unordered_map>''')

_place(
    LANGUAGE,
    TRACKER,
    r'''	const auto recognized = Platform::Language::Recognize(text);
	return Telewhite::Enabled(Telewhite::Mod::TranslateSmart)''',
    r'''	// Batch 62: a chat that is opened again asked for the language of
	// every message again, 10-20 ms of a click. The main thread only.
	static auto TelewhiteKnown = std::unordered_map<quint64, LanguageId>();
	const auto telewhiteKey = quint64(qHash(text)) * 1000003ULL
		+ quint64(text.size());
	const auto telewhiteFound = TelewhiteKnown.find(telewhiteKey);
	const auto recognized = (telewhiteFound != TelewhiteKnown.end())
		? telewhiteFound->second
		: Platform::Language::Recognize(text);
	if (telewhiteFound == TelewhiteKnown.end()) {
		if (TelewhiteKnown.size() >= 16384) {
			TelewhiteKnown.clear();
		}
		TelewhiteKnown.emplace(telewhiteKey, recognized);
	}
	return Telewhite::Enabled(Telewhite::Mod::TranslateSmart)''')

FEATURES = [
    {
        'id': 'audio-close-thread',
        'title': 'the audio device is closed by a thread',
        'pieces': SOUND,
    },
    {
        'id': 'list-zone-once',
        'title': 'the glass above the chats list is made once for a'
                 ' bunch of updates',
        'pieces': ZONE,
    },
    {
        'id': 'language-known',
        'title': 'the language of a message is recognized once',
        'pieces': LANGUAGE,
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
