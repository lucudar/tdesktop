'''
This file is part of Telewhite, a fork of Telegram Desktop.

For license and copyright information please follow this link:
https://github.com/telegramdesktop/tdesktop/blob/master/LEGAL

Batch 64, by a screenshot of the build b76 and by telewhite_stalls.txt
of the build b75 (7 hours, 1097 events over 12 ms, 32.5 s in all).

The buttons of the folders column were left opaque for Qt while they
had stopped to fill their background: the island was black under them.

The main thread decoded every downloaded photo at the finish of its
loader (3.5 s in all, 20-100 ms a photo), a thread does it now. The
part of a progressive photo kept in the cache was decoded by the main
thread as well.

A closed video or GIF waited for the queue of the cache (1.4 s in all,
up to 213 ms), the check of a downloaded update took 0.7 s, the GDI
engine was asked for the bearings of a glyph on every word (1.3 s).
See telewhite_patch.py for the format and docs/TELEWHITE_BATCH_64.md.
'''
import os
import sys

import telewhite_patch
import telewhite_patch_batch63
from telewhite_patch_batch48 import _place

FILTERS = 'Telegram/SourceFiles/window/window_filters_menu.cpp'
SIDE = 'Telegram/lib_ui/ui/widgets/side_bar_button.cpp'
LOADER_H = 'Telegram/SourceFiles/storage/file_download.h'
LOADER = 'Telegram/SourceFiles/storage/file_download.cpp'
LOADER_MTP = 'Telegram/SourceFiles/storage/file_download_mtproto.cpp'
READER = ('Telegram/SourceFiles/media/streaming/'
          'media_streaming_reader.cpp')
SETTINGS = 'Telegram/SourceFiles/telewhite/telewhite_settings.cpp'
SHAPER = 'Telegram/lib_ui/ui/text/text_shaper_qt.cpp'
SNOWFALL = 'Telegram/SourceFiles/telewhite/telewhite_snowfall.cpp'
STALL_H = 'Telegram/SourceFiles/telewhite/telewhite_stall.h'

COLUMN = []

_place(
    COLUMN,
    SIDE,
    r'''		&& telewhiteApp->property("telewhiteGlassMenus").toBool();
	if (telewhiteGlass) {''',
    r'''		&& telewhiteApp->property("telewhiteGlassMenus").toBool();
	// Batch 64: an opaque widget is painted without its parent under
	// it, the island was black under the buttons.
	if (testAttribute(Qt::WA_OpaquePaintEvent) == telewhiteGlass) {
		setAttribute(Qt::WA_OpaquePaintEvent, !telewhiteGlass);
		if (telewhiteGlass) {
			p.fillRect(clip, bg);
		}
		update();
	}
	if (telewhiteGlass) {''')

_place(
    COLUMN,
    SIDE,
    r'''		if (_active) {
			p.fillPath(telewhitePath, _st.textBgActive);
		}''',
    r'''		if (_active) {
			p.fillPath(telewhitePath, _st.textBgActive);
		} else if (property("telewhiteDragged").toBool()) {
			p.fillPath(telewhitePath, _st.textBg);
		}''')

_place(
    COLUMN,
    FILTERS,
    r'''		using State = Ui::VerticalLayoutReorder::State;
		if (data.state == State::Started) {
			++_reordering;''',
    r'''		using State = Ui::VerticalLayoutReorder::State;
		// Telewhite, batch 64: a dragged button of the glass column has
		// a plate of its own, the others were seen through it.
		data.widget->setProperty(
			"telewhiteDragged",
			(data.state == State::Started));
		data.widget->update();
		if (data.state == State::Started) {
			++_reordering;''')

PHOTOS = []

_place(
    PHOTOS,
    LOADER_H,
    r'''	bool finalizeResult();
	[[nodiscard]] QByteArray readLoadedPartBack(int64 offset, int size);''',
    r'''	bool finalizeResult();
	// Telewhite, batch 64: the image is decoded by a thread first.
	[[nodiscard]] bool telewhiteDecodeFirst(Fn<void()> then);
	[[nodiscard]] QByteArray readLoadedPartBack(int64 offset, int size);''')

