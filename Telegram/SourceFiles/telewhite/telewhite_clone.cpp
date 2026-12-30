/*
This file is part of Telewhite, a fork of Telegram Desktop.

For license and copyright information please follow this link:
https://github.com/telegramdesktop/tdesktop/blob/master/LEGAL
*/
#include "telewhite/telewhite_clone.h"

#include "api/api_peer_photo.h"
#include "apiwrap.h"
#include "base/call_delayed.h"
#include "base/random.h"
#include "base/weak_ptr.h"
#include "core/application.h"
#include "data/data_channel.h"
#include "data/data_file_origin.h"
#include "data/data_peer.h"
#include "data/data_photo.h"
#include "data/data_photo_media.h"
#include "data/data_session.h"
#include "export/export_controller.h"
#include "export/export_manager.h"
#include "export/export_settings.h"
#include "export/output/export_output_abstract.h"
#include "lang/lang_keys.h"
#include "main/main_account.h"
#include "main/main_session.h"
#include "mtproto/mtproto_config.h"
#include "mtproto/sender.h"
#include "ui/boxes/confirm_box.h"
#include "ui/image/image.h"
#include "ui/layers/generic_box.h"
#include "ui/text/format_values.h"
#include "ui/widgets/labels.h"
#include "ui/widgets/menu/menu_add_action_callback.h"
#include "ui/wrap/padding_wrap.h"
#include "ui/painter.h"
#include "window/window_session_controller.h"
#include "styles/style_layers.h"
#include "styles/style_menu_icons.h"

#include <QtCore/QDir>
#include <QtCore/QFile>
#include <QtCore/QFileInfo>
#include <QtCore/QJsonArray>
#include <QtCore/QJsonDocument>
#include <QtCore/QJsonObject>
#include <QtCore/QRegularExpression>
#include <QtCore/QStandardPaths>

