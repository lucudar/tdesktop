/*
This file is part of Telewhite, a fork of Telegram Desktop.

For license and copyright information please follow this link:
https://github.com/telegramdesktop/tdesktop/blob/master/LEGAL
*/
#pragma once

// Batch 71: an update is put in place by the installer of the release,
// the one a new user runs. Telewhite downloads it in the background,
// checks its SHA-256 and keeps it in the working folder. A click on
// "Update Telewhite" starts it and closes Telewhite. The installer waits
// till Telewhite is closed, shows its progress window, replaces the files
// of the folder Telewhite runs from and starts Telewhite again, whatever
// the result is. Needs "config.h" and "settings.h" of the app.
//
// The way of batch 69 (the executable of the archive is swapped by
// renames, see telewhite_update_swap.h) stays for a copy with a working
// folder of its own, for a release without the installer and for a build
// that the installer has failed to put.

#include "core/launcher.h"
#include "telewhite/telewhite_update_swap.h"

#include <QtCore/QByteArray>
#include <QtCore/QCryptographicHash>
#include <QtCore/QDir>
#include <QtCore/QFile>
#include <QtCore/QFileInfo>
#include <QtCore/QProcess>
#include <QtCore/QString>
#include <QtCore/QStringList>

namespace Telewhite {

inline constexpr auto kUpdateSetupName = "Telewhite-setup-x64.exe";
inline constexpr auto kUpdateSetupLog = "telewhite_setup_log.txt";
// The build the installer was started for. When another build runs
// after that, the installer has failed: the next try for that build
// goes the way of batch 69.
inline constexpr auto kUpdateSetupTried = "telewhite_update_setup.txt";
inline constexpr auto kUpdateSmallestSetup = qint64(8) * 1024 * 1024;

[[nodiscard]] inline QString UpdateSetupFolder() {
	return QString(cWorkingDir() + u"tupdates"_q);
}

[[nodiscard]] inline QString UpdateSetupPath() {
	return QString(UpdateSetupFolder()
		+ QChar('/')
		+ QString::fromLatin1(kUpdateSetupName));
}

[[nodiscard]] inline QString UpdateSetupRead(const char *name) {
	auto file = QFile(UpdateFile(name));
	if (!file.open(QIODevice::ReadOnly)) {
		return QString();
	}
	return QString::fromUtf8(file.read(256)).trimmed();
}

inline void UpdateSetupWrite(const char *name, const QString &text) {
	auto file = QFile(UpdateFile(name));
	if (file.open(QIODevice::WriteOnly)) {
		file.write(text.toUtf8());
	}
}

// The installer starts Telewhite without arguments and puts the files
// next to the data: not for a copy with a working folder or a key of
// its own, and not for a build it has already failed to put.
[[nodiscard]] inline bool UpdateSetupFits(const QString &sha) {
	if (QDir::cleanPath(cWorkingDir()).compare(
			QDir::cleanPath(cExeDir()),
			Qt::CaseInsensitive) != 0) {
		return false;
	} else if (Core::Launcher::Instance().dataFile() != u"data"_q) {
		return false;
	}
	const auto tried = UpdateSetupRead(kUpdateSetupTried);
	return tried.isEmpty() || (tried != sha);
}

[[nodiscard]] inline bool UpdateSetupAllowed(const QString &sha) {
#ifdef Q_OS_WIN
	return UpdateSetupFits(sha);
#else // Q_OS_WIN
	(void)sha;
	return false;
#endif // !Q_OS_WIN
}

// The SHA-256 of a file in hex, empty when it can't be read. Any thread.
[[nodiscard]] inline QByteArray UpdateSetupHash(const QString &path) {
	auto file = QFile(path);
	if (!file.open(QIODevice::ReadOnly)) {
		return QByteArray();
	}
	auto hash = QCryptographicHash(QCryptographicHash::Sha256);
	return hash.addData(&file) ? hash.result().toHex() : QByteArray();
}

// Puts the checked installer to its place. An empty result is a success.
// Any thread.
[[nodiscard]] inline QString UpdateSetupStore(const QByteArray &bytes) {
	const auto path = UpdateSetupPath();
	const auto part = QString(path + u".part"_q);
	if (!QDir().mkpath(UpdateSetupFolder())) {
		return u"не удалось создать папку tupdates"_q;
	}
	QFile::remove(part);
	auto file = QFile(part);
	if (!file.open(QIODevice::WriteOnly)) {
		return QString(u"нет доступа на запись в папку Telewhite: "_q
			+ file.errorString());
	}
	const auto written = (file.write(bytes) == bytes.size())
		&& file.flush();
	file.close();
	if (!written) {
		QFile::remove(part);
		return u"не хватило места на диске"_q;
	}
	QFile::remove(path);
	if (!QFile::rename(part, path)) {
		QFile::remove(part);
		return u"файл установщика занят"_q;
	}
	return QString();
}

// The command line of the installer for the copy of Telewhite at "exe":
// only the progress window, no questions, the files go to the folder of
// that copy, the copy is started when the installer ends (/TWUPDATE, see
// Telegram/build/telewhite_setup.iss).
[[nodiscard]] inline QStringList UpdateSetupArguments(const QString &exe) {
	const auto native = [](const QString &path) -> QString {
		return QDir::toNativeSeparators(QDir::cleanPath(path));
	};
	return QStringList{
		u"/SILENT"_q,
		u"/SUPPRESSMSGBOXES"_q,
		u"/NORESTART"_q,
		u"/NOCANCEL"_q,
		u"/SP-"_q,
		u"/MERGETASKS=!desktopicon"_q,
		QString(u"/DIR="_q + native(QFileInfo(exe).absolutePath())),
		QString(u"/LOG="_q + native(UpdateFile(kUpdateSetupLog))),
		QString(u"/TWUPDATE="_q + native(exe)),
	};
}

// Starts the installer for the build while Telewhite still runs: the
// installer waits till Telewhite is closed. False: nothing is started,
// the next try for this build goes the way of batch 69. Main thread.
[[nodiscard]] inline bool UpdateSetupStart(const QString &sha) {
	const auto exe = QString(cExeDir() + cExeName());
	UpdateSetupWrite(kUpdatePending, sha);
	UpdateSetupWrite(kUpdateSetupTried, sha);
	const auto started = QProcess::startDetached(
		QDir::toNativeSeparators(UpdateSetupPath()),
		UpdateSetupArguments(exe),
		QDir::toNativeSeparators(QDir::tempPath()));
	if (started) {
		UpdateLog(u"the installer is started"_q);
		return true;
	}
	QFile::remove(UpdateFile(kUpdatePending));
	UpdateLog(u"FAILED: the installer did not start"_q);
	return false;
}

// The build of the installer runs: the installer and the mark of its
// try are not needed any more. Any thread.
inline void UpdateSetupDone() {
	QFile::remove(UpdateFile(kUpdateSetupTried));
	QFile::remove(UpdateSetupPath());
	QFile::remove(QString(UpdateSetupPath() + u".part"_q));
}

} // namespace Telewhite
