'''
This file is part of Telewhite, a fork of Telegram Desktop.

For license and copyright information please follow this link:
https://github.com/telegramdesktop/tdesktop/blob/master/LEGAL

Batch 69: the update is put in place by Telewhite itself.

On 10.12.2026 the update of Wkn failed three times in a row. The script
that waited for the quit and wrote the new executable over the old one
got "the file is used by another process" two seconds after the quit:
an older process of Telewhite had not finished its quit yet and held
the file. The script gave up and started nothing.

Now the archive is unpacked next to the running executable and the two
are swapped by renames (a running executable can't be written over,
but it can be renamed) before Telewhite quits. If a step fails,
nothing is changed and Telewhite keeps working. Then Telewhite restarts
itself, a script only watches the restart as a net.

Also a glass menu over the main window takes the pixels under it from
the picture of the window, not from a copy of the screen.
See telewhite_patch.py for the format and docs/TELEWHITE_BATCH_69.md.
'''
import os
import re
import sys

import telewhite_patch
import telewhite_patch_batch68
from telewhite_patch_batch48 import _edit, _place

SETTINGS = 'Telegram/SourceFiles/telewhite/telewhite_settings.cpp'
SNOWFALL = 'Telegram/SourceFiles/telewhite/telewhite_snowfall.cpp'
STALL_H = 'Telegram/SourceFiles/telewhite/telewhite_stall.h'
MENU = 'Telegram/lib_ui/ui/widgets/popup_menu.cpp'


def _between(path, start, end, new):
    '''Changes the text an older piece puts into the file, from "start"
    up to "end": "end" itself stays.'''
    def pattern(text):
        return r'\s+'.join(re.escape(part) for part in text.split())
    found = []
    for feature in telewhite_patch.FEATURES:
        for piece in feature['pieces']:
            if piece['file'] != path:
                continue
            first = re.search(pattern(start), piece['replace'])
            if not first:
                continue
            last = re.search(pattern(end), piece['replace'][first.end():])
            if last:
                found.append((piece, first.start(), first.end() + last.start()))
    if len(found) != 1:
        raise RuntimeError(
            'Telewhite batch 69: %d places from %s'
            % (len(found), start[:60]))
    piece, begin, till = found[0]
    piece['replace'] = (piece['replace'][:begin]
        + new
        + piece['replace'][till:])


_edit(
    SETTINGS,
    r'''#include "settings.h"''',
    r'''#include "settings.h"
#include "base/zlib_help.h"
#include "telewhite/telewhite_update_swap.h"''')

