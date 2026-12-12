/*
This file is part of Telewhite, a fork of Telegram Desktop.

For license and copyright information please follow this link:
https://github.com/telegramdesktop/tdesktop/blob/master/LEGAL
*/
#pragma once

#include "telewhite/telewhite_transcribe.h"

#include "data/data_document.h"
#include "data/data_document_media.h"
#include "data/data_file_origin.h"
#include "data/data_media_types.h"
#include "data/data_session.h"
#include "history/history_item.h"
#include "main/main_session.h"
#include "storage/file_download.h"
#include "window/window_controller.h"

#include <QtCore/QCoreApplication>
#include <QtCore/QFile>
#include <QtCore/QRandomGenerator>
#include <QtNetwork/QNetworkAccessManager>
#include <QtNetwork/QNetworkReply>
#include <QtNetwork/QNetworkRequest>

// Batch 74: the way of a record to the service of the user and of the
// text back. The file of the message is taken as Telegram has it, from
// the memory or from the disk, and loaded first when it is not here
// yet. Then it goes in one request, see
// telewhite/telewhite_transcribe_api.h for the form and the answers.
// Used by api/api_transcribes.cpp alone.

namespace Telewhite {

// The text or, when there is none, why: one of the two is empty.
using TranscribeDone = Fn<void(const QString &text, const QString &error)>;

// Never destroyed by hand: a child of the application.
[[nodiscard]] inline QNetworkAccessManager *TranscribeManager() {
	static const auto result = new QNetworkAccessManager(
		QCoreApplication::instance());
	return result;
}

// Why there is no text, told over the window the user looks at.
inline void TranscribeToast(const QString &error) {
	if (const auto window = Core::App().activeWindow()) {
		window->showToast(
			QString(u"Не удалось расшифровать: "_q + error),
			crl::time(6000));
	}
}

inline void TranscribeSend(
		const QByteArray &file,
		const QString &mime,
		TranscribeDone done) {
	const auto settings = TranscribeStored();
	const auto endpoint = TranscribeEndpoint(settings.url);
	if (settings.key.isEmpty() || !endpoint.isValid()) {
		done(QString(), u"в настройках нет ключа или адреса сервиса"_q);
		return;
	}
	const auto random = QRandomGenerator::global();
	auto boundary = QByteArray("telewhite");
	boundary.append(QByteArray::number(random->generate64(), 16));
	boundary.append(QByteArray::number(random->generate64(), 16));
	auto bearer = QByteArray("Bearer ");
	bearer.append(settings.key.toUtf8());

	auto request = QNetworkRequest(endpoint);
	request.setRawHeader("User-Agent", "Telewhite");
	request.setRawHeader("Accept", "application/json");
	request.setRawHeader("Authorization", bearer);
	request.setRawHeader("Content-Type", TranscribeBodyType(boundary));
	// Static Qt 6.8+ keeps the int overload out of line next to the
	// QDnsLookup code, which needs dnsapi.lib: use the chrono one there.
#if QT_VERSION >= QT_VERSION_CHECK(6, 7, 0)
	request.setTransferTimeout(
		std::chrono::milliseconds(kTranscribeTimeout));
#else // Qt >= 6.7
	request.setTransferTimeout(kTranscribeTimeout);
#endif // Qt >= 6.7
	const auto reply = TranscribeManager()->post(
		request,
		TranscribeBody(file, mime, settings.model, boundary));
	QObject::connect(reply, &QNetworkReply::finished, reply, [=] {
		reply->deleteLater();
		const auto failed = (reply->error() != QNetworkReply::NoError);
		const auto status = reply->attribute(
			QNetworkRequest::HttpStatusCodeAttribute).toInt();
		// An answer cut in the middle is no answer.
		const auto broken = failed && (status >= 200) && (status < 300);
		const auto answer = TranscribeParse(
			broken ? 0 : status,
			reply->readAll(),
			failed ? reply->errorString() : QString());
		done(answer.text, answer.error);
	});
}

// The file of the record when it is here: in the memory or on the disk.
[[nodiscard]] inline QByteArray TranscribeBytes(
		not_null<DocumentData*> document,
		const std::shared_ptr<Data::DocumentMedia> &view) {
	if (view) {
		const auto bytes = view->bytes();
		if (!bytes.isEmpty()) {
			return bytes;
		}
	}
	const auto path = document->filepath(true);
	if (path.isEmpty()) {
		return QByteArray();
	}
	auto file = QFile(path);
	if (file.size() > kTranscribeLargest
		|| !file.open(QIODevice::ReadOnly)) {
		return QByteArray();
	}
	return file.readAll();
}

// Puts the voice or the video message into text by the service of the
// user. "done" is called once, on the main thread; it may be called
// before the function returns when there is nothing to send.
inline void TranscribeItem(
		not_null<HistoryItem*> item,
		TranscribeDone done) {
	const auto media = item->media();
	const auto document = media ? media->document() : nullptr;
	if (!document) {
		done(QString(), u"в сообщении нет записи"_q);
		return;
	}
	const auto mime = document->mimeString();
	const auto send = [=](const QByteArray &bytes) {
		if (bytes.isEmpty()) {
			done(QString(), u"файл записи не загрузился"_q);
		} else if (bytes.size() > kTranscribeLargest) {
			done(QString(), u"запись больше 25 МБ"_q);
		} else {
			TranscribeSend(bytes, mime, done);
		}
	};

	// The view keeps the bytes of the file while it is alive.
	struct Wait {
		std::shared_ptr<Data::DocumentMedia> view;
	};
	const auto wait = std::make_shared<Wait>();
	wait->view = document->createMediaView();
	const auto take = [=] {
		const auto bytes = TranscribeBytes(document, wait->view);
		wait->view = nullptr;
		send(bytes);
	};
	const auto ready = TranscribeBytes(document, wait->view);
	if (!ready.isEmpty()) {
		wait->view = nullptr;
		send(ready);
		return;
	} else if (document->size > Storage::kMaxFileInMemory) {
		wait->view = nullptr;
		done(
			QString(),
			u"запись больше 10 МБ, сначала сохраните её на диск"_q);
		return;
	}
	document->save(Data::FileOrigin(item->fullId()), QString());
	if (!document->loading()) {
		take();
		return;
	}
	// A finished load is told by the downloader, a failed one by the
	// layout of the message alone.
	rpl::merge(
		document->session().downloaderTaskFinished(),
		document->owner().itemLayoutChanged() | rpl::to_empty
	) | rpl::filter([=] {
		return !document->loading();
	}) | rpl::take(1) | rpl::on_next([=] {
		take();
	}, document->session().lifetime());
}

} // namespace Telewhite
