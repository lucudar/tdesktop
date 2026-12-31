'''
This file is part of Telewhite, a fork of Telegram Desktop.

For license and copyright information please follow this link:
https://github.com/telegramdesktop/tdesktop/blob/master/LEGAL

Batch 71: an update is put by the installer, as in Telegram.

Wkn, 12.12.2026: "the restart after an update: an installer, not just
clicked and the exe started, as in ordinary Telegram". A new build is
downloaded in the background now: the installer of the release, checked
by SHA-256. When it is here the button "Update Telewhite" appears under
the chats list. A click closes Telewhite, the installer shows its
progress window, replaces the files and starts Telewhite again, see
telewhite/telewhite_update_setup.h. The way of batch 69 stays as the
second one.

Also the dim over a special layer under a box has the outline of the
layer: its corners were dimmed twice and stood out as dark squares.
See telewhite_patch.py for the format and docs/TELEWHITE_BATCH_71.md.
'''
import os
import sys

import telewhite_patch
import telewhite_patch_batch70
from telewhite_patch_batch48 import _place

SETTINGS = 'Telegram/SourceFiles/telewhite/telewhite_settings.cpp'
SETTINGS_H = 'Telegram/SourceFiles/telewhite/telewhite_settings.h'
SNOWFALL = 'Telegram/SourceFiles/telewhite/telewhite_snowfall.cpp'
STALL_H = 'Telegram/SourceFiles/telewhite/telewhite_stall.h'
DIALOGS = 'Telegram/SourceFiles/dialogs/dialogs_widget.cpp'
LAYER = 'Telegram/lib_ui/ui/layers/layer_widget.cpp'
ISS = 'Telegram/build/telewhite_setup.iss'

UPDATES = []
BUTTON = []
SETUP = []
DIM = []
HEADERS = []

# The update through the installer.

_place(
    UPDATES,
    SETTINGS,
    r'''#include "telewhite/telewhite_update_swap.h"''',
    r'''#include "telewhite/telewhite_update_swap.h"
#include "telewhite/telewhite_update_setup.h"''')

_place(
    UPDATES,
    SETTINGS,
    r'''Downloading,
	Failed,
};''',
    r'''Downloading,
	Failed,
	// Batch 71: the installer is downloaded and checked, a click
	// installs the update.
	Ready,
};''')

_place(
    UPDATES,
    SETTINGS,
    r'''int toasted = 0;
};''',
    r'''int toasted = 0;
	// Batch 71: the build whose installer is here and waits for the
	// click, the build that is put the way of batch 69, whether the
	// user has asked for the last check.
	rpl::variable<QString> ready;
	int nextBuild = 0;
	QByteArray setupHash;
	bool verifying = false;
	QString plain;
	bool manual = false;
};''')