namespace Telewhite {
namespace {

constexpr auto kPartSize = 512 * 1024;
constexpr auto kBigFileSize = int64(10 * 1024 * 1024);
constexpr auto kMaxParts = 4000;
constexpr auto kMediaSizeLimit = int64(kPartSize) * kMaxParts;
constexpr auto kParallelParts = 4;
constexpr auto kPartRetries = 3;
constexpr auto kHeadLines = 100;
constexpr auto kTitleLimit = 128;
constexpr auto kAboutLimit = 255;
constexpr auto kPhotoWait = crl::time(15000);
constexpr auto kBarHeight = 4;

// The chat text in the export formats of WhatsApp, the importer of Telegram reads them.
enum class ChatFormat {
	Ios,
	Android,
	AndroidUs,
};

constexpr auto kFormats = std::array{
	ChatFormat::Ios,
	ChatFormat::Android,
	ChatFormat::AndroidUs,
};

struct ImportMedia {
	QString path;
	QString name;
	QString originalName;
	QString kind;
	QString mime;
	QString title;
	QString performer;
	QString emoji;
	int duration = 0;
	int width = 0;
	int height = 0;
	int64 size = 0;
};

struct ImportMessage {
	TimeId date = 0;
	QString from;
	QString text;
	int media = -1;
};

struct PreparedHistory {
	QString error;
	std::vector<ImportMessage> messages;
	std::vector<ImportMedia> media;
	int64 mediaBytes = 0;
	int skipped = 0;
};

enum class ClonePhase {
	Running,
	Finished,
	Failed,
};

struct CloneState {
	ClonePhase phase = ClonePhase::Running;
	QString title;
	QString text;
	float64 progress = -1.;
	PeerData *result = nullptr;
};

class CloneProcess;

// Never destroyed at exit: the process lives with its session, not with the statics.
[[nodiscard]] std::unique_ptr<CloneProcess> &Running() {
	static const auto result = new std::unique_ptr<CloneProcess>();
	return *result;
}

[[nodiscard]] CloneState &CurrentState() {
	static auto result = CloneState();
	return result;
}

[[nodiscard]] rpl::event_stream<> &StateChanges() {
	static const auto result = new rpl::event_stream<>();
	return *result;
}

[[nodiscard]] base::weak_ptr<Window::SessionController> &Owner() {
	static auto result = base::weak_ptr<Window::SessionController>();
	return result;
}

[[nodiscard]] QPointer<Ui::GenericBox> &OpenBox() {
	static auto result = QPointer<Ui::GenericBox>();
	return result;
}

void SetState(
		ClonePhase phase,
		const QString &text,
		float64 progress,
		PeerData *result) {
	auto &state = CurrentState();
	state.phase = phase;
	state.text = text;
	state.progress = progress;
	state.result = result;
	StateChanges().fire({});
	if (phase != ClonePhase::Running && !OpenBox()) {
		if (const auto owner = Owner().get()) {
			owner->showToast(text);
		}
	}
}

void RemoveFolder(const QString &folder) {
	if (!folder.isEmpty()) {
		crl::async([=] {
			QDir(folder).removeRecursively();
		});
	}
}

[[nodiscard]] QString PlainText(const QJsonValue &value) {
	if (value.isString()) {
		return value.toString();
	}
	auto result = QString();
	for (const auto &part : value.toArray()) {
		if (part.isString()) {
			result += part.toString();
		} else if (part.isObject()) {
			result += part.toObject().value(u"text"_q).toString();
		}
	}
	return result;
}

[[nodiscard]] QString SenderName(QString name) {
	name.replace(QChar('\n'), QChar(' '));
	name.replace(QChar('\r'), QChar(' '));
	name.replace(QChar(':'), QChar(0x2236));
	name = name.trimmed();
	return name.isEmpty() ? u"Удалённый аккаунт"_q : name;
}

[[nodiscard]] QString SafeFileName(QString name) {
	static const auto bad = QRegularExpression(u"[<>:\"/\\\\|?*\\x00-\\x1F]"_q);
	name.replace(bad, u"_"_q);
	name = name.trimmed();
	return name.isEmpty() ? u"file"_q : name;
}

[[nodiscard]] QString MediaType(const QString &kind) {
	if (kind == u"photo"_q) {
		return u"PHOTO"_q;
	} else if (kind == u"video_file"_q || kind == u"video_message"_q) {
		return u"VIDEO"_q;
	} else if (kind == u"voice_message"_q || kind == u"audio_file"_q) {
		return u"AUDIO"_q;
	} else if (kind == u"animation"_q) {
		return u"GIF"_q;
	} else if (kind == u"sticker"_q) {
		return u"STICKER"_q;
	}
	return QString();
}

[[nodiscard]] QString ImportName(
		int index,
		const ImportMedia &media,
		TimeId date) {
	const auto number = QString::number(index + 1).rightJustified(
		8,
		QChar('0'));
	const auto type = MediaType(media.kind);
	if (type.isEmpty()) {
		const auto original = media.originalName.isEmpty()
			? QFileInfo(media.path).fileName()
			: media.originalName;
		return number + QChar('-') + SafeFileName(original);
	}
	const auto suffix = QFileInfo(media.path).suffix().toLower();
	const auto stamp = QDateTime::fromSecsSinceEpoch(date).toString(
		u"yyyy-MM-dd-HH-mm-ss"_q);
	return number
		+ QChar('-')
		+ type
		+ QChar('-')
		+ stamp
		+ (suffix.isEmpty() ? QString() : (QChar('.') + suffix));
}

[[nodiscard]] QString MimeFor(const ImportMedia &media) {
	if (!media.mime.isEmpty()) {
		return media.mime;
	}
	const auto suffix = QFileInfo(media.path).suffix().toLower();
	if (suffix == u"jpg"_q || suffix == u"jpeg"_q) {
		return u"image/jpeg"_q;
	} else if (suffix == u"png"_q) {
		return u"image/png"_q;
	} else if (suffix == u"webp"_q) {
		return u"image/webp"_q;
	} else if (suffix == u"tgs"_q) {
		return u"application/x-tgsticker"_q;
	} else if (suffix == u"webm"_q) {
		return u"video/webm"_q;
	} else if (suffix == u"mp4"_q) {
		return u"video/mp4"_q;
	} else if (suffix == u"ogg"_q || suffix == u"oga"_q) {
		return u"audio/ogg"_q;
	} else if (suffix == u"mp3"_q) {
		return u"audio/mpeg"_q;
	}
	return u"application/octet-stream"_q;
}

[[nodiscard]] PreparedHistory ParseHistory(const QString &folder) {
	auto result = PreparedHistory();
	auto file = QFile(QDir(folder).filePath(u"result.json"_q));
	if (!file.open(QIODevice::ReadOnly)) {
		result.error = u"Не удалось открыть выгруженную историю."_q;
		return result;
	}
	auto error = QJsonParseError();
	const auto document = QJsonDocument::fromJson(file.readAll(), &error);
	file.close();
	if (error.error != QJsonParseError::NoError || !document.isObject()) {
		result.error = u"Не удалось прочитать выгруженную историю."_q;
		return result;
	}
	const auto root = QDir(folder);
	const auto messages = document.object().value(u"messages"_q).toArray();
	for (const auto &entry : messages) {
		const auto message = entry.toObject();
		if (message.value(u"type"_q).toString() != u"message"_q) {
			continue;
		}
		auto parsed = ImportMessage();
		const auto unixtime = message.value(u"date_unixtime"_q);
		parsed.date = TimeId(unixtime.isString()
			? unixtime.toString().toLongLong()
			: unixtime.toVariant().toLongLong());
		if (!parsed.date) {
			parsed.date = TimeId(QDateTime::fromString(
				message.value(u"date"_q).toString(),
				Qt::ISODate).toSecsSinceEpoch());
		}
		const auto from = message.value(u"from"_q).toString();
		parsed.from = SenderName(from.isEmpty()
			? message.value(u"author"_q).toString()
			: from);

		auto lines = QStringList();
		auto text = PlainText(message.value(u"text"_q));
		const auto forwarded = message.value(u"forwarded_from"_q).toString();
		if (!forwarded.isEmpty()) {
			lines.push_back(u"↪ Переслано от "_q + forwarded);
		}

		const auto photo = message.value(u"photo"_q).toString();
		const auto relative = !photo.isEmpty()
			? photo
			: message.value(u"file"_q).toString();
		if (!relative.isEmpty()) {
			auto media = ImportMedia();
			media.kind = !photo.isEmpty()
				? u"photo"_q
				: message.value(u"media_type"_q).toString();
			if (media.kind.isEmpty()) {
				media.kind = u"file"_q;
			}
			media.originalName = message.value(u"file_name"_q).toString();
			media.mime = message.value(u"mime_type"_q).toString();
			media.title = message.value(u"title"_q).toString();
			media.performer = message.value(u"performer"_q).toString();
			media.emoji = message.value(u"sticker_emoji"_q).toString();
			media.duration = message.value(u"duration_seconds"_q).toInt();
			media.width = message.value(u"width"_q).toInt();
			media.height = message.value(u"height"_q).toInt();
			const auto info = QFileInfo(root.filePath(relative));
			if (!relative.startsWith(QChar('('))
				&& info.isFile()
				&& info.size() > 0
				&& info.size() <= kMediaSizeLimit) {
				media.path = info.absoluteFilePath();
				media.size = info.size();
				media.name = ImportName(
					int(result.media.size()),
					media,
					parsed.date);
				parsed.media = int(result.media.size());
				result.mediaBytes += media.size;
				result.media.push_back(std::move(media));
			} else {
				++result.skipped;
				if (media.kind == u"sticker"_q && !media.emoji.isEmpty()) {
					if (text.isEmpty()) {
						text = media.emoji;
					}
				} else {
					lines.push_back(u"[файл не перенесён: "_q
						+ (media.originalName.isEmpty()
							? media.kind
							: media.originalName)
						+ u"]"_q);
				}
			}
		}

		const auto poll = message.value(u"poll"_q).toObject();
		if (!poll.isEmpty()) {
			lines.push_back(u"📊 "_q + PlainText(poll.value(u"question"_q)));
			for (const auto &answer : poll.value(u"answers"_q).toArray()) {
				lines.push_back(u"• "_q
					+ PlainText(answer.toObject().value(u"text"_q)));
			}
		}
		const auto contact = message.value(
			u"contact_information"_q).toObject();
		if (!contact.isEmpty()) {
			const auto name = (contact.value(u"first_name"_q).toString()
				+ QChar(' ')
				+ contact.value(u"last_name"_q).toString()).trimmed();
			lines.push_back(u"👤 "_q
				+ name
				+ u", "_q
				+ contact.value(u"phone_number"_q).toString());
		}
		const auto place = QStringList{
			message.value(u"place_name"_q).toString(),
			message.value(u"address"_q).toString(),
		}.filter(QRegularExpression(u"\\S"_q)).join(u", "_q);
		if (!place.isEmpty()) {
			lines.push_back(u"📍 "_q + place);
		}
		const auto location = message.value(
			u"location_information"_q).toObject();
		if (!location.isEmpty()) {
			lines.push_back(u"📍 "_q
				+ QString::number(
					location.value(u"latitude"_q).toDouble(),
					'f',
					6)
				+ u", "_q
				+ QString::number(
					location.value(u"longitude"_q).toDouble(),
					'f',
					6));
		}
		if (!text.isEmpty()) {
			lines.push_back(text);
		}
		parsed.text = lines.join(QChar('\n'));
		if (parsed.text.isEmpty() && parsed.media < 0) {
			continue;
		}
		result.messages.push_back(std::move(parsed));
	}
	if (result.messages.empty()) {
		result.error = u"В истории нет сообщений, которые можно перенести."_q;
	}
	return result;
}

[[nodiscard]] QString Header(
		const ImportMessage &message,
		ChatFormat format) {
	const auto date = QDateTime::fromSecsSinceEpoch(message.date);
	switch (format) {
	case ChatFormat::Ios:
		return QChar('[')
			+ date.toString(u"dd.MM.yyyy, HH:mm:ss"_q)
			+ u"] "_q
			+ message.from
			+ u": "_q;
	case ChatFormat::Android:
		return date.toString(u"dd.MM.yyyy, HH:mm"_q)
			+ u" - "_q
			+ message.from
			+ u": "_q;
	case ChatFormat::AndroidUs:
		return date.toString(u"M/d/yy, HH:mm"_q)
			+ u" - "_q
			+ message.from
			+ u": "_q;
	}
	Unexpected("Format in Telewhite::Header.");
}

[[nodiscard]] QString Attachment(const QString &name, ChatFormat format) {
	return (format == ChatFormat::Ios)
		? (QChar(0x200E) + u"<attached: "_q + name + QChar('>'))
		: (name + u" (file attached)"_q);
}

[[nodiscard]] QByteArray ChatText(
		const PreparedHistory &history,
		ChatFormat format) {
	const auto header = QRegularExpression(
		u"^\\s*\\[?\\d{1,4}[./]\\d{1,2}[./]\\d{2,4}"_q);
	auto result = QString();
	for (const auto &message : history.messages) {
		auto lines = message.text.isEmpty()
			? QStringList()
			: message.text.split(QChar('\n'));
		for (auto &line : lines) {
			line.remove(QChar('\r'));
			if (header.match(line).hasMatch()) {
				line = QChar(0x2060) + line;
			}
		}
		if (message.media >= 0) {
			lines.push_front(Attachment(
				history.media[message.media].name,
				format));
		}
		if (lines.isEmpty()) {
			continue;
		}
		result += Header(message, format)
			+ lines.join(QChar('\n'))
			+ QChar('\n');
	}
	return result.toUtf8();
}

[[nodiscard]] QString ChatHead(const QByteArray &text) {
	auto end = qsizetype(0);
	for (auto i = 0; i != kHeadLines; ++i) {
		const auto next = text.indexOf('\n', end);
		if (next < 0) {
			end = text.size();
			break;
		}
		end = next + 1;
	}
	return QString::fromUtf8(text.left(end));
}

[[nodiscard]] MTPInputMedia PrepareMedia(
		const ImportMedia &media,
		const MTPInputFile &file) {
	if (media.kind == u"photo"_q) {
		return MTP_inputMediaUploadedPhoto(
			MTP_flags(0),
			file,
			MTP_vector<MTPInputDocument>(QVector<MTPInputDocument>()),
			MTPint(),
			MTPInputDocument());
	}
	using VideoFlag = MTPDdocumentAttributeVideo::Flag;
	using AudioFlag = MTPDdocumentAttributeAudio::Flag;
	auto attributes = QVector<MTPDocumentAttribute>();
	attributes.push_back(MTP_documentAttributeFilename(MTP_string(
		media.originalName.isEmpty() ? media.name : media.originalName)));
	const auto video = (media.kind == u"video_file"_q)
		|| (media.kind == u"video_message"_q)
		|| (media.kind == u"animation"_q);
	if (video) {
		const auto flags = VideoFlag::f_supports_streaming
			| ((media.kind == u"video_message"_q)
				? VideoFlag::f_round_message
				: VideoFlag());
		attributes.push_back(MTP_documentAttributeVideo(
			MTP_flags(flags),
			MTP_double(media.duration),
			MTP_int(media.width),
			MTP_int(media.height),
			MTPint(), // preload_prefix_size
			MTP_double(0.), // video_start_ts
			MTPstring(), // video_codec
			MTPVideoMessageDisplayMetadata())); // display_metadata
		if (media.kind == u"animation"_q) {
			attributes.push_back(MTP_documentAttributeAnimated());
		}
	} else if (media.kind == u"voice_message"_q) {
		attributes.push_back(MTP_documentAttributeAudio(
			MTP_flags(AudioFlag::f_voice),
			MTP_int(media.duration),
			MTPstring(),
			MTPstring(),
			MTPbytes()));
	} else if (media.kind == u"audio_file"_q) {
		const auto flags = AudioFlag()
			| (media.title.isEmpty() ? AudioFlag() : AudioFlag::f_title)
			| (media.performer.isEmpty()
				? AudioFlag()
				: AudioFlag::f_performer);
		attributes.push_back(MTP_documentAttributeAudio(
			MTP_flags(flags),
			MTP_int(media.duration),
			MTP_string(media.title),
			MTP_string(media.performer),
			MTPbytes()));
	} else if (media.kind == u"sticker"_q) {
		attributes.push_back(MTP_documentAttributeSticker(
			MTP_flags(0),
			MTP_string(media.emoji),
			MTP_inputStickerSetEmpty(),
			MTPMaskCoords()));
	}
	return MTP_inputMediaUploadedDocument(
		MTP_flags(0),
		file,
		MTPInputFile(),
		MTP_string(MimeFor(media)),
		MTP_vector<MTPDocumentAttribute>(std::move(attributes)),
		MTP_vector<MTPInputDocument>(),
		MTPInputPhoto(),
		MTP_int(0),
		MTP_int(0));
}

[[nodiscard]] QString ApiErrorText(const MTP::Error &error) {
	const auto &type = error.type();
	if (type == u"IMPORT_FORMAT_UNRECOGNIZED"_q) {
		return u"Telegram не принял историю для импорта."_q;
	} else if (type == u"CHANNELS_TOO_MUCH"_q) {
		return u"Вы состоите в слишком многих группах и каналах, "
			"новую создать нельзя."_q;
	} else if (type.startsWith(u"FLOOD_WAIT_"_q)) {
		return u"Telegram просит подождать, попробуйте позже."_q;
	}
	return u"Ошибка Telegram: "_q + type;
}

[[nodiscard]] QString ExportErrorText(const MTP::Error &error) {
	const auto &type = error.type();
	const auto delay = u"TAKEOUT_INIT_DELAY_"_q;
	if (type.startsWith(delay)) {
		const auto seconds = std::max(type.mid(delay.size()).toInt(), 1);
		const auto hours = seconds / 3600;
		const auto hoursText = (hours <= 0)
			? tr::lng_export_delay_less_than_hour(tr::now)
			: tr::lng_hours(tr::now, lt_count, hours);
		return tr::lng_export_delay(
			tr::now,
			lt_hours,
			hoursText,
			lt_date,
			langDateTimeFull(QDateTime::currentDateTime().addSecs(seconds)));
	} else if (type == u"TAKEOUT_INVALID"_q) {
		return tr::lng_export_invalid(tr::now);
	}
	return ApiErrorText(error);
}

// Parts of 512 KB, four of them at a time, a part that failed is sent again.
class FileUploader final : public base::has_weak_ptr {
public:
	FileUploader(
		not_null<Main::Session*> session,
		QString name,
		QByteArray data,
		QString path,
		int64 size,
		Fn<void(int64)> progress,
		Fn<void(MTPInputFile)> done,
		Fn<void(QString)> fail);

