'''
This file is part of Telewhite, a fork of Telegram Desktop.

For license and copyright information please follow this link:
https://github.com/telegramdesktop/tdesktop/blob/master/LEGAL

Batch 61, by telewhite_stalls.txt of the build b73: 27 minutes, 425
events over 12 ms, every stack turned into names by the linker map.

The archive of the deleted and edited messages was saved whole every
10-20 seconds in the main thread, 40-47 ms each time (MD5 and AES of
the whole file) and more as it grows. It is encrypted and written by a
thread now. The files of the frames and of the stacks waited for the
disk up to 77 ms, they are written by a thread too.

Every input field copied the whole set of the instant replaces (a
tree of maps) and freed the copy when a chat was closed: 240 ms of the
clicks on the chats. The sets of Telegram are shared now.

The info in the third column was built inside the click on a chat (up
to 71 ms). It is built right after the click, the chat is shown first.

Qt splits a fill between threads and waits for them in the main one,
10-20 ms when the threads are busy: QT_NO_GUI_THREADPOOL.

An experimental option, off: the fonts of the interface through
DirectWrite. GDI measures the glyphs by calls to the system, that is
598 + 386 ms of the layouts of the messages.
See telewhite_patch.py for the format and docs/TELEWHITE_BATCH_61.md.
'''
import os
import sys

import telewhite_patch
import telewhite_patch_batch60
from telewhite_patch_batch48 import _place

ARCHIVE = 'Telegram/SourceFiles/telewhite/telewhite_archive.cpp'
ACCOUNT_H = 'Telegram/SourceFiles/storage/storage_account.h'
ACCOUNT = 'Telegram/SourceFiles/storage/storage_account.cpp'
LIVE_H = 'Telegram/SourceFiles/telewhite/telewhite_live.h'
STALL_H = 'Telegram/SourceFiles/telewhite/telewhite_stall.h'
SNOWFALL = 'Telegram/SourceFiles/telewhite/telewhite_snowfall.cpp'
FIELD_H = 'Telegram/lib_ui/ui/widgets/fields/input_field.h'
FIELD = 'Telegram/lib_ui/ui/widgets/fields/input_field.cpp'
MAIN_H = 'Telegram/SourceFiles/mainwidget.h'
MAIN = 'Telegram/SourceFiles/mainwidget.cpp'
LAUNCHER_H = 'Telegram/SourceFiles/core/launcher.h'
LAUNCHER = 'Telegram/SourceFiles/core/launcher.cpp'
EXPERIMENTAL = 'Telegram/SourceFiles/settings/settings_experimental.cpp'
FONT = 'Telegram/lib_ui/ui/style/style_core_font.cpp'

SAVE = []

_place(
    SAVE,
    ACCOUNT_H,
    r'''	[[nodiscard]] TelewhiteMediaStore telewhiteMediaStore() const;''',
    r'''	[[nodiscard]] TelewhiteMediaStore telewhiteMediaStore() const;
	// Telewhite, batch 61: what writeTelewhiteData() does, to be called
	// in any thread. Null without the local key.
	[[nodiscard]] Fn<void(QByteArray)> telewhiteDataWriter(
		TelewhiteData type) const;''')

_place(
    SAVE,
    ACCOUNT,
    r'''TelewhiteMediaStore Account::telewhiteMediaStore() const {''',
    r'''Fn<void(QByteArray)> Account::telewhiteDataWriter(
		TelewhiteData type) const {
	if (!_localKey) {
		return nullptr;
	}
	return [
		key = _localKey,
		basePath = _basePath,
		name = TelewhiteDataName(type)
	](QByteArray serialized) {
		EncryptedDescriptor data(Serialize::bytearraySize(serialized));
		data.stream << serialized;
		FileWriteDescriptor file(name, basePath, false);
		file.writeEncrypted(data, key);
	};
}

TelewhiteMediaStore Account::telewhiteMediaStore() const {''')

_place(
    SAVE,
    ARCHIVE,
    r'''#include <QtCore/QMimeDatabase>
#include <QtGui/QPainter>''',
    r'''#include <QtCore/QMimeDatabase>
#include <QtGui/QPainter>

#include <memory>
#include <mutex>''')