_place(
    UPDATES,
    SETTINGS,
    r'''void DownloadUpdate() {''',
    r'''void DownloadUpdate();
void OfferUpdate();

// Batch 71: the installer of the release puts the update in place, see
// telewhite_update_setup.h. The installer is started while Telewhite is
// in front, so its window opens over the other windows; it waits till
// Telewhite is closed and starts Telewhite again.
void StartVerifiedUpdate() {
	auto &updates = Updates();
	const auto sha = updates.ready.current();
	if (sha.isEmpty()
		|| sha != updates.sha
		|| (updates.prerelease && !UpdatesBeta())
		|| updates.state.current() != UpdateState::Ready
		|| Core::Quitting()) {
		return;
	} else if (!QFile::exists(UpdateSetupPath())) {
		// The installer was taken away: it is downloaded again. Not
		// inside the click, the button goes away with that.
		crl::on_main([=] {
			auto &now = Updates();
			if (now.ready.current() != sha) {
				return;
			}
			now.ready = QString();
			now.manual = true;
			now.state = UpdateState::Available;
			DownloadUpdate();
		});
		return;
	} else if (Core::App().preventsQuit(Core::QuitReason::Default)) {
		// A box asks about an upload, a download or an export that
		// the quit stops: nothing is started.
		UpdateLog(u"the quit is put off by a question"_q);
		UpdatesToast(u"Сначала закончите загрузку или экспорт, потом "
			"нажмите «Обновить Telewhite» ещё раз"_q);
		return;
	}
	UpdateLog(QString(u"update to "_q
		+ sha
		+ u": the installer is started, Telewhite quits"_q));
	if (UpdateSetupStart(sha)) {
		Core::Quit();
		return;
	}
	// The installer did not start: this build goes the way of batch 69.
	crl::on_main([=] {
		auto &now = Updates();
		if (now.ready.current() != sha) {
			return;
		}
		now.ready = QString();
		now.plain = sha;
		now.state = UpdateState::Available;
		now.offered = QString();
		UpdatesToast(u"Установщик не запустился, обновление пойдёт "
			"прежним способом"_q);
		OfferUpdate();
	});
}

void InstallReadyUpdate() {
	auto &updates = Updates();
	const auto sha = updates.ready.current();
	if (updates.verifying || sha.isEmpty()
		|| updates.state.current() != UpdateState::Ready) {
		return;
	}
	updates.verifying = true;
	const auto path = UpdateSetupPath();
	const auto wanted = updates.setupHash;
	crl::async([=] {
		const auto valid = (wanted.size() == 64) && (UpdateSetupHash(path) == wanted);
		crl::on_main([=] {
			auto &now = Updates();
			now.verifying = false;
			if (now.ready.current() != sha
				|| now.state.current() != UpdateState::Ready
				|| now.setupHash != wanted
				|| (now.prerelease && !UpdatesBeta())) {
				return;
			}
			if (valid) {
				StartVerifiedUpdate();
			} else {
				now.ready = QString();
				now.manual = true;
				now.state = UpdateState::Available;
				DownloadUpdate();
			}
		});
	});
}

// After a check by hand a box asks to install the update that is here.
void OfferReady() {
	auto &updates = Updates();
	const auto strong = updates.controller.get();
	if (!strong || updates.ready.current().isEmpty()) {
		return;
	}
	const auto ready = updates.ready.current();
	strong->show(Ui::MakeConfirmBox({
		.text = (updates.prerelease
			? u"Бета-сборка Telewhite b"_q
			: u"Стабильная сборка Telewhite b"_q)
			+ QString::number(updates.nextBuild)
			+ u" скачана и проверена. Обновить и перезапустить Telewhite? "
			u"Чаты и настройки останутся на месте."_q,
		.confirmed = [=](Fn<void()> close) {
			close();
			if (Updates().ready.current() == ready) {
				InstallReadyUpdate();
			}
		},
		.confirmText = u"Обновить и перезапустить"_q,
		.cancelText = u"Позже"_q,
	}));
}

// The installer of the build is here and checked: as in Telegram the
// update waits for a click on the button under the chats list.
void UpdateSetupReady(const QString &sha, bool fresh) {
	auto &updates = Updates();
	updates.ready = sha;
	updates.state = UpdateState::Ready;
	UpdateLog(QString(u"update to "_q
		+ sha
		+ (fresh
			? u": the installer is downloaded and checked"_q
			: u": the installer is here since the last run"_q)));
	if (updates.manual) {
		OfferReady();
	} else if (fresh) {
		UpdatesToast(u"Обновление скачано. Кнопка «Обновить Telewhite» "
			"внизу списка чатов"_q);
	}
}

void DownloadSetup(
		const QString &archive,
		const QString &sha,
		const QByteArray &wanted) {
	const auto link = QString(archive).replace(
		QString::fromLatin1(kUpdatesArchive),
		QString::fromLatin1(kUpdateSetupName));
	const auto failed = [](const QString &text) {
		auto &now = Updates();
		if (now.manual) {
			UpdatesFailed(text);
		} else {
			// A download in the background fails without a toast, the
			// row of the settings offers to try again.
			now.state = UpdateState::Available;
			UpdateLog(QString(u"FAILED: "_q + text));
		}
	};
	const auto fetch = [=] {
		UpdatesFetch(link, true, [=](QByteArray bytes) {
			crl::async([=] {
				const auto actual = QCryptographicHash::hash(
					bytes,
					QCryptographicHash::Sha256).toHex();
				auto error = QString();
				if ((bytes.size() < kUpdateSmallestSetup)
					|| (actual != wanted)) {
					error = u"Установщик не прошёл проверку SHA-256, "
						"обновление отменено"_q;
				} else {
					const auto reason = UpdateSetupStore(bytes);
					if (!reason.isEmpty()) {
						error = u"Не удалось сохранить обновление: "_q
							+ reason;
					}
				}
				crl::on_main([=] {
					if (RecheckUpdateChannel()) {
						return;
					} else if (!error.isEmpty()) {
						failed(error);
					} else {
						UpdateSetupReady(sha, true);
					}
				});
			});
		}, [=](QString reason) {
			failed(QString(u"Не удалось скачать обновление: "_q + reason));
		});
	};
	// The installer of this build may be here since the last run.
	crl::async([=] {
		const auto kept = (UpdateSetupHash(UpdateSetupPath()) == wanted);
		crl::on_main([=] {
			if (RecheckUpdateChannel()) {
				return;
			} else if (kept) {
				UpdateSetupReady(sha, false);
			} else {
				fetch();
			}
		});
	});
}

void DownloadUpdate() {''')