	void start();

private:
	[[nodiscard]] QByteArray readPart(int index);
	void sendNext();
	void sendPart(int index, int attempt);
	void partDone(int64 bytes);
	void partFailed(int index, int attempt, const MTP::Error &error);
	void finish();
	void failed(const QString &text);

	MTP::Sender _api;
	const QString _name;
	const QByteArray _data;
	QFile _file;
	const int64 _size = 0;
	const uint64 _id = 0;
	const int _parts = 0;
	const bool _big = false;
	Fn<void(int64)> _progress;
	Fn<void(MTPInputFile)> _done;
	Fn<void(QString)> _fail;
	int _next = 0;
	int _sending = 0;
	int _sent = 0;
	int64 _loaded = 0;
	bool _stopped = false;

};

FileUploader::FileUploader(
	not_null<Main::Session*> session,
	QString name,
	QByteArray data,
	QString path,
	int64 size,
	Fn<void(int64)> progress,
	Fn<void(MTPInputFile)> done,
	Fn<void(QString)> fail)
: _api(&session->mtp())
, _name(std::move(name))
, _data(std::move(data))
, _file(path)
, _size(size)
, _id(base::RandomValue<uint64>())
, _parts(int((size + kPartSize - 1) / kPartSize))
, _big(size > kBigFileSize)
, _progress(std::move(progress))
, _done(std::move(done))
, _fail(std::move(fail)) {
}

void FileUploader::start() {
	if (_parts <= 0 || _parts > kMaxParts) {
		failed(u"Файл нельзя загрузить: "_q + _name);
		return;
	} else if (_data.isEmpty() && !_file.open(QIODevice::ReadOnly)) {
		failed(u"Не удалось открыть файл: "_q + _file.fileName());
		return;
	}
	sendNext();
}

QByteArray FileUploader::readPart(int index) {
	const auto offset = int64(index) * kPartSize;
	if (!_data.isEmpty()) {
		return _data.mid(offset, kPartSize);
	} else if (!_file.seek(offset)) {
		return QByteArray();
	}
	return _file.read(kPartSize);
}

void FileUploader::sendNext() {
	while (!_stopped && _sending < kParallelParts && _next < _parts) {
		sendPart(_next++, 0);
	}
}

void FileUploader::sendPart(int index, int attempt) {
	const auto bytes = readPart(index);
	const auto expected = std::min(
		int64(kPartSize),
		_size - int64(index) * kPartSize);
	if (int64(bytes.size()) != expected) {
		failed(u"Не удалось прочитать файл: "_q + _name);
		return;
	}
	++_sending;
	const auto size = int64(bytes.size());
	const auto done = [=] {
		partDone(size);
	};
	const auto fail = [=](const MTP::Error &error) {
		partFailed(index, attempt, error);
	};
	if (_big) {
		_api.request(MTPupload_SaveBigFilePart(
			MTP_long(_id),
			MTP_int(index),
			MTP_int(_parts),
			MTP_bytes(bytes)
		)).done(done).fail(fail).send();
	} else {
		_api.request(MTPupload_SaveFilePart(
			MTP_long(_id),
			MTP_int(index),
			MTP_bytes(bytes)
		)).done(done).fail(fail).send();
	}
}

void FileUploader::partDone(int64 bytes) {
	--_sending;
	if (_stopped) {
		return;
	}
	++_sent;
	_loaded += bytes;
	if (_progress) {
		_progress(_loaded);
	}
	if (_sent == _parts) {
		finish();
	} else {
		sendNext();
	}
}

void FileUploader::partFailed(
		int index,
		int attempt,
		const MTP::Error &error) {
	--_sending;
	if (_stopped) {
		return;
	} else if (attempt + 1 < kPartRetries) {
		sendPart(index, attempt + 1);
	} else {
		failed(ApiErrorText(error));
	}
}

void FileUploader::finish() {
	_stopped = true;
	const auto file = _big
		? MTP_inputFileBig(MTP_long(_id), MTP_int(_parts), MTP_string(_name))
		: MTP_inputFile(
			MTP_long(_id),
			MTP_int(_parts),
			MTP_string(_name),
			MTP_string(QString()));
	crl::on_main(this, [=] {
		const auto done = _done;
		done(file);
	});
}

void FileUploader::failed(const QString &text) {
	if (_stopped) {
		return;
	}
	_stopped = true;
	crl::on_main(this, [=] {
		const auto fail = _fail;
		fail(text);
	});
}

void StopClone();

// The history is exported by the export of Telegram Desktop, turned into the chat text and imported into a new group.
class CloneProcess final : public base::has_weak_ptr {
public:
	CloneProcess(not_null<Main::Session*> session, not_null<PeerData*> peer);
	~CloneProcess();