_place(
    PHOTOS,
    LOADER_H,
    r'''	mutable QByteArray _imageFormat;
	mutable QImage _imageData;''',
    r'''	mutable QByteArray _imageFormat;
	mutable QImage _imageData;
	bool _telewhiteDecoding = false;
	bool _telewhiteDecoded = false;''')

_place(
    PHOTOS,
    LOADER,
    r'''bool FileLoader::finalizeResult() {
	Expects(!_finished);''',
    r'''// Telewhite, batch 64: a downloaded image is decoded by a thread and
// the loader finishes after that. The main thread decoded it at the
// finish, 20-100 ms for a photo with a color profile.
bool FileLoader::telewhiteDecodeFirst(Fn<void()> then) {
	constexpr auto kTelewhiteDecodeMin = 4 * 1024;
	if (_telewhiteDecoding) {
		return true;
	} else if (_telewhiteDecoded
		|| (_locationType != UnknownFileLocation)
		|| !_imageData.isNull()
		|| (_data.size() < kTelewhiteDecodeMin)
		|| (_skippedBytes != 0)
		|| Core::Quitting()) {
		return false;
	}
	_telewhiteDecoding = true;
	const auto loadSize = _loadSize;
	crl::async([=, weak = base::make_weak(this), data = _data] {
		auto read = Images::Read({
			.content = ((loadSize > 0 && loadSize < data.size())
				? QByteArray::fromRawData(
					data.constData(),
					qsizetype(loadSize))
				: data),
		});
		crl::on_main(weak, [
			=,
			image = std::move(read.image),
			format = std::move(read.format)
		]() mutable {
			_telewhiteDecoding = false;
			if (_finished) {
				return;
			}
			_telewhiteDecoded = true;
			if ((loadSize == _loadSize)
				&& !image.isNull()
				&& _imageData.isNull()) {
				_imageData = std::move(image);
				_imageFormat = std::move(format);
			}
			then();
		});
	});
	return true;
}

bool FileLoader::finalizeResult() {
	Expects(!_finished);''')

_place(
    PHOTOS,
    LOADER_MTP,
    r'''	if (finished) {
		removeFromQueue();
		if (!finalizeResult()) {
			return false;
		}
	} else {
		notifyAboutProgress();
	}''',
    r'''	if (finished) {
		// Telewhite, batch 64: see FileLoader::telewhiteDecodeFirst().
		// The task stays in the queue meanwhile, as when it waits for
		// its last part: a larger size may be asked for.
		if (telewhiteDecodeFirst([=] {
			const auto done = !haveSentRequests()
				&& (_lastComplete
					|| (_fullSize && _nextRequestOffset >= _loadSize));
			removeFromQueue();
			if (done) {
				finalizeResult();
			} else {
				startLoading();
			}
		})) {
			return true;
		}
		removeFromQueue();
		if (!finalizeResult()) {
			return false;
		}
	} else {
		notifyAboutProgress();
	}''')

_place(
    PHOTOS,
    LOADER,
    r'''	const auto readImage = (_locationType != AudioFileLocation);
	auto done = [=, guard = _localLoading.make_guard()](''',
    r'''	const auto readImage = (_locationType != AudioFileLocation);
	// Telewhite, batch 64: the kept part of a progressive photo is
	// decoded by the thread as well, the main thread did it.
	const auto telewhiteLoadSize = _loadSize;
	auto done = [=, guard = _localLoading.make_guard()](''')

_place(
    PHOTOS,
    LOADER,
    r'''		]() mutable {
			localLoaded(
				StorageImageSaved(std::move(value)),
				format,
				std::move(image));
		});''',
    r'''		]() mutable {
			if ((telewhiteLoadSize != _loadSize)
				&& value.startsWith("partial:")) {
				image = QImage();
				format = QByteArray();
			}
			localLoaded(
				StorageImageSaved(std::move(value)),
				format,
				std::move(image));
		});''')

