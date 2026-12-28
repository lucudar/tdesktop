'''
This file is part of Telewhite, a fork of Telegram Desktop.

For license and copyright information please follow this link:
https://github.com/telegramdesktop/tdesktop/blob/master/LEGAL

Batch 68: the update that does not hang.

Wkn pressed "update" and Telewhite did not come back for 15
minutes. The archive of b80 was taken from GitHub twice by the client,
so the download works, what broke after it is not known: the script
left no trace that can be read from outside. Every weak place of the
update is made strong and every step is written to a log:
- a download that stands still for a minute is stopped with an error,
  the progress is told by toasts;
- an old process that does not exit in 20 s is closed by force;
- the copy of the new exe is tried for ten seconds;
- a new build that falls on the start is replaced by the old one;
- the reason of a failed update is shown on the next start.
See telewhite_patch.py for the format and docs/TELEWHITE_BATCH_68.md.
'''
import os
import sys

import telewhite_patch
import telewhite_patch_batch67
from telewhite_patch_batch48 import _place

SETTINGS = 'Telegram/SourceFiles/telewhite/telewhite_settings.cpp'
SNOWFALL = 'Telegram/SourceFiles/telewhite/telewhite_snowfall.cpp'
STALL_H = 'Telegram/SourceFiles/telewhite/telewhite_stall.h'

UPDATE = []

_place(
    UPDATE,
    SETTINGS,
    r'''#include "base/timer.h"''',
    r'''#include "base/timer.h"
#include "settings.h"''')

_place(
    UPDATE,
    SETTINGS,
    r'''	base::Timer timer;
	bool started = false;
};''',
    r'''	base::Timer timer;
	bool started = false;
	// Batch 68: the last quarter of the download told by a toast.
	int toasted = 0;
};''')

_place(
    UPDATE,
    SETTINGS,
    r'''	const auto reply = UpdatesManager()->get(request);
	if (progress) {
		QObject::connect(
			reply,
			&QNetworkReply::downloadProgress,
			reply,
			[=](qint64 received, qint64 total) {
				if (total > 0) {
					Updates().progress = int(received * 100 / total);
				}
			});
	}
	QObject::connect(reply, &QNetworkReply::finished, reply, [=] {
		reply->deleteLater();
		if (reply->error() != QNetworkReply::NoError) {
			fail(UpdatesError(reply));
			return;
		}
		done(reply->readAll());
	});''',
    r'''	const auto reply = UpdatesManager()->get(request);
	Updates().activeRequest = reply;
	// Batch 68: a download that stands still is stopped with an error
	// instead of waiting forever, its progress is told by toasts.
	const auto stall = new QTimer(reply);
	stall->setSingleShot(true);
	stall->setInterval(std::chrono::seconds(progress ? 60 : 30));
	QObject::connect(stall, &QTimer::timeout, reply, [=] {
		reply->setProperty("telewhiteStalled", true);
		reply->abort();
	});
	stall->start();
	QObject::connect(
		reply,
		&QNetworkReply::downloadProgress,
		reply,
		[=](qint64 received, qint64 total) {
			stall->start();
			if (!progress || total <= 0) {
				return;
			}
			auto &updates = Updates();
			const auto percent = int(received * 100 / total);
			updates.progress = percent;
			const auto quarter = percent / 25;
			if (quarter > updates.toasted && quarter < 4) {
				updates.toasted = quarter;
				UpdatesToast(u"Обновление: скачано "_q
					+ QString::number(quarter * 25)
					+ u"%"_q);
			}
		});
	QObject::connect(reply, &QNetworkReply::finished, reply, [=] {
		reply->deleteLater();
		Updates().activeRequest = nullptr;
		if (RecheckUpdateChannel()) {
			return;
		} else if (reply->property("telewhiteStalled").toBool()) {
			fail(u"загрузка остановилась, проверьте связь"_q);
			return;
		} else if (reply->error() != QNetworkReply::NoError) {
			fail(UpdatesError(reply));
			return;
		}
		done(reply->readAll());
	});''')

