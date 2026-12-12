/*
This file is part of Telewhite, a fork of Telegram Desktop.

For license and copyright information please follow this link:
https://github.com/telegramdesktop/tdesktop/blob/master/LEGAL
*/
#pragma once

// Batch 69: an update is put in place by Telewhite itself, before it
// quits. A running executable can't be written over, but it can be
// renamed: the old one becomes "Telewhite.exe.old", the new one takes
// its name, and only then Telewhite restarts. If a step fails, nothing
// is changed and Telewhite keeps working.
//
// Before that a script waited for the quit and wrote the new file over
// the old one. On 10.12.2026 it failed three times in a row: the file
// was still held by a process of Telewhite that had not finished its
// quit, the script gave up and nothing was started again.

#include "settings.h"

#include <QtCore/QByteArray>
#include <QtCore/QDateTime>
#include <QtCore/QDir>
#include <QtCore/QFile>
#include <QtCore/QFileInfo>
#include <QtCore/QString>
#include <QtCore/QThread>

#include <filesystem>
#include <mutex>
#include <system_error>

namespace Telewhite {

inline constexpr auto kUpdateJournal = "telewhite_update.txt";
inline constexpr auto kUpdatePending = "telewhite_update_pending.txt";
inline constexpr auto kUpdateQuit = "telewhite_update_quit.txt";
inline constexpr auto kUpdateFailed = "telewhite_update_failed.txt";
inline constexpr auto kUpdateSmallestExe = qint64(32) * 1024 * 1024;

[[nodiscard]] inline QString UpdateFile(const char *name) {
	return cWorkingDir() + QString::fromLatin1(name);
}

// Every step of an update goes to a text file in the working folder.
// Any thread.
inline void UpdateLog(const QString &text) {
	static std::mutex mutex;
	std::lock_guard<std::mutex> guard(mutex);
	auto file = QFile(UpdateFile(kUpdateJournal));
	if (file.open(QIODevice::WriteOnly | QIODevice::Append)) {
		const auto line = QString(QDateTime::currentDateTime().toString(
			u"yyyy-MM-dd HH:mm:ss "_q) + text + u"\r\n"_q);
		file.write(line.toUtf8());
	}
}

[[nodiscard]] inline std::filesystem::path UpdatePath(const QString &path) {
	return std::filesystem::path(
		QDir::toNativeSeparators(path).toStdWString());
}

[[nodiscard]] inline QString UpdateReason(const std::error_code &code) {
	return QString::fromLocal8Bit(code.message().c_str()).trimmed()
		+ u" (код "_q
		+ QString::number(code.value())
		+ u")"_q;
}

// Takes the executable out of the archive into a file, "reader" is
// zlib::FileToRead. The check sum of the file is checked by the reader
// when the file is read to the end. An empty result is a success.
template <typename Reader>
[[nodiscard]] inline QString UpdateExtract(
		Reader &reader,
		const QString &path,
		int caseInsensitive,
		qint64 smallest) {
	constexpr auto kChunk = 1024 * 1024;
	if (reader.locateFile("Telewhite.exe", caseInsensitive) != 0) {
		reader.clearError();
		if (reader.locateFile("Telegram.exe", caseInsensitive) != 0) {
			return u"в архиве нет Telewhite.exe"_q;
		}
	}
	if (reader.openCurrentFile() != 0) {
		return u"архив обновления повреждён"_q;
	}
	auto file = QFile(path);
	if (!file.open(QIODevice::WriteOnly)) {
		return u"нет доступа на запись в папку Telewhite: "_q
			+ file.errorString();
	}
	auto buffer = QByteArray(kChunk, Qt::Uninitialized);
	auto total = qint64(0);
	auto signature = false;
	auto written = true;
	while (written) {
		const auto read = reader.readCurrentFile(
			buffer.data(),
			unsigned(kChunk));
		if (read <= 0 || read > kChunk) {
			break;
		} else if (!total) {
			signature = (read > 1)
				&& (buffer.at(0) == 'M')
				&& (buffer.at(1) == 'Z');
		}
		written = (file.write(buffer.constData(), read) == read);
		total += read;
	}
	written = written && file.flush();
	file.close();
	const auto closed = reader.closeCurrentFile();
	if (!written) {
		QFile::remove(path);
		return u"не хватило места на диске"_q;
	} else if ((closed != 0)
		|| (reader.error() != 0)
		|| !signature
		|| (total < smallest)) {
		QFile::remove(path);
		return u"архив обновления повреждён"_q;
	}
	return QString();
}

struct UpdateSwap {
	bool done = false;
	QString error;
	QString backup;
};

// "fresh" lies in the folder of "target". The running "target" is
// renamed to a backup and "fresh" takes its name. When the second step
// fails the first one is taken back.
[[nodiscard]] inline UpdateSwap UpdateSwapExecutable(
		const QString &fresh,
		const QString &target) {
	auto result = UpdateSwap();
	auto code = std::error_code();
	const auto from = UpdatePath(fresh);
	const auto to = UpdatePath(target);
	auto backup = QString(target + u".old"_q);
	const auto shift = [&](
			const std::filesystem::path &was,
			const std::filesystem::path &now) {
		code.clear();
		std::filesystem::rename(was, now, code);
		return !code;
	};
	const auto drop = [](const std::filesystem::path &path) {
		auto ignored = std::error_code();
		std::filesystem::remove(path, ignored);
	};
	// A scanner may hold the file for a moment: ten seconds of tries.
	auto moved = false;
	for (auto i = 0; (i != 20) && !moved; ++i) {
		moved = shift(to, UpdatePath(backup));
		if (!moved && !i) {
			// The old backup may be an executable that still runs.
			const auto reason = UpdateReason(code);
			const auto other = QString(target
				+ u".old-"_q
				+ QString::number(QDateTime::currentSecsSinceEpoch()));
			if (shift(to, UpdatePath(other))) {
				UpdateLog(u"the name of the backup is busy ("_q
					+ reason
					+ u"), another one is taken"_q);
				backup = other;
				moved = true;
			}
		}
		if (!moved) {
			QThread::msleep(500);
		}
	}
	if (!moved) {
		result.error = u"не удалось переименовать работающий "
			"Telewhite.exe: "_q + UpdateReason(code);
		drop(from);
		return result;
	}
	UpdateLog(u"the running exe is renamed to "_q
		+ QFileInfo(backup).fileName());
	// The new file may be held for a moment as well: five seconds.
	auto placed = false;
	for (auto i = 0; (i != 10) && !placed; ++i) {
		placed = shift(from, to);
		if (!placed && (i != 9)) {
			QThread::msleep(500);
		}
	}
	if (!placed) {
		result.error = u"не удалось поставить новый Telewhite.exe: "_q
			+ UpdateReason(code);
		if (!shift(UpdatePath(backup), to)) {
			UpdateLog(u"THE OLD EXE IS NOT PUT BACK: "_q
				+ UpdateReason(code));
			result.error += u" Прежний файл лежит рядом как "_q
				+ QFileInfo(backup).fileName()
				+ u", переименуйте его в Telewhite.exe."_q;
		}
		drop(from);
		return result;
	}
	result.done = true;
	result.backup = backup;
	return result;
}

// The sha of the build that an update has just put in place, empty when
// this start is not the first one after an update. Main thread.
[[nodiscard]] inline QString &UpdateInstalled() {
	static auto result = QString();
	return result;
}

// Called once, when the first window is made: the script that watches
// the restart sees by the removed file that the new build has started.
inline void UpdateConfirmStart() {
	const auto path = UpdateFile(kUpdatePending);
	auto file = QFile(path);
	if (!file.open(QIODevice::ReadOnly)) {
		return;
	}
	auto sha = QString::fromUtf8(file.readAll()).trimmed().left(64);
	file.close();
	QFile::remove(path);
	QFile::remove(UpdateFile(kUpdateQuit));
	UpdateInstalled() = sha.isEmpty() ? u"?"_q : sha;
	UpdateLog(u"the new build has started"_q);
}

// What the updates left: files of a broken try, the folder of the old
// way of the update (a script with an archive of 90 MB and its files
// of 270 MB in the temp folder). A backup under a spare name becomes
// the main backup. Any thread, not while an update is being installed.
inline void UpdateCleanup(const QString &target) {
	QFile::remove(target + u".new"_q);
	QFile::remove(target + u".bad"_q);
	const auto info = QFileInfo(target);
	auto dir = info.dir();
	auto names = dir.entryList(
		QStringList{ info.fileName() + u".old-*"_q },
		QDir::Files,
		QDir::Name);
	if (!names.isEmpty()) {
		auto code = std::error_code();
		std::filesystem::rename(
			UpdatePath(dir.filePath(names.back())),
			UpdatePath(target + u".old"_q),
			code);
		names.pop_back();
		for (const auto &name : names) {
			dir.remove(name);
		}
	}
	QDir(QDir::tempPath() + u"/telewhite-update"_q).removeRecursively();
	const auto journal = UpdateFile(kUpdateJournal);
	if (QFileInfo(journal).size() > 256 * 1024) {
		QFile::remove(journal);
	}
}

} // namespace Telewhite