_place(
    PHOTOS,
    LOADER,
    r'''		if (readImage && !value.startsWith("partial:")) {
			crl::async([
				value = std::move(value),
				done = std::move(callback)
			]() mutable {
				auto read = Images::Read({ .content = value });''',
    r'''		constexpr auto kTelewhitePrefix = 8;
		const auto telewhitePartial = value.startsWith("partial:");
		const auto telewhiteHave = int64(value.size())
			- (telewhitePartial ? kTelewhitePrefix : 0);
		if (readImage
			&& (!telewhitePartial || telewhiteHave >= telewhiteLoadSize)) {
			crl::async([
				=,
				value = std::move(value),
				done = std::move(callback)
			]() mutable {
				const auto telewhiteUse = (telewhiteLoadSize > 0
					&& telewhiteLoadSize < telewhiteHave)
					? telewhiteLoadSize
					: telewhiteHave;
				auto read = Images::Read({
					.content = (telewhitePartial
						? QByteArray::fromRawData(
							value.constData() + kTelewhitePrefix,
							qsizetype(telewhiteUse))
						: value),
				});''')

VIDEO = []

_place(
    VIDEO,
    READER,
    r'''#include "storage/cache/storage_cache_database.h"''',
    r'''#include "storage/cache/storage_cache_database.h"
#include "core/application.h"''')

_place(
    VIDEO,
    READER,
    r'''		toCache = _slices.unloadToCache();
	}
	_cache->sync();
}''',
    r'''		toCache = _slices.unloadToCache();
	}
	// Telewhite, batch 64: the cache works in its own queue by the order
	// of the calls, and the main thread waited here for all the writes,
	// up to 200 ms when a video or a GIF was closed.
	if (Core::Quitting()) {
		_cache->sync();
	}
}''')

UPDATE = []

_place(
    UPDATE,
    SETTINGS,
    r'''		UpdatesFetch(url, true, [=](QByteArray bytes) {
			const auto actual = QCryptographicHash::hash(
				bytes,
				QCryptographicHash::Sha256).toHex();
			if (bytes.isEmpty() || actual != expected) {
				UpdatesFailed(
					u"Архив не прошёл проверку SHA-256, обновление отменено"_q);
				return;
			}
			const auto folder = QDir::tempPath() + u"/telewhite-update"_q;
			QDir(folder).removeRecursively();
			QDir().mkpath(folder);
			const auto zip = folder + u"/"_q
				+ QString::fromLatin1(kUpdatesArchive);
			auto archive = QFile(zip);
			if (!archive.open(QIODevice::WriteOnly)
				|| archive.write(bytes) != bytes.size()) {
				UpdatesFailed(u"Не удалось сохранить обновление"_q);
				return;
			}
			archive.close();
			InstallUpdate(folder, zip);
		}, [](QString reason) {''',
    r'''		UpdatesFetch(url, true, [=](QByteArray bytes) {
			// Batch 64: the check and the save of the archive froze the
			// window for 0.7 s, a thread does them.
			crl::async([=] {
				const auto actual = QCryptographicHash::hash(
					bytes,
					QCryptographicHash::Sha256).toHex();
				auto error = QString();
				auto folder = QString();
				auto zip = QString();
				if (bytes.isEmpty() || actual != expected) {
					error = u"Архив не прошёл проверку SHA-256, обновление отменено"_q;
				} else {
					folder = QDir::tempPath() + u"/telewhite-update"_q;
					QDir(folder).removeRecursively();
					QDir().mkpath(folder);
					zip = folder + u"/"_q
						+ QString::fromLatin1(kUpdatesArchive);
					auto archive = QFile(zip);
					if (!archive.open(QIODevice::WriteOnly)
						|| archive.write(bytes) != bytes.size()) {
						error = u"Не удалось сохранить обновление"_q;
					} else {
						archive.close();
					}
				}
				crl::on_main([=] {
					if (!error.isEmpty()) {
						UpdatesFailed(error);
					} else {
						InstallUpdate(folder, zip);
					}
				});
			});
		}, [](QString reason) {''')

BEARINGS = []