_between(
    SETTINGS,
    r'''// Telewhite.exe can't be replaced while it runs: PowerShell waits for''',
    r'''void DownloadUpdate() {''',
    r'''// Batch 69: the new executable is already in place when this is
// called, see telewhite_update_swap.h. Telewhite restarts itself. A
// script watches the restart from outside as a net: it closes an old
// process that hangs on the quit, starts Telewhite if nothing was
// started and puts the previous build back if the new one falls on
// the start. The update does not depend on the script: without it
// Telewhite restarts just the same.
void InstallUpdate(const QString &backup) {
	const auto quoted = [](const QString &path) {
		return QuotePowerShell(QDir::toNativeSeparators(path));
	};
	const auto put = [](const char *name, const QString &text) {
		auto file = QFile(UpdateFile(name));
		if (file.open(QIODevice::WriteOnly)) {
			file.write(text.toUtf8());
		}
	};
	put(kUpdatePending, Updates().sha);
	put(kUpdateQuit, u"1"_q);
	const auto target = QString(cExeDir() + cExeName());
	// The watcher starts Telewhite with what it was started with.
	auto arguments = QStringList();
	const auto given = QCoreApplication::arguments();
	for (auto i = 1; i < given.size(); ++i) {
		if (given[i] == u"--"_q) {
			break;
		} else if (given[i] == u"-tosettings"_q) {
			continue;
		}
		auto value = given[i];
		if (value.endsWith(QChar('\\'))) {
			value += QChar('\\');
		}
		arguments.push_back(
			QuotePowerShell(QChar('"') + value + QChar('"')));
	}
	const auto lines = QStringList{
		u"$ErrorActionPreference = 'SilentlyContinue'"_q,
		u"$exe = "_q + quoted(target),
		u"$backup = "_q + quoted(backup),
		u"$log = "_q + quoted(UpdateFile(kUpdateJournal)),
		u"$mark = "_q + quoted(UpdateFile(kUpdatePending)),
		u"$quit = "_q + quoted(UpdateFile(kUpdateQuit)),
		u"$failed = "_q + quoted(UpdateFile(kUpdateFailed)),
		u"$name = "_q
			+ QuotePowerShell(QFileInfo(target).completeBaseName()),
		u"$arguments = @("_q + arguments.join(u", "_q) + u")"_q,
		u"$oldId = "_q
			+ QString::number(QCoreApplication::applicationPid()),
		u"$begin = Get-Date"_q,
		u"function Say($text) { try { Add-Content -LiteralPath $log"
			" -Value ((Get-Date -Format 'yyyy-MM-dd HH:mm:ss')"
			" + ' watcher: ' + $text) -Encoding UTF8 } catch { } }"_q,
		u"function Fresh { foreach ($p in @(Get-Process -Name $name)) {"
			" try { if (($p.Id -ne $oldId) -and ($p.StartTime -gt $begin))"
			" { return $true } } catch { } }; return $false }"_q,
		u"function Run { if ($arguments.Count -gt 0) {"
			" Start-Process -FilePath $exe -ArgumentList $arguments"
			" } else { Start-Process -FilePath $exe } }"_q,
		u"Start-Sleep -Milliseconds 1500"_q,
		u"if (-not (Test-Path -LiteralPath $quit)) {"
			" Say 'no mark of the quit, nothing to watch'; exit }"_q,
		u"$old = Get-Process -Id $oldId"_q,
		u"if ($old -and (-not $old.WaitForExit(40000))) {"_q,
		u"Say 'the old process did not exit in 40 s, it is closed'"_q,
		u"try { $old.Kill(); [void]$old.WaitForExit(10000) } catch { }"_q,
		u"}"_q,
		u"Remove-Item -LiteralPath $quit -Force"_q,
		u"Start-Sleep -Seconds 3"_q,
		u"if (-not (Fresh)) {"
			" Say 'Telewhite did not restart itself, it is started'; Run }"_q,
		u"for ($i = 0; $i -lt 40; $i++) {"_q,
		u"if (-not (Test-Path -LiteralPath $mark)) { exit }"_q,
		u"Start-Sleep -Milliseconds 500"_q,
		u"}"_q,
		u"if (Fresh) {"
			" Say 'the new build runs, its start is not confirmed'; exit }"_q,
		u"Say 'the new build does not start, the previous one is put back'"_q,
		u"$bad = $exe + '.bad'"_q,
		u"try {"_q,
		u"Remove-Item -LiteralPath $bad -Force"_q,
		u"[IO.File]::Move($exe, $bad)"_q,
		u"[IO.File]::Move($backup, $exe)"_q,
		u"Remove-Item -LiteralPath $mark -Force"_q,
		u"Set-Content -LiteralPath $failed -Value"
			" 'новая сборка не запустилась, возвращена прежняя.'"
			" -Encoding UTF8"_q,
		u"Run"_q,
		u"Say 'the previous build is started'"_q,
		u"} catch {"_q,
		u"Say ('' + $_)"_q,
		u"try { if (-not (Test-Path -LiteralPath $exe)) {"
			" [IO.File]::Move($bad, $exe) } } catch { }"_q,
		u"}"_q,
	};
	const auto script = lines.join(u"\r\n"_q);
	// PowerShell takes the encoded command as base64 of UTF-16LE.
	const auto encoded = QByteArray(
		reinterpret_cast<const char*>(script.utf16()),
		script.size() * 2).toBase64();
	const auto started = QProcess::startDetached(u"powershell.exe"_q, {
		u"-NoProfile"_q,
		u"-NonInteractive"_q,
		u"-WindowStyle"_q,
		u"Hidden"_q,
		u"-EncodedCommand"_q,
		QString::fromLatin1(encoded),
	});
	UpdateLog(started
		? u"the new exe is in place, restart"_q
		: u"the new exe is in place, restart without the watcher"_q);
	cSetRestarting(true);
	Core::Quit();
	if (!Core::Quitting()) {
		// Something asks before the quit (a download, an upload): the
		// new build starts with the next launch of Telewhite.
		cSetRestarting(false);
		QFile::remove(UpdateFile(kUpdateQuit));
		Updates().offered = Updates().sha;
		Updates().state = UpdateState::Fresh;
		UpdateLog(u"the quit is put off by a question"_q);
		UpdatesToast(u"Обновление установлено, оно заработает "
			"после перезапуска Telewhite"_q);
	}
}

''')