_place(
    UPDATE,
    SETTINGS,
    r'''		u"$log = "_q + quoted(folder + u"/update-error.txt"_q),
		u"$backup = $exe + '.old'"_q,
		u"$saved = $false"_q,
		u"Wait-Process -Id "_q
			+ QString::number(QCoreApplication::applicationPid())
			+ u" -Timeout 60 -ErrorAction SilentlyContinue"_q,
		u"Start-Sleep -Milliseconds 500"_q,
		u"try {"_q,
		u"\tAdd-Type -AssemblyName System.IO.Compression.FileSystem"_q,
		u"\t[IO.Compression.ZipFile]::ExtractToDirectory($zip, $files)"_q,
		u"\t$new = Join-Path $files 'Telewhite.exe'"_q,
		u"\tif (-not (Test-Path -LiteralPath $new)) {"
			" $new = Join-Path $files 'Telegram.exe' }"_q,
		u"\tif (-not (Test-Path -LiteralPath $new)) {"
			" throw 'No Telewhite.exe in the archive' }"_q,
		u"\tCopy-Item -LiteralPath $exe -Destination $backup -Force"_q,
		u"\t$saved = $true"_q,
		u"\tCopy-Item -LiteralPath $new -Destination $exe -Force"_q,
		u"\t$license = Join-Path $files 'LICENSE.txt'"_q,
		u"\tif (Test-Path -LiteralPath $license) {"
			" Copy-Item -LiteralPath $license -Destination"
			" (Join-Path ([IO.Path]::GetDirectoryName($exe)) 'LICENSE.txt')"
			" -Force -ErrorAction SilentlyContinue }"_q,
		u"} catch {"_q,
		u"\t$_ | Out-File -LiteralPath $log -Encoding utf8"_q,
		u"\tif ($saved) { Copy-Item -LiteralPath $backup -Destination $exe"
			" -Force -ErrorAction SilentlyContinue }"_q,
		u"}"_q,
		u"Start-Process -FilePath $exe"_q,''',
    r'''		// Batch 68: every step is written to telewhite_update.txt in
		// the working folder. An old process that does not exit is
		// closed by force, the copy is tried for ten seconds, a new
		// build that falls on the start is replaced by the old one.
		u"$log = "_q + quoted(cWorkingDir() + u"telewhite_update.txt"_q),
		u"$failed = "_q
			+ quoted(cWorkingDir() + u"telewhite_update_failed.txt"_q),
		u"$backup = $exe + '.old'"_q,
		u"$saved = $false"_q,
		u"$placed = $false"_q,
		u"function Say($text) { try { Add-Content -LiteralPath $log"
			" -Value ((Get-Date -Format 'yyyy-MM-dd HH:mm:ss') + ' '"
			" + $text) -Encoding UTF8 } catch { } }"_q,
		u"Say ('update to ' + "_q
			+ QuotePowerShell(Updates().sha)
			+ u")"_q,
		u"try {"_q,
		u"\t$old = Get-Process -Id "_q
			+ QString::number(QCoreApplication::applicationPid())
			+ u" -ErrorAction SilentlyContinue"_q,
		u"\tif ($old -and ($old.Path -eq $exe)"
			" -and (-not $old.WaitForExit(20000))) {"_q,
		u"\t\tSay 'the old process did not exit in 20 s, it is closed'"_q,
		u"\t\t$old.Kill()"_q,
		u"\t\t[void]$old.WaitForExit(10000)"_q,
		u"\t}"_q,
		u"} catch { Say ('wait: ' + $_) }"_q,
		u"Start-Sleep -Milliseconds 500"_q,
		u"try {"_q,
		u"\tAdd-Type -AssemblyName System.IO.Compression.FileSystem"_q,
		u"\tif (Test-Path -LiteralPath $files) {"
			" Remove-Item -LiteralPath $files -Recurse -Force }"_q,
		u"\t[IO.Compression.ZipFile]::ExtractToDirectory($zip, $files)"_q,
		u"\t$new = Join-Path $files 'Telewhite.exe'"_q,
		u"\tif (-not (Test-Path -LiteralPath $new)) {"
			" $new = Join-Path $files 'Telegram.exe' }"_q,
		u"\tif (-not (Test-Path -LiteralPath $new)) {"
			" throw 'No Telewhite.exe in the archive' }"_q,
		u"\tCopy-Item -LiteralPath $exe -Destination $backup -Force"_q,
		u"\t$saved = $true"_q,
		u"\tfor ($i = 0; -not $placed; $i++) {"_q,
		u"\t\ttry { Copy-Item -LiteralPath $new -Destination $exe -Force;"
			" $placed = $true }"_q,
		u"\t\tcatch { if ($i -ge 9) { throw }; Start-Sleep -Seconds 1 }"_q,
		u"\t}"_q,
		u"\t$license = Join-Path $files 'LICENSE.txt'"_q,
		u"\tif (Test-Path -LiteralPath $license) {"
			" Copy-Item -LiteralPath $license -Destination"
			" (Join-Path ([IO.Path]::GetDirectoryName($exe)) 'LICENSE.txt')"
			" -Force -ErrorAction SilentlyContinue }"_q,
		u"\tSay 'the new exe is in place'"_q,
		u"} catch {"_q,
		u"\tSay ('FAILED: ' + $_)"_q,
		u"\ttry { Set-Content -LiteralPath $failed -Value ('' + $_)"
			" -Encoding UTF8 } catch { }"_q,
		u"\tif ($saved -and (-not $placed)) {"
			" Copy-Item -LiteralPath $backup -Destination $exe"
			" -Force -ErrorAction SilentlyContinue }"_q,
		u"}"_q,
		u"try {"_q,
		u"\t$run = Start-Process -FilePath $exe -PassThru"_q,
		u"\t$null = $run.Handle"_q,
		u"\tif ($placed -and $run.WaitForExit(15000)"
			" -and ($run.ExitCode -ne 0)) {"_q,
		u"\t\tSay ('the new build exited with the code '"
			" + $run.ExitCode + ', the old one is put back')"_q,
		u"\t\tSet-Content -LiteralPath $failed -Value"
			" 'новая сборка не запустилась, возвращена прежняя.'"
			" -Encoding UTF8"_q,
		u"\t\tCopy-Item -LiteralPath $backup -Destination $exe -Force"_q,
		u"\t\tStart-Process -FilePath $exe"_q,
		u"\t} else { Say 'started' }"_q,
		u"} catch { Say ('start: ' + $_) }"_q,''')