_place(
    UPDATES,
    SETTINGS,
    r'''updates.state = UpdateState::Downloading;
	updates.progress = 0;
	updates.toasted = 0;
	UpdatesToast(u"Скачиваю обновление, Telewhite перезапустится сам"_q);
	const auto url = updates.url;
	const auto sha = updates.sha;
	UpdatesFetch(updates.sums, false, [=](QByteArray sums) {
		const auto expected = ExpectedHash(
			sums,
			QString::fromLatin1(kUpdatesArchive));''',
    r'''updates.state = UpdateState::Downloading;
	updates.progress = 0;
	const auto url = updates.url;
	const auto sha = updates.sha;
	// Batch 71: the installer of the release when it can put this
	// build. It is downloaded without the toasts unless the user asked.
	const auto telewhiteSetup = UpdateSetupAllowed(sha)
		&& (updates.plain != sha);
	const auto telewhiteQuiet = telewhiteSetup && !updates.manual;
	updates.toasted = telewhiteQuiet ? 4 : 0;
	if (!telewhiteSetup) {
		UpdatesToast(
			u"Скачиваю обновление, Telewhite перезапустится сам"_q);
	} else if (!telewhiteQuiet) {
		UpdatesToast(u"Скачиваю обновление"_q);
	}
	UpdatesFetch(updates.sums, false, [=](QByteArray sums) {
		if (telewhiteSetup) {
			const auto wanted = ExpectedHash(
				sums,
				QString::fromLatin1(kUpdateSetupName));
			if (wanted.size() == 64) {
				Updates().setupHash = wanted;
				DownloadSetup(url, sha, wanted);
				return;
			}
			// A release without the installer is put the way of batch
			// 69, after a question: Telewhite restarts at once then.
			auto &now = Updates();
			now.plain = sha;
			now.state = UpdateState::Available;
			now.offered = QString();
			OfferUpdate();
			return;
		}
		const auto expected = ExpectedHash(
			sums,
			QString::fromLatin1(kUpdatesArchive));''')

_place(
    UPDATES,
    SETTINGS,
    r'''}, [](QString reason) {
		UpdatesFailed(
			u"Не удалось скачать контрольные суммы: "_q + reason);
	});''',
    r'''}, [=](QString reason) {
		if (telewhiteQuiet) {
			// Batch 71: the next check tries again.
			Updates().state = UpdateState::Available;
			return;
		}
		UpdatesFailed(
			u"Не удалось скачать контрольные суммы: "_q + reason);
	});''')

_place(
    UPDATES,
    SETTINGS,
    r'''now.state = UpdateState::Available;
	if (manual) {
		now.offered = QString();
	}
	OfferUpdate();
}''',
    r'''now.manual = manual;
	if ((now.ready.current() == sha)
		&& QFile::exists(UpdateSetupPath())) {
		// Batch 71: the installer of this build is already here.
		now.state = UpdateState::Ready;
		if (manual) {
			OfferReady();
		}
		return;
	}
	now.state = UpdateState::Available;
	if (manual) {
		now.offered = QString();
	}
	if (UpdateSetupAllowed(sha) && (now.plain != sha)) {
		// Batch 71: as in Telegram the update is downloaded at once
		// and waits for a click on the button under the chats list.
		now.ready = QString();
		DownloadUpdate();
	} else {
		OfferUpdate();
	}
}''')

_place(
    UPDATES,
    SETTINGS,
    r'''case UpdateState::Failed: return u"Ошибка, ещё раз"_q;''',
    r'''case UpdateState::Failed: return u"Ошибка, ещё раз"_q;
	case UpdateState::Ready: return u"Обновить"_q;''')

_place(
    UPDATES,
    SETTINGS,
    r'''if (Updates().state.current() == UpdateState::Available) {
				Updates().offered = QString();
				OfferUpdate();
			} else {
				CheckUpdates(true);
			}''',
    r'''auto &telewhiteNow = Updates();
			const auto telewhiteState = telewhiteNow.state.current();
			if (!telewhiteNow.ready.current().isEmpty()
				&& (telewhiteState != UpdateState::Checking)
				&& (telewhiteState != UpdateState::Downloading)) {
				// Batch 71: the update is here, the click asks to
				// install it.
				OfferReady();
			} else if (telewhiteState == UpdateState::Available) {
				telewhiteNow.manual = true;
				telewhiteNow.offered = QString();
				if (UpdateSetupAllowed(telewhiteNow.sha)
					&& (telewhiteNow.plain != telewhiteNow.sha)) {
					DownloadUpdate();
				} else {
					OfferUpdate();
				}
			} else {
				CheckUpdates(true);
			}''')