_between(
    SETTINGS,
    r'''void DownloadUpdate() {''',
    r'''void OfferUpdate() {''',
    r'''void DownloadUpdate() {
	auto &updates = Updates();
	if (updates.url.isEmpty()
		|| updates.sums.isEmpty()
		|| updates.state.current() == UpdateState::Downloading) {
		return;
	}
	updates.state = UpdateState::Downloading;
	updates.progress = 0;
	updates.toasted = 0;
	UpdatesToast(u"Скачиваю обновление, Telewhite перезапустится сам"_q);
	const auto url = updates.url;
	const auto sha = updates.sha;
	UpdatesFetch(updates.sums, false, [=](QByteArray sums) {
		const auto expected = ExpectedHash(
			sums,
			QString::fromLatin1(kUpdatesArchive));
		if (expected.size() != 64) {
			UpdatesFailed(
				u"В релизе нет контрольной суммы архива, обновление отменено"_q);
			return;
		}
		UpdatesFetch(url, true, [=](QByteArray bytes) {
			UpdatesToast(u"Обновление скачано, устанавливаю"_q);
			// Batch 69: the archive is checked and unpacked next to the
			// running executable, the two are swapped by renames, all
			// of it in a thread. Telewhite quits only when the new
			// executable is in place.
			crl::async([=] {
				const auto actual = QCryptographicHash::hash(
					bytes,
					QCryptographicHash::Sha256).toHex();
				auto error = QString();
				auto backup = QString();
				if (bytes.isEmpty() || actual != expected) {
					error = u"Архив не прошёл проверку SHA-256, обновление отменено"_q;
				} else {
					UpdateLog(u"update to "_q
						+ sha
						+ u", the archive is checked, "_q
						+ QString::number(bytes.size())
						+ u" bytes"_q);
					const auto target = QString(cExeDir() + cExeName());
					const auto fresh = QString(target + u".new"_q);
					zlib::FileToRead reader(bytes);
					error = UpdateExtract(
						reader,
						fresh,
						zlib::kCaseInsensitive,
						kUpdateSmallestExe);
					reader.close();
					if (error.isEmpty()) {
						UpdateLog(u"the new exe is unpacked"_q);
						const auto swapped = UpdateSwapExecutable(
							fresh,
							target);
						backup = swapped.backup;
						error = swapped.error;
					}
					if (!error.isEmpty()) {
						UpdateLog(u"FAILED: "_q + error);
						error = u"Обновление не установилось: "_q + error;
						if (!error.endsWith(QChar('.'))) {
							error += u". Telewhite работает как раньше, "
								"журнал: telewhite_update.txt"_q;
						}
					}
				}
				crl::on_main([=] {
					if (!error.isEmpty()) {
						UpdatesFailed(error);
					} else {
						InstallUpdate(backup);
					}
				});
			});
		}, [](QString reason) {
			UpdatesFailed(u"Не удалось скачать обновление: "_q + reason);
		});
	}, [](QString reason) {
		UpdatesFailed(
			u"Не удалось скачать контрольные суммы: "_q + reason);
	});
}

''')

_edit(
    SETTINGS,
    r'''QTimer::singleShot(15000, [] { CheckUpdates(false); });''',
    r'''// Batch 69: tells that an update is installed and takes away what
	// the updates left behind.
	QTimer::singleShot(4500, [] {
		const auto installed = UpdateInstalled();
		if (!installed.isEmpty()) {
			UpdateInstalled() = QString();
			const auto current = QString::fromLatin1(TELEWHITE_SOURCE_SHA);
			const auto built = UpdatesBuilt();
			const auto other = (installed != u"?"_q)
				&& !current.isEmpty()
				&& !installed.startsWith(current)
				&& !current.startsWith(installed);
			if (other) {
				UpdatesToast(u"Обновление не применилось, работает "
					"прежняя сборка. Журнал: telewhite_update.txt"_q);
			} else if (built > 0) {
				UpdatesToast(u"Telewhite обновлён: сборка b"_q
					+ QString::number(built));
			} else {
				UpdatesToast(u"Telewhite обновлён"_q);
			}
		}
		if (Updates().state.current() != UpdateState::Downloading) {
			crl::async([target = QString(cExeDir() + cExeName())] {
				UpdateCleanup(target);
			});
		}
	});
	QTimer::singleShot(15000, [] { CheckUpdates(false); });''')