_place(
    SAVE,
    ARCHIVE,
    r'''	bool _loaded = false;
	bool _dirty = false;

};''',
    r'''	bool _loaded = false;
	bool _dirty = false;

	// Batch 61: the file is encrypted and written by a thread. The
	// writes go in the order of the saves, a late one is dropped.
	struct SaveGate {
		std::mutex mutex;
		uint64 written = 0;
	};
	const std::shared_ptr<SaveGate> _saveGate
		= std::make_shared<SaveGate>();
	uint64 _saveGeneration = 0;

};''')

_place(
    SAVE,
    ARCHIVE,
    r'''	_dirty = false;
	_saveTimer.cancel();
	_session->local().writeTelewhiteData(
		Storage::TelewhiteData::Archive,
		serialize(),
		sync);
}''',
    r'''	_dirty = false;
	_saveTimer.cancel();
	const auto generation = ++_saveGeneration;
	if (sync) {
		std::lock_guard<std::mutex> guard(_saveGate->mutex);
		_saveGate->written = generation;
		_session->local().writeTelewhiteData(
			Storage::TelewhiteData::Archive,
			serialize(),
			true);
		return;
	}
	const auto write = _session->local().telewhiteDataWriter(
		Storage::TelewhiteData::Archive);
	if (!write) {
		return;
	}
	crl::async([=, gate = _saveGate, bytes = serialize()] {
		std::lock_guard<std::mutex> guard(gate->mutex);
		if (gate->written >= generation) {
			return;
		}
		gate->written = generation;
		write(bytes);
	});
}''')

LOGS = []

_place(
    LOGS,
    LIVE_H,
    r'''#include <cmath>
#include <cstring>''',
    r'''#include <cmath>
#include <cstring>
#include <deque>
#include <mutex>
#include <thread>''')

_place(
    LOGS,
    LIVE_H,
    r'''inline void PerfWrite() {
	auto &perf = Perf();''',
    r'''// Batch 61: the files of the frames and of the stacks are written by
// a thread, a write held the main one up to 77 ms.
struct LogLine {
	QString path;
	QByteArray text;
	QByteArray header;
	qint64 limit = 0;
};

struct LogQueue {
	std::mutex mutex;
	std::deque<LogLine> lines;
	bool running = false;
};

[[nodiscard]] inline LogQueue &Logs() {
	// Never destroyed: the thread may write while the process ends.
	static const auto result = new LogQueue();
	return *result;
}

inline void LogDrain() {
	auto &queue = Logs();
	for (;;) {
		auto line = LogLine();
		{
			std::lock_guard<std::mutex> guard(queue.mutex);
			if (queue.lines.empty()) {
				queue.running = false;
				return;
			}
			line = std::move(queue.lines.front());
			queue.lines.pop_front();
		}
		auto file = QFile(line.path);
		auto fresh = false;
		if (file.size() > line.limit) {
			// Two files: the lines before this one are kept.
			auto old = line.path;
			old.replace(QStringLiteral(".txt"), QStringLiteral("_old.txt"));
			QFile::remove(old);
			QFile::rename(line.path, old);
			fresh = true;
		}
		if (file.open(QIODevice::WriteOnly | QIODevice::Append)) {
			if (fresh) {
				file.write(line.header);
			}
			file.write(line.text);
			file.close();
		}
	}
}

// The lines of a file are written in the order of the calls.
inline void LogAppend(
		const QString &path,
		const QByteArray &text,
		const QByteArray &header,
		qint64 limit) {
	auto &queue = Logs();
	auto start = false;
	{
		std::lock_guard<std::mutex> guard(queue.mutex);
		if (queue.lines.size() > size_t(256)) {
			// The disk does not answer, the lines are dropped.
			return;
		}
		queue.lines.push_back(LogLine{ path, text, header, limit });
		if (!queue.running) {
			queue.running = true;
			start = true;
		}
	}
	if (start) {
		std::thread(LogDrain).detach();
	}
}

inline void PerfWrite() {
	auto &perf = Perf();''')

# The piece of the batch 60 that made two files of the frames is replaced
# whole: a piece on top of it would leave it without its text.
for _feature in telewhite_patch.FEATURES:
    if _feature['id'] == 'stall-stacks':
        _feature['pieces'] = [
            _piece for _piece in _feature['pieces']
            if not (_piece['file'] == LIVE_H
                    and 'QFile(perf.path)' in _piece['find'])
        ]