_place(
    UPDATE,
    SETTINGS,
    r'''		UpdatesFailed(u"Не удалось запустить обновление"_q);
		return;
	}
	Core::Quit();''',
    r'''		UpdatesFailed(u"Не удалось запустить обновление"_q);
		return;
	}
	Core::Quit();
	if (!Core::Quitting()) {
		// Batch 68: something asks before the quit (a download, an
		// upload), the script closes Telewhite itself in 20 s.
		UpdatesToast(
			u"Обновление готово, Telewhite закроется через 20 секунд"_q);
	}''')

_place(
    UPDATE,
    SETTINGS,
    r'''	updates.state = UpdateState::Downloading;
	updates.progress = 0;''',
    r'''	updates.state = UpdateState::Downloading;
	updates.progress = 0;
	updates.toasted = 0;''')

_place(
    UPDATE,
    SETTINGS,
    r'''	updates.started = true;
	QTimer::singleShot(15000, [] { CheckUpdates(false); });''',
    r'''	updates.started = true;
	// Batch 68: tells why the last update was not installed.
	QTimer::singleShot(4000, [] {
		const auto path = cWorkingDir()
			+ u"telewhite_update_failed.txt"_q;
		auto file = QFile(path);
		if (!file.open(QIODevice::ReadOnly)) {
			return;
		}
		auto reason = QString::fromUtf8(file.readAll());
		file.close();
		QFile::remove(path);
		reason = reason.remove(QChar(0xFEFF)).trimmed().left(200);
		if (!reason.isEmpty()) {
			UpdatesToast(u"Обновление не установилось: "_q
				+ reason
				+ u" Журнал: telewhite_update.txt"_q);
		}
	});
	QTimer::singleShot(15000, [] { CheckUpdates(false); });''')

HEADERS = []

_place(
    HEADERS,
    SNOWFALL,
    r'''perf.header = u"batch 67, scale %1, ratio %2"_q.arg(''',
    r'''perf.header = u"batch 68, scale %1, ratio %2"_q.arg(''')

_place(
    HEADERS,
    STALL_H,
    r'''"# Telewhite, the stacks of the long events: batch 67."''',
    r'''"# Telewhite, the stacks of the long events: batch 68."''')

FEATURES = [
    {
        'id': 'update-sturdy',
        'title': 'the update does not hang and tells what went wrong',
        'pieces': UPDATE,
    },
    {
        'id': 'log-headers-68',
        'title': 'the headers of the logs: batch 68',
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