_place(
    BEARINGS,
    SHAPER,
    r'''#include <new>
#include <type_traits>''',
    r'''#include <new>
#include <type_traits>
#include <unordered_map>''')

_place(
    BEARINGS,
    SHAPER,
    r'''	auto bearing = qreal();
	fontEngine->getGlyphBearings(
		entry.glyphs.glyphs[glyph],
		0,
		&bearing);
	// Right bearing is negative when a glyph sticks out to the right, and
	// only that case is interesting: nothing is gained by a glyph that ends
	// before its advance does.
	return Fixed::FromRaw(
		std::min(QFixed::fromReal(bearing), QFixed(0)).value());''',
    r'''	// Telewhite, batch 64: the GDI engine asks the system for the
	// bearings of a glyph on every call, for every word of a text. The
	// answers are kept by the engine, its size and the glyph.
	struct TelewhiteKey {
		quintptr engine = 0;
		quint32 glyph = 0;
		quint32 size = 0;
		bool operator==(const TelewhiteKey &other) const {
			return (engine == other.engine)
				&& (glyph == other.glyph)
				&& (size == other.size);
		}
	};
	struct TelewhiteHash {
		std::size_t operator()(const TelewhiteKey &key) const {
			return std::size_t(key.engine)
				^ (std::size_t(key.glyph) * std::size_t(0x9E3779B1))
				^ (std::size_t(key.size) << 20);
		}
	};
	constexpr auto kTelewhiteKeep = std::size_t(32768);
	thread_local auto telewhiteKept = std::unordered_map<
		TelewhiteKey,
		int,
		TelewhiteHash>();
	const auto telewhiteKey = TelewhiteKey{
		quintptr(&*fontEngine),
		quint32(entry.glyphs.glyphs[glyph]),
		quint32(qRound(fontEngine->fontDef.pixelSize * 64.)),
	};
	const auto telewhiteFound = telewhiteKept.find(telewhiteKey);
	if (telewhiteFound != telewhiteKept.end()) {
		return Fixed::FromRaw(telewhiteFound->second);
	}
	auto bearing = qreal();
	fontEngine->getGlyphBearings(
		entry.glyphs.glyphs[glyph],
		0,
		&bearing);
	// Right bearing is negative when a glyph sticks out to the right, and
	// only that case is interesting: nothing is gained by a glyph that ends
	// before its advance does.
	const auto telewhiteRaw = std::min(
		QFixed::fromReal(bearing),
		QFixed(0)).value();
	if (telewhiteKept.size() >= kTelewhiteKeep) {
		telewhiteKept.clear();
	}
	telewhiteKept.emplace(telewhiteKey, telewhiteRaw);
	return Fixed::FromRaw(telewhiteRaw);''')

HEADERS = []

_place(
    HEADERS,
    SNOWFALL,
    r'''perf.header = u"batch 63, scale %1, ratio %2"_q.arg(''',
    r'''perf.header = u"batch 64, scale %1, ratio %2"_q.arg(''')

_place(
    HEADERS,
    STALL_H,
    r'''"# Telewhite, the stacks of the long events: batch 63."''',
    r'''"# Telewhite, the stacks of the long events: batch 64."''')

FEATURES = [
    {
        'id': 'folders-glass-buttons',
        'title': 'the buttons of the glass column of folders are not'
                 ' opaque',
        'pieces': COLUMN,
    },
    {
        'id': 'photo-decode-thread',
        'title': 'a downloaded photo is decoded by a thread',
        'pieces': PHOTOS,
    },
    {
        'id': 'streaming-close-fast',
        'title': 'a closed video does not wait for the cache',
        'pieces': VIDEO,
    },
    {
        'id': 'update-check-thread',
        'title': 'a downloaded update is checked and saved by a thread',
        'pieces': UPDATE,
    },
    {
        'id': 'bearings-kept',
        'title': 'the bearings of the glyphs are asked once',
        'pieces': BEARINGS,
    },
    {
        'id': 'log-headers-64',
        'title': 'the headers of the logs: batch 64',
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