_place(
    UPDATES,
    SETTINGS,
    r'''if (other) {
				UpdatesToast(u"Обновление не применилось, работает "
					"прежняя сборка. Журнал: telewhite_update.txt"_q);''',
    r'''if (!other) {
				// Batch 71: the installer of this build is not needed
				// any more.
				crl::async([] {
					UpdateSetupDone();
				});
			}
			if (other) {
				UpdatesToast(u"Обновление не применилось, работает "
					"прежняя сборка. Журналы: telewhite_update.txt "
					"и telewhite_setup_log.txt"_q);''')

_place(
    UPDATES,
    SETTINGS,
    r'''updates.timer.setCallback([] { CheckUpdates(false); });
	updates.timer.callEach(crl::time(6) * 60 * 60 * 1000);
}''',
    r'''updates.timer.setCallback([] { CheckUpdates(false); });
	updates.timer.callEach(crl::time(6) * 60 * 60 * 1000);
}

rpl::producer<bool> UpdateReadyValue() {
	return Updates().ready.value(
	) | rpl::map([](const QString &sha) {
		return !sha.isEmpty();
	}) | rpl::distinct_until_changed();
}

void UpdateReadyInstall() {
	InstallReadyUpdate();
}''')

_place(
    UPDATES,
    SETTINGS_H,
    r'''void SetupUpdates(not_null<Window::SessionController*> controller);''',
    r'''void SetupUpdates(not_null<Window::SessionController*> controller);

// Batch 71: an update is downloaded and waits for the click on the
// button under the chats list.
[[nodiscard]] rpl::producer<bool> UpdateReadyValue();
void UpdateReadyInstall();''')

# The button under the chats list.

_place(
    BUTTON,
    DIALOGS,
    r'''#include "ui/painter.h"''',
    r'''#include "ui/painter.h"
#include "telewhite/telewhite_settings.h"''')

_place(
    BUTTON,
    DIALOGS,
    r'''if (!Core::UpdaterDisabled()) {
		Core::UpdateChecker checker;''',
    r'''// Telewhite, batch 71: an update of Telewhite that is downloaded
	// waits for a click on the button under the chats list.
	Telewhite::UpdateReadyValue(
	) | rpl::on_next([=](bool ready) {
		if (_layout == Layout::Child) {
			return;
		} else if (ready && !_updateTelegram) {
			_updateTelegram.create(
				this,
				u"Обновить Telewhite"_q,
				st::dialogsUpdateButton,
				st::dialogsInstallUpdate,
				st::dialogsInstallUpdateOver,
				true);
			_updateTelegram->show();
			_updateTelegram->setClickedCallback([] {
				Telewhite::UpdateReadyInstall();
			});
			if (_connecting) {
				_connecting->raise();
			}
			updateControlsGeometry();
		} else if (!ready && _updateTelegram) {
			_updateTelegram.destroy();
			updateControlsGeometry();
		}
	}, lifetime());

	if (!Core::UpdaterDisabled()) {
		Core::UpdateChecker checker;''')

_place(
    BUTTON,
    DIALOGS,
    r'''if (_hasTextIcon) {
		auto gradient = QLinearGradient(0, 0, width(), 0);''',
    r'''if (_hasTextIcon && Telewhite::GlassUiEnabled()) {
		// Telewhite, batch 71: with the glass the button of an update
		// is a floating capsule, not a bar from edge to edge.
		p.fillRect(r, st::dialogsBg);
		const auto telewhiteSide = style::ConvertScaleExact(6.);
		const auto telewhiteShape = QRectF(r).marginsRemoved(QMarginsF(
			telewhiteSide,
			telewhiteSide * 2. / 3.,
			telewhiteSide,
			telewhiteSide * 2. / 3.));
		const auto telewhiteRound = telewhiteShape.height() / 2.;
		auto telewhitePath = QPainterPath();
		telewhitePath.addRoundedRect(
			telewhiteShape,
			telewhiteRound,
			telewhiteRound);
		auto telewhiteFill = QLinearGradient(0, 0, width(), 0);
		telewhiteFill.setStops({
			{ 0., st::groupCallLive1->c },
			{ 1., st::groupCallLive2->c },
		});
		{
			auto hq = PainterHighQualityEnabler(p);
			p.fillPath(telewhitePath, QBrush(telewhiteFill));
			if (over) {
				p.fillPath(
					telewhitePath,
					anim::with_alpha(
						st::universalRippleAnimation.color->c,
						.3));
			}
		}
		if (!isDisabled()) {
			p.save();
			p.setClipPath(telewhitePath);
			paintRipple(p, 0, 0, &st::universalRippleAnimation.color->c);
			p.restore();
		}
	} else if (_hasTextIcon) {
		auto gradient = QLinearGradient(0, 0, width(), 0);''')