_edit(
    SNOWFALL,
    r'''#include "telewhite/telewhite_snow_layer.h"''',
    r'''#include "telewhite/telewhite_snow_layer.h"
#include "telewhite/telewhite_update_swap.h"''')

_edit(
    SNOWFALL,
    r'''perf.path = cWorkingDir() + u"telewhite_perf.txt"_q;''',
    r'''perf.path = cWorkingDir() + u"telewhite_perf.txt"_q;
			// Batch 69: the first window is made, an update that has
			// just been installed is confirmed for its watcher.
			UpdateConfirmStart();''')

MENUS = []

_place(
    MENUS,
    MENU,
    r'''#include "ui/ui_utility.h"''',
    r'''#include "ui/ui_utility.h"

// Telewhite, batch 69: the picture of a window, see below.
#include "../../../SourceFiles/telewhite/telewhite_live.h"''')

_edit(
    MENU,
    r'''	const auto origin = screen->geometry().topLeft();
	const auto shot = screen->grabWindow(
		0,
		global.x() - origin.x(),
		global.y() - origin.y(),
		global.width(),
		global.height());
	if (shot.isNull()) {
		return;
	}
	auto reduced = shot.toImage().scaled(
		std::max(shot.width() / kTelewhiteGlassDownscale, 1),
		std::max(shot.height() / kTelewhiteGlassDownscale, 1),
		Qt::IgnoreAspectRatio,
		Qt::SmoothTransformation
	).convertToFormat(QImage::Format_ARGB32_Premultiplied);''',
    r'''	// Telewhite, batch 69: a menu over the main window takes the pixels
	// from the picture of that window, it is what the window shows. The
	// copy of the screen was among the long events of the journal.
	const auto telewhiteStarted = Telewhite::PerfNow();
	auto reduced = QImage();
	const auto telewhiteFits = [&](QWidget *window) {
		return window
			&& (window != menu.get())
			&& (window->windowType() == Qt::Window)
			&& Telewhite::PerfWatched(window)
			&& window->isVisible()
			&& !window->isMinimized()
			&& QRect(
				window->mapToGlobal(QPoint()),
				window->size()).contains(global);
	};
	auto telewhiteUnder = QApplication::activeWindow();
	if (!telewhiteFits(telewhiteUnder)) {
		telewhiteUnder = nullptr;
		for (const auto window : QApplication::topLevelWidgets()) {
			if (telewhiteFits(window)) {
				telewhiteUnder = window;
				break;
			}
		}
	}
	if (telewhiteUnder) {
		const auto shown = Telewhite::LiveStoreFresh(
			telewhiteUnder,
			QRect(
				telewhiteUnder->mapFromGlobal(global.topLeft()),
				global.size()));
		if (!shown.isNull()) {
			reduced = Telewhite::LiveReduce(
				shown,
				shown.rect(),
				kTelewhiteGlassDownscale);
		}
	}
	if (reduced.isNull()) {
		const auto origin = screen->geometry().topLeft();
		const auto shot = screen->grabWindow(
			0,
			global.x() - origin.x(),
			global.y() - origin.y(),
			global.width(),
			global.height());
		if (shot.isNull()) {
			return;
		}
		reduced = shot.toImage().scaled(
			std::max(shot.width() / kTelewhiteGlassDownscale, 1),
			std::max(shot.height() / kTelewhiteGlassDownscale, 1),
			Qt::IgnoreAspectRatio,
			Qt::SmoothTransformation
		).convertToFormat(QImage::Format_ARGB32_Premultiplied);
	}
	Telewhite::PerfAdd("pop", Telewhite::PerfNow() - telewhiteStarted);''')

HEADERS = []

_place(
    HEADERS,
    SNOWFALL,
    r'''perf.header = u"batch 68, scale %1, ratio %2"_q.arg(''',
    r'''perf.header = u"batch 69, scale %1, ratio %2"_q.arg(''')

_place(
    HEADERS,
    STALL_H,
    r'''"# Telewhite, the stacks of the long events: batch 68."''',
    r'''"# Telewhite, the stacks of the long events: batch 69."''')

FEATURES = [
    {
        'id': 'menu-backdrop-store',
        'title': 'a glass menu takes its backdrop from the window',
        'pieces': MENUS,
    },
    {
        'id': 'log-headers-69',
        'title': 'the headers of the logs: batch 69',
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