_place(
    LOGS,
    LIVE_H,
    r'''	auto file = QFile(perf.path);
	const auto large = (file.size() > 256 * 1024);
	if (file.open(large
		? QIODevice::OpenMode(QIODevice::WriteOnly)
		: (QIODevice::WriteOnly | QIODevice::Append))) {
		file.write(text);
		file.close();
	}
}''',
    r'''	// Batch 60: two files. Batch 61: see LogAppend().
	LogAppend(
		perf.path,
		text,
		QByteArray("# Telewhite, the time of the frames in milliseconds: ")
			+ perf.header.toUtf8()
			+ QByteArray("\n"),
		256 * 1024);
}''')

_place(
    LOGS,
    STALL_H,
    r'''	auto text = QByteArray();
	if (!state.headerWritten) {
		state.headerWritten = true;
		text.append("# Telewhite, the stacks of the long events: batch 60."
			" A sample is \"+ms\" and the places from the innermost one:"
			" an offset in Telewhite.exe or module+offset, \"~N\" is the"
			" last N places of the sample before.\n");
	}''',
    r'''	const auto header = QByteArray(
		"# Telewhite, the stacks of the long events: batch 61."
		" A sample is \"+ms\" and the places from the innermost one:"
		" an offset in Telewhite.exe or module+offset, \"~N\" is the"
		" last N places of the sample before.\n");
	auto text = QByteArray();
	if (!state.headerWritten) {
		state.headerWritten = true;
		text.append(header);
	}''')

_place(
    LOGS,
    STALL_H,
    r'''	auto file = QFile(state.path);
	if (file.size() > kStallFileMax) {
		// Two files: the stacks before this one are kept.
		auto old = state.path;
		old.replace(QStringLiteral(".txt"), QStringLiteral("_old.txt"));
		QFile::remove(old);
		QFile::rename(state.path, old);
	}
	if (file.open(QIODevice::WriteOnly | QIODevice::Append)) {
		file.write(text);
		file.close();
	}
}''',
    r'''	// Batch 61: written by a thread, see LogAppend() in telewhite_live.h.
	LogAppend(state.path, text, header, kStallFileMax);
}''')

_place(
    LOGS,
    SNOWFALL,
    r'''perf.header = u"batch 60, scale %1, ratio %2"_q.arg(''',
    r'''perf.header = u"batch 61, scale %1, ratio %2"_q.arg(''')

REPLACES = []

_place(
    REPLACES,
    FIELD_H,
    r'''	InstantReplaces _mutableInstantReplaces;''',
    r'''	InstantReplaces _mutableInstantReplaces;
	// Telewhite, batch 61: one of the two sets that live forever.
	const InstantReplaces *_telewhiteSharedReplaces = nullptr;''')

_place(
    REPLACES,
    FIELD,
    r'''void InputField::setInstantReplaces(const InstantReplaces &replaces) {
	_mutableInstantReplaces = replaces;
}''',
    r'''void InputField::setInstantReplaces(const InstantReplaces &replaces) {
	// Telewhite, batch 61: every field copied the whole tree of the
	// replaces and freed it with the chat, 240 ms of the clicks on the
	// chats in 27 minutes. Nothing changes the copy.
	if ((&replaces == &InstantReplaces::Default())
		|| (&replaces == &InstantReplaces::TextOnly())) {
		_telewhiteSharedReplaces = &replaces;
		_mutableInstantReplaces = InstantReplaces();
		return;
	}
	_telewhiteSharedReplaces = nullptr;
	_mutableInstantReplaces = replaces;
}''')

_place(
    REPLACES,
    FIELD,
    r'''const InstantReplaces &InputField::instantReplaces() const {
	return _mutableInstantReplaces;
}''',
    r'''const InstantReplaces &InputField::instantReplaces() const {
	return _telewhiteSharedReplaces
		? *_telewhiteSharedReplaces
		: _mutableInstantReplaces;
}''')

THIRD = []

_place(
    THIRD,
    MAIN_H,
    r'''	int _thirdColumnWidth = 0;''',
    r'''	int _thirdColumnWidth = 0;
	int _telewhiteThirdGeneration = 0;''')

_place(
    THIRD,
    MAIN,
    r'''#include "base/options.h"''',
    r'''#include "base/options.h"
#include "base/call_delayed.h"''')

