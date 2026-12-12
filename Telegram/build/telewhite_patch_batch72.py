'''
This file is part of Telewhite, a fork of Telegram Desktop.

For license and copyright information please follow this link:
https://github.com/telegramdesktop/tdesktop/blob/master/LEGAL

Batch 72: after an update Telewhite starts, not "could not start".

Wkn, 12.12.2026: the log of a start right after an update, the last
line is "FATAL: Could not open '.../tdata/working' for writing!". The
file is the mark of a running Telewhite, the C runtime opens it as
inheritable, and QProcess passes all the inheritable handles to what
it starts. The watcher of an update (batch 69) and the installer
(batch 71) held the file of the build that had started them; the new
build could not open it and showed the window "could not start".

Now the file is opened as not inherited, the watcher and the installer
get no handles of Telewhite, and the start waits up to half a minute
for a busy file, see telewhite/telewhite_start_wait.h: that is for an
update from the builds before this one. The log names the processes
that hold the file. Also the watcher counts the new copy of Telewhite
from the click, not from its own start.
See telewhite_patch.py for the format and docs/TELEWHITE_BATCH_72.md.
'''
import os
import sys

import telewhite_patch
import telewhite_patch_batch71
from telewhite_patch_batch48 import _place

SETTINGS = 'Telegram/SourceFiles/telewhite/telewhite_settings.cpp'
SNOWFALL = 'Telegram/SourceFiles/telewhite/telewhite_snowfall.cpp'
STALL_H = 'Telegram/SourceFiles/telewhite/telewhite_stall.h'
CRASH = 'Telegram/SourceFiles/core/crash_reports.cpp'
SWAP_H = 'Telegram/SourceFiles/telewhite/telewhite_update_swap.h'
SETUP_H = 'Telegram/SourceFiles/telewhite/telewhite_update_setup.h'

START = []
CHILDREN = []
WATCHER = []
HEADERS = []

# The file of the start: not inherited, the start waits for a busy one.

_place(
    START,
    CRASH,
    r'''#include "base/platform/base_platform_info.h"
#include "core/launcher.h"''',
    r'''#include "base/platform/base_platform_info.h"
#include "core/launcher.h"
#include "telewhite/telewhite_start_wait.h"''')

_place(
    START,
    CRASH,
    r'''	if (_wfopen_s(&ReportFile, ReportPath.toStdWString().c_str(), L"wb") != 0) {
		ReportFile = nullptr;
	}''',
    r'''	// Telewhite, batch 72: "N", the file is not inherited by what
	// Telewhite starts. The watcher of an update held it, and the new
	// build could not start. When the file is busy all the same, the
	// start waits for it, see telewhite/telewhite_start_wait.h.
	const auto telewhiteOpen = [] {
		if (_wfopen_s(
				&ReportFile,
				ReportPath.toStdWString().c_str(),
				L"wbN") != 0) {
			ReportFile = nullptr;
		}
		return (ReportFile != nullptr);
	};
	if (!telewhiteOpen()) {
		const auto waited = Telewhite::StartWaitForFile(
			ReportPath,
			telewhiteOpen);
		LOG(("Telewhite: '%1' was busy, held by: %2. Waited %3 ms: %4."
			).arg(ReportPath
			).arg(waited.holders.isEmpty() ? u"?"_q : waited.holders
			).arg(waited.ms
			).arg(waited.opened ? u"opened"_q : u"NOT OPENED"_q));
	}''')

# The watcher of an update and the installer get no handles of Telewhite.

_place(
    CHILDREN,
    SWAP_H,
    r'''#include <QtCore/QFileInfo>
#include <QtCore/QString>
#include <QtCore/QThread>''',
    r'''#include <QtCore/QFileInfo>
#include <QtCore/QProcess>
#include <QtCore/QString>
#include <QtCore/QStringList>
#include <QtCore/QThread>''')

_place(
    CHILDREN,
    SWAP_H,
    r'''[[nodiscard]] inline std::filesystem::path UpdatePath(const QString &path) {''',
    r'''// Batch 72: what Telewhite starts for an update gets no handles of
// Telewhite. QProcess passes all the inheritable ones, and the file
// tdata/working was such (the C runtime opens files that way): the
// watcher held it and the new build could not start. Main thread.
[[nodiscard]] inline bool UpdateStartProcess(
		const QString &program,
		const QStringList &arguments,
		const QString &folder = QString()) {
	QProcess process;
	process.setProgram(program);
	process.setArguments(arguments);
	if (!folder.isEmpty()) {
		process.setWorkingDirectory(folder);
	}
#ifdef Q_OS_WIN
	process.setCreateProcessArgumentsModifier([](
			QProcess::CreateProcessArguments *given) {
		given->inheritHandles = false;
	});
#endif // Q_OS_WIN
	return process.startDetached();
}

[[nodiscard]] inline std::filesystem::path UpdatePath(const QString &path) {''')

_place(
    CHILDREN,
    SETUP_H,
    r'''	const auto started = QProcess::startDetached(
		QDir::toNativeSeparators(UpdateSetupPath()),''',
    r'''	// Batch 72: without the handles of Telewhite, see UpdateStartProcess.
	const auto started = UpdateStartProcess(
		QDir::toNativeSeparators(UpdateSetupPath()),''')

_place(
    CHILDREN,
    SETTINGS,
    r'''	const auto started = QProcess::startDetached(u"powershell.exe"_q, {
		u"-NoProfile"_q,''',
    r'''	// Batch 72: without the handles of Telewhite, see
	// UpdateStartProcess in telewhite_update_swap.h.
	const auto started = UpdateStartProcess(u"powershell.exe"_q, {
		u"-NoProfile"_q,''')

# The watcher counts a new copy of Telewhite from the click.

_place(
    WATCHER,
    SETTINGS,
    r'''		u"$begin = Get-Date"_q,''',
    r'''		// Batch 72: the moment of the click, not of the start of the
		// script. PowerShell may start later than Telewhite restarts:
		// the new copy looked old then and one more was started.
		u"$begin = [DateTime]::ParseExact("_q
			+ QuotePowerShell(QDateTime::currentDateTime().addSecs(
				-2).toString(u"yyyyMMddHHmmss"_q))
			+ u", 'yyyyMMddHHmmss', $null)"_q,''')

# The headers of the logs.

_place(
    HEADERS,
    SNOWFALL,
    r'''perf.header = u"batch 71, scale %1, ratio %2"_q.arg(''',
    r'''perf.header = u"batch 72, scale %1, ratio %2"_q.arg(''')

_place(
    HEADERS,
    STALL_H,
    r'''"# Telewhite, the stacks of the long events: batch 71."''',
    r'''"# Telewhite, the stacks of the long events: batch 72."''')

FEATURES = [
    {
        'id': 'start-file-wait',
        'title': 'the start waits for tdata/working, the file is not inherited',
        'pieces': START,
    },
    {
        'id': 'update-clean-children',
        'title': 'the watcher and the installer get no handles of Telewhite',
        'pieces': CHILDREN,
    },
    {
        'id': 'update-watcher-begin',
        'title': 'the watcher counts a new copy from the click',
        'pieces': WATCHER,
    },
    {
        'id': 'log-headers-72',
        'title': 'the headers of the logs: batch 72',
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