# The installer in the update mode.

_place(
    SETUP,
    ISS,
    r'''function PrepareToInstall(var NeedsRestart: Boolean): String;
begin
  StopRunningCopies;
  Result := '';
end;''',
    r'''// Batch 71: an update that Telewhite has started itself, Setup is run
// with /TWUPDATE=path of Telewhite.exe. Telewhite closes itself, up to
// half a minute is given for that: a running Telewhite.exe can't be
// opened for writing.
procedure WaitForTelewhite;
var
  Exe: String;
  I: Integer;
begin
  Exe := ExpandConstant('{param:TWUPDATE|}');
  if Exe = '' then
    Exit;
  for I := 1 to 120 do
  begin
    if not FileExists(Exe) then
      Break;
    if SaveStringToFile(Exe, '', True) then
      Break;
    Sleep(250);
  end;
end;

// Setup starts that file when it ends, with any result: after a failure
// the build that was there is started.
procedure DeinitializeSetup;
var
  Exe: String;
  ResultCode: Integer;
begin
  Exe := ExpandConstant('{param:TWUPDATE|}');
  if (Exe <> '') and FileExists(Exe) then
    Exec(Exe, '', ExtractFileDir(Exe), SW_SHOWNORMAL, ewNoWait, ResultCode);
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
begin
  WaitForTelewhite;
  StopRunningCopies;
  Result := '';
end;''')

# The dim over a special layer under a box.

_place(
    DIM,
    LAYER,
    r'''auto p = QPainter(raw);
			p.fillRect(raw->rect(), st::layerBg);''',
    r'''auto p = QPainter(raw);
			// Telewhite, batch 71: the dim has the outline of the
			// layer, see SheetFrame::refresh(). It was a rect: the
			// corners of the layer show the window behind it, they
			// were dimmed twice and stood out as dark squares.
			const auto telewhitePlace = raw->geometry();
			const auto telewhiteRadius = Telewhite::FrameRadius(style::ConvertScaleExact(1.));
			const auto telewhiteExtra = 3. * telewhiteRadius;
			const auto telewhiteTop = (telewhitePlace.y() > 0);
			const auto telewhiteBottom = (telewhitePlace.y()
				+ telewhitePlace.height() < height());
			const auto telewhiteOutline = Telewhite::LiquidPath(
				QRectF(
					0.,
					telewhiteTop ? 0. : -telewhiteExtra,
					telewhitePlace.width(),
					telewhitePlace.height()
						+ (telewhiteTop ? 0. : telewhiteExtra)
						+ (telewhiteBottom ? 0. : telewhiteExtra)),
				telewhiteRadius);
			{
				auto hq = PainterHighQualityEnabler(p);
				p.fillPath(telewhiteOutline, st::layerBg);
			}
			p.setClipPath(telewhiteOutline);''')

# The headers of the logs.

_place(
    HEADERS,
    SNOWFALL,
    r'''perf.header = u"batch 70, scale %1, ratio %2"_q.arg(''',
    r'''perf.header = u"batch 71, scale %1, ratio %2"_q.arg(''')

_place(
    HEADERS,
    STALL_H,
    r'''"# Telewhite, the stacks of the long events: batch 70."''',
    r'''"# Telewhite, the stacks of the long events: batch 71."''')

FEATURES = [
    {
        'id': 'update-installer',
        'title': 'an update is put by the installer of the release',
        'pieces': UPDATES,
    },
    {
        'id': 'update-button',
        'title': 'the button of a downloaded update under the chats list',
        'pieces': BUTTON,
    },
    {
        'id': 'setup-update-mode',
        'title': 'the installer waits for Telewhite and starts it again',
        'pieces': SETUP,
    },
    {
        'id': 'layer-dim-outline',
        'title': 'the dim of a layer under a box has its outline',
        'pieces': DIM,
    },
    {
        'id': 'log-headers-71',
        'title': 'the headers of the logs: batch 71',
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