	void start();
	[[nodiscard]] bool running() const;

private:
	void exportState(const Export::State &state);
	void prepare(const QString &path);
	void prepared(
		std::shared_ptr<PreparedHistory> history,
		std::shared_ptr<std::vector<QByteArray>> texts);
	void checkFormat(int index);
	void createGroup();
	void loadPhoto();
	void uploadPhoto(QImage image);
	void initImport();
	void requestInit(const MTPInputFile &file);
	void uploadMedia(int index);
	void startImport();
	void update(const QString &text, float64 progress = -1.);
	void finish();
	void fail(const QString &text);

	const not_null<Main::Session*> _session;
	const not_null<PeerData*> _peer;
	MTP::Sender _api;
	QString _folder;
	std::unique_ptr<Export::Controller> _export;
	std::shared_ptr<PreparedHistory> _history;
	std::vector<QByteArray> _texts;
	int _format = 0;
	ChannelData *_channel = nullptr;
	uint64 _importId = 0;
	int64 _uploadedBytes = 0;
	std::unique_ptr<FileUploader> _uploader;
	std::shared_ptr<Data::PhotoMedia> _photo;
	rpl::lifetime _photoLifetime;
	bool _photoDone = false;
	bool _stopped = false;
	rpl::lifetime _lifetime;

};

CloneProcess::CloneProcess(
	not_null<Main::Session*> session,
	not_null<PeerData*> peer)
: _session(session)
, _peer(peer)
, _api(&session->mtp()) {
	session->account().sessionChanges(
	) | rpl::filter([=](Main::Session *value) {
		return (value != session);
	}) | rpl::on_next([] {
		StopClone();
	}, _lifetime);
}

CloneProcess::~CloneProcess() {
	_stopped = true;
	_photoLifetime.destroy();
	_uploader = nullptr;
	_export = nullptr;
	RemoveFolder(base::take(_folder));
}

bool CloneProcess::running() const {
	return !_stopped;
}

void CloneProcess::start() {
	const auto temp = QStandardPaths::writableLocation(
		QStandardPaths::TempLocation);
	_folder = QDir(temp).filePath(u"telewhite-clone-"_q
		+ QString::number(base::RandomValue<uint32>()));
	if (!QDir().mkpath(_folder)) {
		fail(u"Не удалось создать временную папку."_q);
		return;
	}
	update(u"Готовлю выгрузку истории…"_q);

	_export = std::make_unique<Export::Controller>(
		&_session->mtp(),
		_peer->input());
	_export->state(
	) | rpl::on_next([=](const Export::State &state) {
		exportState(state);
	}, _export->lifetime());

	auto settings = Export::Settings();
	settings.path = _folder;
	settings.forceSubPath = false;
	settings.format = Export::Output::Format::Json;
	settings.types = settings.fullChats = Export::Settings::Type::AnyChatsMask;
	settings.media.types = Export::MediaSettings::Type::AllMask;
	settings.media.sizeLimit = kMediaSizeLimit;
	settings.singlePeer = _peer->input();

	auto environment = Export::Environment();
	const auto &config = _session->serverConfig();
	environment.internalLinksDomain = config.internalLinksDomain;
	environment.aboutTelegram = tr::lng_export_about_telegram(
		tr::now).toUtf8();
	environment.aboutContacts = tr::lng_export_about_contacts(
		tr::now).toUtf8();
	environment.aboutFrequent = tr::lng_export_about_frequent(
		tr::now).toUtf8();
	environment.aboutSessions = tr::lng_export_about_sessions(
		tr::now).toUtf8();
	environment.aboutWebSessions = tr::lng_export_about_web_sessions(
		tr::now).toUtf8();
	environment.aboutChats = tr::lng_export_about_chats(tr::now).toUtf8();
	environment.aboutLeftChats = tr::lng_export_about_left_chats(
		tr::now).toUtf8();
	_export->startExport(settings, environment);
}

void CloneProcess::exportState(const Export::State &state) {
	if (_stopped) {
		return;
	}
	v::match(state, [&](const Export::ProcessingState &data) {
		auto text = u"Скачиваю историю"_q;
		auto progress = -1.;
		if (data.itemCount > 0) {
			text += u": "_q
				+ QString::number(data.itemIndex)
				+ u" из "_q
				+ QString::number(data.itemCount);
			progress = std::clamp(
				data.itemIndex / float64(data.itemCount),
				0.,
				1.);
		}
		if (data.bytesCount > 0) {
			text += u"\nФайл: "_q
				+ Ui::FormatSizeText(data.bytesLoaded)
				+ u" из "_q
				+ Ui::FormatSizeText(data.bytesCount);
		}
		update(text, progress);
	}, [&](const Export::ApiErrorState &data) {
		fail(ExportErrorText(data.data));
	}, [&](const Export::OutputErrorState &data) {
		fail(u"Не удалось записать файл на диск: "_q + data.path);
	}, [&](const Export::CancelledState &) {
		fail(u"Выгрузка истории остановлена."_q);
	}, [&](const Export::FinishedState &data) {
		prepare(data.path);
	}, [](const auto &) {
	});
}

void CloneProcess::prepare(const QString &path) {
	update(u"Готовлю историю к переносу…"_q);
	crl::on_main(this, [=] {
		_export = nullptr;
	});
	const auto weak = base::make_weak(this);
	crl::async([=] {
		const auto history = std::make_shared<PreparedHistory>(
			ParseHistory(path));
		const auto texts = std::make_shared<std::vector<QByteArray>>();
		if (history->error.isEmpty()) {
			for (const auto format : kFormats) {
				texts->push_back(ChatText(*history, format));
			}
		}
		crl::on_main(weak, [=] {
			prepared(history, texts);
		});
	});
}

void CloneProcess::prepared(
		std::shared_ptr<PreparedHistory> history,
		std::shared_ptr<std::vector<QByteArray>> texts) {
	if (_stopped) {
		return;
	} else if (!history->error.isEmpty()) {
		fail(history->error);
		return;
	}
	_history = std::move(history);
	_texts = std::move(*texts);
	checkFormat(0);
}

void CloneProcess::checkFormat(int index) {
	update(u"Проверяю историю…"_q);
	_api.request(MTPmessages_CheckHistoryImport(
		MTP_string(ChatHead(_texts[index]))
	)).done([=] {
		_format = index;
		createGroup();
	}).fail([=](const MTP::Error &error) {
		if (index + 1 < int(_texts.size()) && error.code() == 400) {
			checkFormat(index + 1);
		} else {
			fail(ApiErrorText(error));
		}
	}).send();
}

void CloneProcess::createGroup() {
	update(u"Создаю группу…"_q);
	using Flag = MTPchannels_CreateChannel::Flag;
	const auto flags = Flag() | Flag::f_megagroup | Flag::f_for_import;
	_api.request(MTPchannels_CreateChannel(
		MTP_flags(flags),
		MTP_string(_peer->name().left(kTitleLimit)),
		MTP_string(_peer->about().left(kAboutLimit)),
		MTPInputGeoPoint(), // geo_point
		MTPstring(), // address
		MTPint() // ttl_period
	)).done([=](const MTPUpdates &result) {
		_session->api().applyUpdates(result);
		const auto chats = [&]() -> const QVector<MTPChat>* {
			switch (result.type()) {
			case mtpc_updates:
				return &result.c_updates().vchats().v;
			case mtpc_updatesCombined:
				return &result.c_updatesCombined().vchats().v;
			}
			return nullptr;
		}();
		if (!chats
			|| chats->empty()
			|| chats->front().type() != mtpc_channel) {
			fail(u"Telegram не вернул новую группу."_q);
			return;
		}
		_channel = _session->data().channel(
			chats->front().c_channel().vid());
		_session->api().requestFullPeer(_channel);
		loadPhoto();
		initImport();
	}).fail([=](const MTP::Error &error) {
		fail(ApiErrorText(error));
	}).send();
}

void CloneProcess::loadPhoto() {
	const auto id = _peer->userpicPhotoId();
	if (_peer->userpicPhotoUnknown() || !id) {
		return;
	}
	_photo = _session->data().photo(id)->createMediaView();
	_photo->wanted(
		Data::PhotoSize::Large,
		Data::FileOriginPeerPhoto(_peer->id));
	const auto check = [=] {
		if (const auto image = _photo->image(Data::PhotoSize::Large)) {
			_photoLifetime.destroy();
			uploadPhoto(image->original());
		}
	};
	_session->downloaderTaskFinished(
	) | rpl::on_next(check, _photoLifetime);
	base::call_delayed(kPhotoWait, this, [=] {
		_photoLifetime.destroy();
	});
	check();
}

void CloneProcess::uploadPhoto(QImage image) {
	if (_photoDone || !_channel || image.isNull()) {
		return;
	}
	_photoDone = true;
	_session->api().peerPhoto().upload(_channel, { std::move(image) });
}

void CloneProcess::initImport() {
	const auto text = _texts[_format];
	const auto total = int64(text.size());
	const auto name = (kFormats[_format] == ChatFormat::Ios)
		? u"_chat.txt"_q
		: (u"WhatsApp Chat with "_q + SafeFileName(_peer->name()) + u".txt"_q);
	const auto status = [=](int64 loaded) {
		update(
			u"Загружаю историю: "_q
				+ Ui::FormatSizeText(loaded)
				+ u" из "_q
				+ Ui::FormatSizeText(total),
			loaded / float64(total));
	};
	status(0);
	_uploader = std::make_unique<FileUploader>(
		_session,
		name,
		text,
		QString(),
		total,
		status,
		[=](const MTPInputFile &file) { requestInit(file); },
		[=](const QString &error) { fail(error); });
	_uploader->start();
}

void CloneProcess::requestInit(const MTPInputFile &file) {
	update(u"Начинаю импорт…"_q);
	_api.request(MTPmessages_InitHistoryImport(
		_channel->input(),
		file,
		MTP_int(int(_history->media.size()))
	)).done([=](const MTPmessages_HistoryImport &result) {
		_importId = result.match([](const MTPDmessages_historyImport &data) {
			return uint64(data.vid().v);
		});
		uploadMedia(0);
	}).fail([=](const MTP::Error &error) {
		fail(ApiErrorText(error));
	}).send();
}

void CloneProcess::uploadMedia(int index) {
	_uploader = nullptr;
	const auto count = int(_history->media.size());
	if (index >= count) {
		startImport();
		return;
	}
	const auto media = _history->media[index];
	const auto total = _history->mediaBytes;
	const auto status = [=](int64 loaded) {
		const auto done = _uploadedBytes + loaded;
		update(
			u"Загружаю файлы: "_q
				+ QString::number(index + 1)
				+ u" из "_q
				+ QString::number(count)
				+ u"\n"_q
				+ Ui::FormatSizeText(done)
				+ u" из "_q
				+ Ui::FormatSizeText(total),
			total ? std::clamp(done / float64(total), 0., 1.) : -1.);
	};
	status(0);
	_uploader = std::make_unique<FileUploader>(
		_session,
		media.name,
		QByteArray(),
		media.path,
		media.size,
		status,
		[=](const MTPInputFile &file) {
			_api.request(MTPmessages_UploadImportedMedia(
				_channel->input(),
				MTP_long(_importId),
				MTP_string(media.name),
				PrepareMedia(media, file)
			)).done([=] {
				_uploadedBytes += media.size;
				uploadMedia(index + 1);
			}).fail([=](const MTP::Error &error) {
				fail(ApiErrorText(error));
			}).send();
		},
		[=](const QString &error) { fail(error); });
	_uploader->start();
}

void CloneProcess::startImport() {
	update(u"Запускаю импорт…"_q, 1.);
	_api.request(MTPmessages_StartHistoryImport(
		_channel->input(),
		MTP_long(_importId)
	)).done([=] {
		finish();
	}).fail([=](const MTP::Error &error) {
		fail(ApiErrorText(error));
	}).send();
}

void CloneProcess::update(const QString &text, float64 progress) {
	if (!_stopped) {
		SetState(ClonePhase::Running, text, progress, nullptr);
	}
}

void CloneProcess::finish() {
	if (_stopped) {
		return;
	}
	_stopped = true;
	auto text = u"Готово. Telegram переносит историю в «"_q
		+ _channel->name()
		+ u"», это может занять несколько минут."_q;
	if (_history->skipped > 0) {
		text += u"\n\nНе перенесено файлов: "_q
			+ QString::number(_history->skipped)
			+ u" (недоступны или больше 2 ГБ)."_q;
	}
	SetState(ClonePhase::Finished, text, 1., _channel);
	_texts.clear();
	RemoveFolder(base::take(_folder));
}

void CloneProcess::fail(const QString &text) {
	if (_stopped) {
		return;
	}
	_stopped = true;
	auto full = text;
	if (_channel) {
		full += u"\n\nГруппа «"_q
			+ _channel->name()
			+ u"» уже создана, её можно удалить."_q;
	}
	SetState(ClonePhase::Failed, full, -1., _channel);
	crl::on_main(this, [=] {
		_photoLifetime.destroy();
		_uploader = nullptr;
		_export = nullptr;
		RemoveFolder(base::take(_folder));
	});
}

void StopClone() {
	auto process = base::take(Running());
	if (!process) {
		return;
	}
	const auto running = process->running();
	process = nullptr;
	if (running) {
		SetState(
			ClonePhase::Failed,
			u"Клонирование остановлено."_q,
			-1.,
			nullptr);
	}
}

void CloneProgressBox(
		not_null<Ui::GenericBox*> box,
		not_null<Window::SessionController*> controller) {
	OpenBox() = box.get();
	box->setTitle(rpl::single(u"Клонирование «"_q
		+ CurrentState().title
		+ u"»"_q));
	box->setWidth(st::boxWideWidth);
	const auto label = box->addRow(object_ptr<Ui::FlatLabel>(
		box,
		QString(),
		st::boxLabel));
	const auto bar = box->addRow(
		object_ptr<Ui::FixedHeightWidget>(box, kBarHeight),
		st::boxRowPadding + QMargins(0, st::boxLittleSkip, 0, 0));
	bar->paintRequest() | rpl::on_next([=] {
		const auto progress = CurrentState().progress;
		if (progress < 0.) {
			return;
		}
		auto p = QPainter(bar);
		auto hq = PainterHighQualityEnabler(p);
		const auto rect = bar->rect();
		const auto radius = rect.height() / 2.;
		p.setPen(Qt::NoPen);
		p.setBrush(st::windowBgOver);
		p.drawRoundedRect(rect, radius, radius);
		const auto filled = int(std::round(rect.width() * progress));
		if (filled > 0) {
			p.setBrush(st::windowActiveTextFg);
			p.drawRoundedRect(
				QRect(rect.x(), rect.y(), filled, rect.height()),
				radius,
				radius);
		}
	}, bar->lifetime());

	const auto phase = box->lifetime().make_state<std::optional<ClonePhase>>();
	const auto refresh = [=] {
		const auto &state = CurrentState();
		label->setText(state.text);
		bar->update();
		if (*phase == state.phase) {
			return;
		}
		*phase = state.phase;
		box->clearButtons();
		switch (state.phase) {
		case ClonePhase::Running:
			box->addButton(rpl::single(u"Скрыть"_q), [=] {
				box->closeBox();
			});
			box->addLeftButton(rpl::single(u"Остановить"_q), [=] {
				StopClone();
				box->closeBox();
			});
			break;
		case ClonePhase::Finished:
			if (const auto result = state.result) {
				box->addButton(rpl::single(u"Открыть группу"_q), [=] {
					box->closeBox();
					controller->showPeerHistory(result);
				});
			}
			box->addLeftButton(rpl::single(u"Закрыть"_q), [=] {
				box->closeBox();
			});
			break;
		case ClonePhase::Failed:
			box->addButton(rpl::single(u"Закрыть"_q), [=] {
				box->closeBox();
			});
			break;
		}
	};
	refresh();
	StateChanges().events() | rpl::on_next(refresh, box->lifetime());
}

void ShowProgress(not_null<Window::SessionController*> controller) {
	Owner() = base::make_weak(controller.get());
	controller->show(Box(CloneProgressBox, controller));
}

} // namespace

bool CanCloneChat(not_null<PeerData*> peer) {
	return (peer->isChat() || peer->isChannel())
		&& !peer->isMonoforum()
		&& peer->canExportChatHistory();
}

void StartCloneChat(
		not_null<Window::SessionController*> controller,
		not_null<PeerData*> peer) {
	if (const auto &process = Running(); process && process->running()) {
		ShowProgress(controller);
		return;
	} else if (Core::App().exportManager().inProgress()) {
		controller->showToast(u"Сначала дождитесь конца экспорта данных."_q);
		return;
	}
	const auto session = &peer->session();
	const auto title = peer->name();
	controller->show(Ui::MakeConfirmBox({
		.text = u"Будет создана новая группа «"_q
			+ title
			+ u"» с тем же фото и описанием. История переносится в неё "
			"импортом Telegram: с исходными датами, именами отправителей "
			"и файлами до 2 ГБ, сообщения помечаются как "
			"импортированные. Участники не добавляются.\n\n"
			"Сначала история скачивается на этот компьютер, для большой "
			"группы это долго."_q,
		.confirmed = [=](Fn<void()> close) {
			close();
			StopClone();
			CurrentState() = CloneState{ .title = title };
			Running() = std::make_unique<CloneProcess>(session, peer);
			ShowProgress(controller);
			Running()->start();
		},
		.confirmText = u"Клонировать"_q,
		.title = u"Клонировать в новую группу"_q,
	}));
}

void AddCloneChatAction(
		not_null<Window::SessionController*> controller,
		not_null<PeerData*> peer,
		const Ui::Menu::MenuCallback &addAction) {
	if (!CanCloneChat(peer)) {
		return;
	}
	addAction(
		u"Клонировать в новую группу"_q,
		[=] { StartCloneChat(controller, peer); },
		&st::menuIconCopy);
}

} // namespace Telewhite
