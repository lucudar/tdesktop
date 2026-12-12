/*
This file is part of Telewhite, a fork of Telegram Desktop.

For license and copyright information please follow this link:
https://github.com/telegramdesktop/tdesktop/blob/master/LEGAL
*/
#pragma once

#include <QtCore/QByteArray>
#include <QtCore/QJsonDocument>
#include <QtCore/QJsonObject>
#include <QtCore/QJsonParseError>
#include <QtCore/QJsonValue>
#include <QtCore/QString>
#include <QtCore/QUrl>

// Batch 74: a voice message is put into text by a service of the user.
// Telegram does it itself for Premium only: without it the server
// gives two messages a week, and nothing on this side can change that.
// So Telewhite can send the record to any service that speaks the API
// of OpenAI: POST <address>/audio/transcriptions, the file in a form,
// the text in the answer. The address and the model are those of Groq
// until the user types his own, so one key is enough to start.
//
// This file is the part that needs Qt alone and is tested apart from
// the application: the settings, the address, the body of the request
// and the reading of the answer.

namespace Telewhite {

inline constexpr auto kTranscribeUrl = "https://api.groq.com/openai/v1";
inline constexpr auto kTranscribeModel = "whisper-large-v3-turbo";
inline constexpr auto kTranscribePath = "/audio/transcriptions";

// The services take 25 MB at most, a larger record is not sent at all.
inline constexpr auto kTranscribeLargest = qint64(25) * 1024 * 1024;

// The longest silence of the service, in milliseconds.
inline constexpr auto kTranscribeTimeout = 120 * 1000;

struct TranscribeSettings {
	QString url;
	QString key;
	QString model;
};

struct TranscribeAnswer {
	QString text;
	QString error;
};

[[nodiscard]] inline QString TranscribeOneLine(QString value) {
	value.remove(QChar('\r'));
	value.remove(QChar('\n'));
	return value.trimmed();
}

// What the user has typed, cleaned: no spaces around, no "Bearer"
// before the key, the address and the model of Groq in place of the
// empty lines.
[[nodiscard]] inline TranscribeSettings TranscribeNormalized(
		TranscribeSettings settings) {
	settings.url = TranscribeOneLine(settings.url);
	settings.key = TranscribeOneLine(settings.key);
	settings.model = TranscribeOneLine(settings.model);
	if (settings.key.startsWith(u"Bearer "_q, Qt::CaseInsensitive)) {
		settings.key = settings.key.mid(7).trimmed();
	}
	if (settings.url.isEmpty()) {
		settings.url = QString::fromLatin1(kTranscribeUrl);
	}
	if (settings.model.isEmpty()) {
		settings.model = QString::fromLatin1(kTranscribeModel);
	}
	return settings;
}

// Where the request goes. The line is the base address as the services
// give it, "https://host/v1": the path of the method is added to it.
// A host alone gets "/v1" as well, a full address of the method stays
// as it is, an address of the chat method is cut back to its base.
// The result is invalid when no address can be made of the line.
[[nodiscard]] inline QUrl TranscribeEndpoint(const QString &line) {
	auto text = TranscribeOneLine(line);
	if (text.isEmpty()) {
		return QUrl();
	} else if (!text.contains(u"://"_q)) {
		text = QString(u"https://"_q + text);
	}
	auto url = QUrl(text, QUrl::StrictMode);
	const auto scheme = url.scheme().toLower();
	if (!url.isValid()
		|| url.host().isEmpty()
		|| (scheme != u"https"_q && scheme != u"http"_q)) {
		return QUrl();
	}
	const auto method = QString::fromLatin1(kTranscribePath);
	const auto chat = u"/chat/completions"_q;
	auto path = url.path();
	while (path.endsWith(QChar('/'))) {
		path.chop(1);
	}
	if (path.endsWith(chat)) {
		path.chop(chat.size());
	}
	if (path.isEmpty()) {
		path = QString(u"/v1"_q + method);
	} else if (!path.endsWith(method)) {
		path = QString(path + method);
	}
	url.setPath(path);
	return url;
}

// The service by its name in the address, for the row of the settings.
[[nodiscard]] inline QString TranscribeHost(const QString &line) {
	return TranscribeEndpoint(line).host();
}

// The type of the file for the form. The type of a record comes from
// the one who has sent it, so nothing but a plain type gets through.
[[nodiscard]] inline QByteArray TranscribeFileType(const QString &mime) {
	const auto type = mime.trimmed().toLower().toLatin1();
	auto slashes = 0;
	for (const auto ch : type) {
		const auto plain = (ch >= 'a' && ch <= 'z')
			|| (ch >= '0' && ch <= '9')
			|| (ch == '.')
			|| (ch == '+')
			|| (ch == '-');
		if (ch == '/') {
			++slashes;
		} else if (!plain) {
			return QByteArray("audio/ogg");
		}
	}
	const auto fine = (slashes == 1)
		&& !type.startsWith('/')
		&& !type.endsWith('/')
		&& (type.size() <= 64);
	return fine ? type : QByteArray("audio/ogg");
}

// The name of the file for the form: the services tell the format by
// the extension. A voice message is Opus in Ogg, a video message is
// MPEG-4, both are taken as they are.
[[nodiscard]] inline QByteArray TranscribeFileName(const QString &mime) {
	const auto type = TranscribeFileType(mime);
	const auto extension = (type == "video/mp4")
		? "mp4"
		: (type == "audio/mp4"
			|| type == "audio/m4a"
			|| type == "audio/x-m4a")
		? "m4a"
		: (type == "audio/mpeg" || type == "audio/mp3")
		? "mp3"
		: (type == "audio/wav"
			|| type == "audio/x-wav"
			|| type == "audio/wave")
		? "wav"
		: (type == "audio/webm" || type == "video/webm")
		? "webm"
		: (type == "audio/flac" || type == "audio/x-flac")
		? "flac"
		: "ogg";
	auto result = QByteArray("voice.");
	result.append(extension);
	return result;
}

// The form with the model and the file, multipart/form-data. The line
// between the parts must not be met in the file.
[[nodiscard]] inline QByteArray TranscribeBody(
		const QByteArray &file,
		const QString &mime,
		const QString &model,
		const QByteArray &boundary) {
	auto result = QByteArray();
	result.reserve(file.size() + 1024);
	const auto field = [&](const char *name, const QByteArray &value) {
		result.append("--");
		result.append(boundary);
		result.append("\r\nContent-Disposition: form-data; name=\"");
		result.append(name);
		result.append("\"\r\n\r\n");
		result.append(value);
		result.append("\r\n");
	};
	auto name = TranscribeOneLine(model);
	name.remove(QChar('"'));
	field("model", name.toUtf8());
	field("response_format", QByteArray("json"));
	result.append("--");
	result.append(boundary);
	result.append("\r\nContent-Disposition: form-data; name=\"file\"; ");
	result.append("filename=\"");
	result.append(TranscribeFileName(mime));
	result.append("\"\r\nContent-Type: ");
	result.append(TranscribeFileType(mime));
	result.append("\r\n\r\n");
	result.append(file);
	result.append("\r\n--");
	result.append(boundary);
	result.append("--\r\n");
	return result;
}

[[nodiscard]] inline QByteArray TranscribeBodyType(
		const QByteArray &boundary) {
	auto result = QByteArray("multipart/form-data; boundary=");
	result.append(boundary);
	return result;
}

// What the service says about its error, a short line or nothing.
[[nodiscard]] inline QString TranscribeServerWords(const QByteArray &body) {
	auto error = QJsonParseError();
	const auto parsed = QJsonDocument::fromJson(body, &error);
	if (error.error != QJsonParseError::NoError || !parsed.isObject()) {
		return QString();
	}
	const auto root = parsed.object();
	const auto inner = root.value(u"error"_q);
	auto words = inner.isObject()
		? inner.toObject().value(u"message"_q).toString()
		: inner.isString()
		? inner.toString()
		: QString();
	if (words.trimmed().isEmpty()) {
		words = root.value(u"message"_q).toString();
	}
	if (words.trimmed().isEmpty()) {
		words = root.value(u"detail"_q).toString();
	}
	words = words.simplified();
	if (words.size() > 160) {
		words = QString(words.left(157) + u"..."_q);
	}
	return words;
}

// The answer of the service: the text or why there is none, in the
// words for the user. "status" is the code of HTTP, zero when there
// was no answer at all, "network" is the error of the network then.
[[nodiscard]] inline TranscribeAnswer TranscribeParse(
		int status,
		const QByteArray &body,
		const QString &network) {
	auto result = TranscribeAnswer();
	if (status >= 200 && status < 300) {
		auto error = QJsonParseError();
		const auto parsed = QJsonDocument::fromJson(body, &error);
		if (error.error == QJsonParseError::NoError && parsed.isObject()) {
			result.text = parsed.object().value(
				u"text"_q).toString().trimmed();
			if (result.text.isEmpty()) {
				const auto words = TranscribeServerWords(body);
				result.error = words.isEmpty()
					? u"в записи не нашлось слов"_q
					: words;
			}
			return result;
		}
		// Some services answer with the text alone.
		const auto plain = QString::fromUtf8(body).trimmed();
		if (plain.isEmpty()) {
			result.error = u"в записи не нашлось слов"_q;
		} else if (plain.startsWith(QChar('<'))
			|| plain.startsWith(QChar('{'))
			|| plain.startsWith(QChar('['))) {
			result.error = u"сервис ответил не текстом, проверьте адрес API"_q;
		} else {
			result.text = plain;
		}
		return result;
	}
	const auto code = QString::number(status);
	const auto words = TranscribeServerWords(body);
	auto reason = QString();
	if (!status) {
		reason = network.trimmed().isEmpty()
			? u"нет связи с сервисом"_q
			: QString(u"нет связи с сервисом ("_q + network.trimmed() + u")"_q);
		result.error = reason;
		return result;
	} else if (status == 401 || status == 403) {
		reason = QString(u"сервис не принял ключ, код "_q + code);
	} else if (status == 404 || status == 405) {
		reason = QString(
			u"сервис не знает такой адрес или модель, код "_q + code);
	} else if (status == 413) {
		reason = u"запись слишком большая для сервиса"_q;
	} else if (status == 429) {
		reason = u"сервис ограничил запросы, попробуйте позже"_q;
	} else if (status >= 500) {
		reason = QString(u"сервис сейчас не работает, код "_q + code);
	} else {
		reason = QString(u"сервис ответил кодом "_q + code);
	}
	result.error = words.isEmpty()
		? reason
		: QString(reason + u": "_q + words);
	return result;
}

} // namespace Telewhite
