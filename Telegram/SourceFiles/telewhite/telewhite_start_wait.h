/*
This file is part of Telewhite, a fork of Telegram Desktop.

For license and copyright information please follow this link:
https://github.com/telegramdesktop/tdesktop/blob/master/LEGAL
*/
#pragma once

// Batch 72: the start waits for tdata/working when the file is busy.
//
// Wkn, 12.12.2026: after an update the new build showed "could not
// start" with "FATAL: Could not open '.../tdata/working' for writing!".
// The C runtime opens that file as inheritable and QProcess passes all
// the inheritable handles to what it starts. So the watcher of an
// update (batch 69) and the installer (batch 71) held the file of the
// build that had started them: that build could not remove the file,
// and the new one could not open it while the watcher was alive, and
// the watcher was waiting for the new build.
//
// From this batch the file is not inherited and those processes get no
// handles at all. The wait is for an update from the older builds and
// for anything that holds the file for a moment: a scanner, a process
// of Telewhite that has not finished its quit.

#include "telewhite/telewhite_update_swap.h"

#include <QtCore/QDir>
#include <QtCore/QFileInfo>
#include <QtCore/QString>
#include <QtCore/QStringList>
#include <QtCore/QThread>

#ifdef Q_OS_WIN
#include <windows.h>

// The header has a nameless union.
#pragma warning(push)
#pragma warning(disable:4201)
#include <RestartManager.h>
#pragma warning(pop)

#pragma comment(lib, "Rstrtmgr.lib")
#endif // Q_OS_WIN

namespace Telewhite {

inline constexpr auto kStartWaitStep = 250;
inline constexpr auto kStartWaitTries = 120;

struct StartWait {
	bool opened = false;
	int ms = 0;
	QString holders;
};

// The processes that hold the file, "name (pid N), ...": the Restart
// Manager of Windows knows them. Empty when it can't tell.
[[nodiscard]] inline QString StartFileHolders(const QString &path) {
#ifdef Q_OS_WIN
	auto result = QStringList();
	auto session = DWORD(0);
	WCHAR key[CCH_RM_SESSION_KEY + 1] = { 0 };
	if (RmStartSession(&session, 0, key) != ERROR_SUCCESS) {
		return QString();
	}
	const auto native = QDir::toNativeSeparators(path).toStdWString();
	LPCWSTR files[] = { native.c_str() };
	if (RmRegisterResources(session, 1, files, 0, nullptr, 0, nullptr)
		== ERROR_SUCCESS) {
		RM_PROCESS_INFO list[8];
		auto needed = UINT(0);
		auto count = UINT(8);
		auto reasons = DWORD(0);
		const auto code = RmGetList(
			session,
			&needed,
			&count,
			list,
			&reasons);
		if (code == ERROR_SUCCESS) {
			for (auto i = UINT(0); i != count; ++i) {
				result.push_back(QString(
					QString::fromWCharArray(list[i].strAppName)
					+ u" (pid "_q
					+ QString::number(list[i].Process.dwProcessId)
					+ u")"_q));
			}
		} else if (code == ERROR_MORE_DATA) {
			result.push_back(QString(
				QString::number(needed) + u" processes"_q));
		}
	}
	RmEndSession(session);
	return result.join(u", "_q);
#else // Q_OS_WIN
	(void)path;
	return QString();
#endif // else for Q_OS_WIN
}

// The file of the start can't be opened: up to half a minute of tries.
// "attempt" tries once and tells whether the file is open. Main thread,
// before the application is made, nothing is on the screen yet.
template <typename Attempt>
[[nodiscard]] inline StartWait StartWaitForFile(
		const QString &path,
		Attempt &&attempt) {
	auto result = StartWait();
	result.holders = StartFileHolders(path);
	UpdateLog(QString(u"the start: "_q
		+ QFileInfo(path).fileName()
		+ u" is busy, held by: "_q
		+ (result.holders.isEmpty() ? u"?"_q : result.holders)));
	// The watcher of an update from a build before batch 72 holds the
	// file and waits till the start of the new build is confirmed.
	UpdateConfirmStart();
	for (auto i = 0; (i != kStartWaitTries) && !result.opened; ++i) {
		QThread::msleep(static_cast<unsigned long>(kStartWaitStep));
		result.ms += kStartWaitStep;
		result.opened = attempt();
	}
	if (result.opened) {
		UpdateLog(QString(u"the start: the file is free after "_q
			+ QString::number(result.ms)
			+ u" ms"_q));
		return result;
	}
	const auto still = StartFileHolders(path);
	if (!still.isEmpty()) {
		result.holders = still;
	}
	UpdateLog(QString(u"THE START HAS FAILED: the file is held by: "_q
		+ (result.holders.isEmpty() ? u"?"_q : result.holders)));
	return result;
}

} // namespace Telewhite