_place(
    THIRD,
    MAIN,
    r'''	) | rpl::on_next([this](Dialogs::Key key, bool canWrite) {
		updateThirdColumnToCurrentChat(key, canWrite);
	}, lifetime());''',
    r'''	) | rpl::on_next([this](Dialogs::Key key, bool canWrite) {
		// Telewhite, batch 61: the info of the next chat in the third
		// column was built inside the click on the chat, up to 71 ms.
		// The chat is shown first, the info right after it.
		const auto generation = ++_telewhiteThirdGeneration;
		const auto &settings = Core::App().settings();
		if (key
			&& _thirdSection
			&& isThreeColumn()
			&& !settings.tabbedSelectorSectionEnabled()
			&& settings.thirdSectionInfoEnabled()) {
			base::call_delayed(crl::time(1), this, [=] {
				if ((generation == _telewhiteThirdGeneration)
					&& (_controller->activeChatCurrent() == key)) {
					updateThirdColumnToCurrentChat(key, canWrite);
				}
			});
			return;
		}
		updateThirdColumnToCurrentChat(key, canWrite);
	}, lifetime());''')

TEXT = []

_place(
    TEXT,
    LAUNCHER_H,
    r'''extern const char kOptionFreeType[];''',
    r'''extern const char kOptionFreeType[];
extern const char kOptionTelewhiteFastText[];''')

_place(
    TEXT,
    LAUNCHER,
    r'''class FilteredCommandLineArguments {
public:''',
    r'''// Telewhite, batch 61: GDI measures every glyph by a call to the
// system, DirectWrite does it inside the process.
base::options::toggle OptionTelewhiteFastText({
	.id = kOptionTelewhiteFastText,
	.name = "Telewhite: fast text (DirectWrite)",
	.description = "The fonts of the interface through DirectWrite:"
		" the layout of the messages is faster, the letters look softer.",
	.scope = base::options::windows,
	.restartRequired = true,
});

class FilteredCommandLineArguments {
public:''')

_place(
    TEXT,
    LAUNCHER,
    r'''const char kOptionFreeType[] = "freetype";''',
    r'''const char kOptionFreeType[] = "freetype";
const char kOptionTelewhiteFastText[] = "telewhite-fast-text";''')

_place(
    TEXT,
    LAUNCHER,
    r'''	// Must be called after options are inited.
	initHighDpi();''',
    r'''	// Must be called after options are inited.
	initHighDpi();

	// Telewhite, batch 61: Qt splits a fill between threads and waits
	// for them in the main one, 10-20 ms when the threads are busy.
	qputenv("QT_NO_GUI_THREADPOOL", "1");
	if (OptionTelewhiteFastText.value()) {
		// See ResolveFont() in lib_ui/ui/style/style_core_font.cpp.
		qputenv("TELEWHITE_FAST_TEXT", "1");
	}''')

_place(
    TEXT,
    EXPERIMENTAL,
    r'''				Core::kOptionFreeType,''',
    r'''				Core::kOptionFreeType,
				Core::kOptionTelewhiteFastText,''')

_place(
    TEXT,
    FONT,
    r'''	auto font = QFont(QFont().family());

	const auto monospace = (flags & FontFlag::Monospace) != 0;''',
    r'''	auto font = QFont(QFont().family());

	// Telewhite, batch 61: with this hinting Qt on Windows makes a
	// DirectWrite engine, not a GDI one. Set by an option in
	// core/launcher.cpp.
	static const auto telewhiteFastText = qEnvironmentVariableIsSet(
		"TELEWHITE_FAST_TEXT");
	if (telewhiteFastText) {
		font.setHintingPreference(QFont::PreferVerticalHinting);
	}

	const auto monospace = (flags & FontFlag::Monospace) != 0;''')

FEATURES = [
    {
        'id': 'archive-save-thread',
        'title': 'the archive of the deleted is saved by a thread',
        'pieces': SAVE,
    },
    {
        'id': 'logs-thread',
        'title': 'the files of the frames and of the stacks are written'
                 ' by a thread',
        'pieces': LOGS,
    },
    {
        'id': 'replaces-shared',
        'title': 'the input fields share the sets of the instant replaces',
        'pieces': REPLACES,
    },
    {
        'id': 'third-column-later',
        'title': 'the info in the third column is built after the click',
        'pieces': THIRD,
    },
    {
        'id': 'fast-text',
        'title': 'the fills without the threads of Qt, an option for'
                 ' DirectWrite fonts',
        'pieces': TEXT,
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
