/*
This file is part of Telewhite, a fork of Telegram Desktop.

For license and copyright information please follow this link:
https://github.com/telegramdesktop/tdesktop/blob/master/LEGAL
*/
#pragma once

#include <QtCore/QCoreApplication>
#include <QtCore/QDateTime>
#include <QtCore/QElapsedTimer>
#include <QtCore/QEvent>
#include <QtCore/QFile>
#include <QtCore/QObject>
#include <QtCore/QTimer>
#include <QtGui/QBackingStore>
#include <QtGui/QImage>
#include <QtGui/QPaintEngine>
#include <QtGui/QPainter>
#include <QtGui/QRegion>
#include <QtGui/QScreen>
#include <QtGui/QTransform>
#include <QtGui/QWindow>
#include <QtWidgets/QWidget>

#include <algorithm>
#include <array>
#include <cmath>
#include <cstring>
#include <typeinfo>
#include <utility>
#include <vector>

namespace Telewhite {

// Batch 56, the deep speed. Three things live here, all of them Qt only.
//
// The measure: every frame of a main window is timed, with the widgets
// that painted it. The glass is made less often while the frames are
// slow, and the numbers are written to a small text file, so a slow
// place is seen on the computer where it is slow.
//
// The pixels of the window: a glass bar reads what was painted under it
// right from the picture of the window, nothing is rendered twice for it.
//
// The snow: a flake is moved in the picture of the window itself, the
// pixels under it are kept and put back. The chats and the messages
// under the snow are not painted again for every step of it.

// ---------------------------------------------------------------------
// The measure.

[[nodiscard]] inline QByteArray PerfTypeName(const std::type_info *type) {
	if (!type) {
		return "?";
	}
#ifdef _MSC_VER
	// type_info::name() can block the GUI while MSVC formats a symbol.
	// QObject names use the short .?AVClass@Namespace@@ form.
	const auto raw = QByteArray(type->raw_name());
	if (!raw.startsWith(".?AV") && !raw.startsWith(".?AU")) {
		return raw;
	}
	auto result = QByteArray();
	auto offset = qsizetype(4);
	while (offset < raw.size()) {
		const auto end = raw.indexOf('@', offset);
		if (end <= offset) {
			break;
		}
		auto part = raw.mid(offset, end - offset);
		if (part.startsWith("?$")) {
			part.remove(0, 2);
			return part;
		}
		if (part.startsWith('?')) {
			break;
		}
		if (!result.isEmpty()) {
			result.prepend("::");
		}
		result.prepend(part);
		offset = end + 1;
	}
	return result.isEmpty() ? raw : result;
#else
	return QByteArray(type->name());
#endif // _MSC_VER
}

struct PerfSlot {
	const char *name = nullptr;
	qint64 spent = 0;
	int count = 0;
};

struct PerfPaint {
	const std::type_info *type = nullptr;
	qint64 spent = 0;
	int count = 0;
};

struct PerfState {
	QElapsedTimer clock;
	bool started = false;

	// The frame that is painted now.
	bool inFrame = false;
	bool snow = false;
	const std::type_info *paintType = nullptr;
	qint64 paintStart = 0;

	// What is written to the file next.
	qint64 since = 0;
	int frames = 0;
	qint64 framesSpent = 0;
	qint64 frameMax = 0;
	int over16 = 0;
	int over33 = 0;
	int hitches = 0;
	qint64 hitchMax = 0;
	qint64 lastStart = 0;
	qint64 lastGap = 0;
	int snowFast = 0;
	int snowSlow = 0;
	qint64 snowSpent = 0;
	std::vector<PerfPaint> paints;
	std::array<PerfSlot, 16> parts;

	// The slowest of the last frames, fading, and what a frame may take.
	double frameMs = 0.;
	double budgetMs = 12.5;

	// All the update requests of the watched windows.
	quint64 updates = 0;

	QString path;
	QString header;
	bool headerWritten = false;
};

[[nodiscard]] inline PerfState &Perf() {
	static auto result = PerfState();
	return result;
}

[[nodiscard]] inline qint64 PerfNow() {
	auto &perf = Perf();
	if (!perf.started) {
		perf.started = true;
		perf.clock.start();
	}
	return perf.clock.nsecsElapsed();
}

// A named part of the work, the name is a string literal.
inline void PerfAdd(const char *name, qint64 spent) {
	auto &perf = Perf();
	for (auto &slot : perf.parts) {
		if (!slot.name) {
			slot.name = name;
		} else if ((slot.name != name) && (std::strcmp(slot.name, name) != 0)) {
			continue;
		}
		slot.spent += spent;
		++slot.count;
		return;
	}
}

// The frames are slow now: the glass may skip a frame.
[[nodiscard]] inline bool PerfBusy() {
	const auto &perf = Perf();
	return (perf.frameMs > perf.budgetMs);
}

inline void PerfPaintClose(qint64 now) {
	auto &perf = Perf();
	if (!perf.paintType) {
		return;
	}
	const auto spent = now - perf.paintStart;
	const auto type = perf.paintType;
	perf.paintType = nullptr;
	for (auto &paint : perf.paints) {
		if (paint.type == type) {
			paint.spent += spent;
			++paint.count;
			return;
		}
	}
	if (perf.paints.size() < 96) {
		auto paint = PerfPaint();
		paint.type = type;
		paint.spent = spent;
		paint.count = 1;
		perf.paints.push_back(paint);
	}
}

[[nodiscard]] inline QByteArray PerfMs(qint64 spent, int divide) {
	const auto value = (divide > 0) ? (double(spent) / 1000000. / divide) : 0.;
	return QByteArray::number(value, 'f', 2);
}

inline void PerfWrite() {
	auto &perf = Perf();
	if (perf.path.isEmpty()
		|| (perf.frames + perf.snowFast + perf.snowSlow == 0)) {
		return;
	}
	auto text = QByteArray();
	const auto add = [&](const char *label, const QByteArray &value) {
		text.append(label);
		text.append(value);
	};
	if (!perf.headerWritten) {
		perf.headerWritten = true;
		add("# Telewhite, the time of the frames in milliseconds: ", {});
		add("", perf.header.toUtf8());
		add("\n", {});
	}
	add("", QDateTime::currentDateTime().toString(
		QStringLiteral("MM-dd HH:mm:ss")).toLatin1());
	add(" frames ", QByteArray::number(perf.frames));
	add(" avg ", PerfMs(perf.framesSpent, perf.frames));
	add(" max ", PerfMs(perf.frameMax, 1));
	add(" over16 ", QByteArray::number(perf.over16));
	add(" over33 ", QByteArray::number(perf.over33));
	add(" hitch ", QByteArray::number(perf.hitches));
	add(" ", PerfMs(perf.hitchMax, 1));
	add(" | snow fast ", QByteArray::number(perf.snowFast));
	add(" slow ", QByteArray::number(perf.snowSlow));
	add(" avg ", PerfMs(perf.snowSpent, perf.snowFast));
	add(" |", {});
	for (const auto &slot : perf.parts) {
		if (!slot.name || !slot.count) {
			continue;
		}
		add(" ", QByteArray(slot.name));
		add(" ", QByteArray::number(slot.count));
		add("x", PerfMs(slot.spent, slot.count));
	}
	add(" | paint:", {});
	std::sort(
		perf.paints.begin(),
		perf.paints.end(),
		[](const PerfPaint &a, const PerfPaint &b) {
			return a.spent > b.spent;
		});
	auto listed = 0;
	for (const auto &paint : perf.paints) {
		if (!paint.type || (listed == 10)) {
			break;
		}
		++listed;
		add(" ", PerfTypeName(paint.type));
		add(" ", QByteArray::number(paint.count));
		add("x", PerfMs(paint.spent, paint.count));
		add(";", {});
	}
	add("\n", {});

	auto file = QFile(perf.path);
	const auto large = (file.size() > 256 * 1024);
	if (file.open(large
		? QIODevice::OpenMode(QIODevice::WriteOnly)
		: (QIODevice::WriteOnly | QIODevice::Append))) {
		file.write(text);
		file.close();
	}
}

inline void PerfReset(qint64 now) {
	auto &perf = Perf();
	perf.since = now;
	perf.frames = 0;
	perf.framesSpent = 0;
	perf.frameMax = 0;
	perf.over16 = 0;
	perf.over33 = 0;
	perf.hitches = 0;
	perf.hitchMax = 0;
	perf.snowFast = 0;
	perf.snowSlow = 0;
	perf.snowSpent = 0;
	perf.paints.clear();
	for (auto &slot : perf.parts) {
		slot.spent = 0;
		slot.count = 0;
	}
}

inline void PerfFrameDone(qint64 start, qint64 now, bool snow) {
	auto &perf = Perf();
	const auto spent = now - start;
	if (snow) {
		++perf.snowFast;
		perf.snowSpent += spent;
	} else {
		++perf.frames;
		perf.framesSpent += spent;
		perf.frameMax = std::max(perf.frameMax, spent);
		if (spent > 16600000) {
			++perf.over16;
		}
		if (spent > 33300000) {
			++perf.over33;
		}
		// A hitch: the frames went one by one and the next one is late.
		const auto gap = start - perf.lastStart;
		if ((perf.lastGap > 0)
			&& (perf.lastGap < 25000000)
			&& (gap > 50000000)
			&& (gap < 1000000000)) {
			++perf.hitches;
			perf.hitchMax = std::max(perf.hitchMax, gap);
		}
		perf.lastGap = gap;
		perf.lastStart = start;
		perf.frameMs = std::max(double(spent) / 1000000., perf.frameMs * 0.9);
	}
	if (now - perf.since > 5000000000LL) {
		PerfWrite();
		PerfReset(now);
	}
}

// Sees every paint event of the application, changes nothing.
class PerfPaintProbe final : public QObject {
public:
	using QObject::QObject;

protected:
	bool eventFilter(QObject *o, QEvent *e) override {
		if (e->type() == QEvent::Paint) {
			auto &perf = Perf();
			if (perf.inFrame && o->isWidgetType()) {
				const auto now = PerfNow();
				PerfPaintClose(now);
				perf.paintType = &typeid(*o);
				perf.paintStart = now;
			}
		}
		return false;
	}

};

// Times the frames of a main window: it delivers the update request
// itself, the widgets are painted inside of that call.
class PerfFrameProbe final : public QObject {
public:
	using QObject::QObject;

protected:
	bool eventFilter(QObject *o, QEvent *e) override {
		if (e->type() != QEvent::UpdateRequest) {
			return false;
		}
		auto &perf = Perf();
		++perf.updates;
		if (perf.inFrame || !o->isWidgetType()) {
			return false;
		}
		const auto snow = perf.snow;
		const auto start = PerfNow();
		perf.inFrame = true;
		perf.paintType = nullptr;
		o->event(e);
		const auto now = PerfNow();
		PerfPaintClose(now);
		perf.inFrame = false;
		PerfFrameDone(start, now, snow);
		return true;
	}

};

inline constexpr auto kPerfWatchedProperty = "telewhitePerf";

[[nodiscard]] inline bool PerfWatched(const QWidget *window) {
	return window && window->property(kPerfWatchedProperty).toBool();
}

// The frames of the window are timed from now on.
inline void PerfWatch(QWidget *window) {
	const auto app = QCoreApplication::instance();
	if (!app || !window || !window->isWindow() || PerfWatched(window)) {
		return;
	}
	static auto installed = false;
	if (!installed) {
		installed = true;
		app->installEventFilter(new PerfPaintProbe(app));
	}
	window->setProperty(kPerfWatchedProperty, true);
	window->installEventFilter(new PerfFrameProbe(window));
	if (const auto screen = window->screen()) {
		const auto rate = double(screen->refreshRate());
		if (rate >= 30.) {
			Perf().budgetMs = std::max(750. / rate, 5.);
		}
	}
}

// ---------------------------------------------------------------------
// The pixels of the window.

// Where the painter of a widget draws, when that is the picture of its
// window: the pixels, the place of the widget in them and what of them
// is painted in this pass. All in the pixels of the device.
struct LiveTarget {
	QImage *image = nullptr;
	QPoint shift;
	int ratio = 1;
	QRegion clip;
};

[[nodiscard]] inline bool LiveFormat(const QImage &image) {
	return (image.format() == QImage::Format_RGB32)
		|| (image.format() == QImage::Format_ARGB32_Premultiplied);
}

// False for a grab of the widget, for a printer and for anything that
// is not the 32 bit picture of the window. The painter was not moved.
[[nodiscard]] inline bool LiveTargetOf(
		QPainter &p,
		const QWidget *widget,
		LiveTarget &target) {
	const auto engine = p.paintEngine();
	const auto window = widget ? widget->window() : nullptr;
	const auto store = window ? window->backingStore() : nullptr;
	if (!engine || !store || store->size().isEmpty()) {
		return false;
	}
	const auto device = engine->paintDevice();
	if (!device
		|| (device->devType() != QInternal::Image)
		|| (store->paintDevice() != device)) {
		return false;
	}
	const auto image = static_cast<QImage*>(device);
	const auto &transform = p.deviceTransform();
	const auto ratio = int(std::lround(transform.m11()));
	if (!LiveFormat(*image)
		|| (transform.type() > QTransform::TxScale)
		|| (ratio < 1)
		|| (std::abs(transform.m11() - ratio) > 0.001)
		|| (std::abs(transform.m22() - ratio) > 0.001)) {
		return false;
	}
	target.image = image;
	target.shift = QPoint(
		int(std::lround(transform.dx())),
		int(std::lround(transform.dy())));
	target.ratio = ratio;
	target.clip = engine->systemClip();
	return !target.clip.isEmpty();
}

// The painter draws to the picture of the window, of any format.
[[nodiscard]] inline bool LiveOnScreen(QPainter &p, const QWidget *widget) {
	const auto engine = p.paintEngine();
	const auto window = widget ? widget->window() : nullptr;
	const auto store = window ? window->backingStore() : nullptr;
	return engine
		&& store
		&& !store->size().isEmpty()
		&& (store->paintDevice() == engine->paintDevice());
}

// Whether the whole rect is painted in this pass.
[[nodiscard]] inline bool LiveCovers(const QRegion &clip, QRect rect) {
	if (rect.isEmpty()) {
		return false;
	}
	for (const auto &part : clip) {
		if (part.contains(rect)) {
			return true;
		}
	}
	return (clip.rectCount() > 1)
		&& clip.boundingRect().contains(rect)
		&& QRegion(rect).subtracted(clip).isEmpty();
}

template <int Block>
inline void ReduceGlassBlocks(
		const QImage &image,
		QRect rect,
		QImage &result) {
	static_assert(Block == 4 || Block == 8);
	const auto stride = image.bytesPerLine();
	const auto first = image.constScanLine(rect.y()) + rect.x() * 4;
	const auto full = rect.width() / Block;
	for (auto y = 0; y != result.height(); ++y) {
		const auto rows = std::min(Block, rect.height() - y * Block);
		const auto start = first + y * Block * stride;
		const auto to = reinterpret_cast<quint32*>(result.scanLine(y));
		const auto average = [&](int x, int w, int h) {
			const auto count = quint32(w * h);
			// Up to 64 samples fit in each half of a red/blue sum.
			auto rb = quint32(count / 2) * 0x00010001U;
			auto g = quint32(count / 2);
			for (auto j = 0; j != h; ++j) {
				const auto line = reinterpret_cast<const quint32*>(
					start + j * stride) + x * Block;
				for (auto i = 0; i != w; ++i) {
					rb += line[i] & 0x00FF00FFU;
					g += (line[i] >> 8) & 0xFFU;
				}
			}
			return 0xFF000000U
				| (((rb >> 16) / count) << 16)
				| ((g / count) << 8)
				| ((rb & 0xFFFFU) / count);
		};
		auto x = 0;
		if (rows == Block) {
			for (; x != full; ++x) {
				to[x] = average(x, Block, Block);
			}
		}
		for (; x != result.width(); ++x) {
			const auto cols = std::min(Block, rect.width() - x * Block);
			to[x] = average(x, cols, rows);
		}
	}
}

// A reduced opaque copy of a rect of the picture: a pixel is the mean
// of a block of the pixels, the rect lies inside of the picture.
[[nodiscard]] inline QImage LiveReduce(
		const QImage &image,
		QRect rect,
		int block) {
	if (!LiveFormat(image)
		|| (block < 1)
		|| rect.isEmpty()
		|| !image.rect().contains(rect)) {
		return QImage();
	}
	const auto width = (rect.width() - 1) / block + 1;
	const auto height = (rect.height() - 1) / block + 1;
	auto result = QImage(width, height, QImage::Format_ARGB32_Premultiplied);
	if (result.isNull()) {
		return QImage();
	}
	if (block == 4) {
		ReduceGlassBlocks<4>(image, rect, result);
		return result;
	} else if (block == 8) {
		ReduceGlassBlocks<8>(image, rect, result);
		return result;
	}
	static auto sums = std::vector<quint32>();
	sums.resize(size_t(width) * 3);
	for (auto y = 0; y != height; ++y) {
		std::fill(sums.begin(), sums.end(), quint32(0));
		const auto top = rect.y() + y * block;
		const auto rows = std::min(block, rect.y() + rect.height() - top);
		for (auto j = 0; j != rows; ++j) {
			auto from = reinterpret_cast<const quint32*>(
				image.constScanLine(top + j)) + rect.x();
			auto sum = sums.data();
			auto left = rect.width();
			for (auto x = 0; x != width; ++x) {
				const auto count = std::min(block, left);
				left -= count;
				auto red = quint32(0);
				auto green = quint32(0);
				auto blue = quint32(0);
				for (auto i = 0; i != count; ++i) {
					const auto value = *from++;
					red += (value >> 16) & 0xFFU;
					green += (value >> 8) & 0xFFU;
					blue += value & 0xFFU;
				}
				*sum++ += red;
				*sum++ += green;
				*sum++ += blue;
			}
		}
		const auto to = reinterpret_cast<quint32*>(result.scanLine(y));
		auto sum = sums.data();
		auto left = rect.width();
		for (auto x = 0; x != width; ++x) {
			const auto count = quint32(std::min(block, left) * rows);
			left -= block;
			const auto red = (*sum++ + count / 2) / count;
			const auto green = (*sum++ + count / 2) / count;
			const auto blue = (*sum++ + count / 2) / count;
			to[x] = 0xFF000000U | (red << 16) | (green << 8) | blue;
		}
	}
	return result;
}

[[nodiscard]] inline quint64 LiveHash(const QImage &image) {
	auto result = quint64(0xCBF29CE484222325ULL);
	if (image.isNull() || (image.depth() != 32)) {
		return result;
	}
	const auto width = image.width();
	for (auto y = 0, height = image.height(); y != height; ++y) {
		const auto row = reinterpret_cast<const quint32*>(
			image.constScanLine(y));
		for (auto x = 0; x != width; ++x) {
			result = (result ^ quint64(row[x])) * 0x100000001B3ULL;
		}
	}
	return result;
}

// The pixels of a rect of a widget as they are in the picture of its
// window now, with no copy: for a use right away, before anything else
// is painted. Null when the window has no such picture.
[[nodiscard]] inline QImage LiveStoreView(const QWidget *widget, QRect rect) {
	const auto window = widget ? widget->window() : nullptr;
	const auto store = window ? window->backingStore() : nullptr;
	if (!store || store->size().isEmpty() || rect.isEmpty()) {
		return QImage();
	}
	const auto device = store->paintDevice();
	if (!device || (device->devType() != QInternal::Image)) {
		return QImage();
	}
	const auto image = static_cast<const QImage*>(device);
	const auto exact = image->devicePixelRatio();
	const auto ratio = int(std::lround(exact));
	if (!LiveFormat(*image) || (ratio < 1) || (std::abs(exact - ratio) > 0.001)) {
		return QImage();
	}
	const auto place = QRect(
		widget->mapTo(window, rect.topLeft()) * ratio,
		rect.size() * ratio);
	if (!image->rect().contains(place)) {
		return QImage();
	}
	auto result = QImage(
		image->constScanLine(place.y()) + qsizetype(place.x()) * 4,
		place.width(),
		place.height(),
		image->bytesPerLine(),
		image->format());
	result.setDevicePixelRatio(ratio);
	return result;
}

// The same after the window painted all that waited for a repaint: the
// picture is what the window shows now. Null when the window is not on
// the screen, the widget has to be grabbed then.
[[nodiscard]] inline QImage LiveStoreFresh(const QWidget *widget, QRect rect) {
	const auto window = widget ? widget->window() : nullptr;
	const auto handle = window ? window->windowHandle() : nullptr;
	if (!handle
		|| !handle->isExposed()
		|| !window->isVisible()
		|| window->isMinimized()
		|| !widget->isVisible()) {
		return QImage();
	}
	QCoreApplication::sendPostedEvents(window, QEvent::UpdateRequest);
	return LiveStoreView(widget, rect);
}

// A visible sibling that is not opaque lies over the widget or over one
// of its parents and covers a part of the widget: when the widget alone
// is painted, Qt paints such a sibling over it again.
enum class LiveAbove {
	None,
	Sibling,
	Parent,
};

[[nodiscard]] inline LiveAbove LiveAboveOf(const QWidget *widget) {
	auto area = widget->rect();
	auto first = true;
	for (auto now = widget; now && !now->isWindow(); first = false) {
		const auto parent = now->parentWidget();
		if (!parent) {
			break;
		}
		area.translate(now->pos());
		const auto &children = parent->children();
		auto found = false;
		for (const auto child : children) {
			if (child == now) {
				found = true;
				continue;
			} else if (!found || !child->isWidgetType()) {
				continue;
			}
			const auto sibling = static_cast<const QWidget*>(child);
			if (sibling->isHidden()
				|| sibling->isWindow()
				|| sibling->testAttribute(Qt::WA_OpaquePaintEvent)
				|| !sibling->geometry().intersects(area)) {
				continue;
			}
			return first ? LiveAbove::Sibling : LiveAbove::Parent;
		}
		area = area.intersected(parent->rect());
		if (area.isEmpty()) {
			break;
		}
		now = parent;
	}
	return LiveAbove::None;
}

// ---------------------------------------------------------------------
// The snow.

struct SnowFlake {
	double x = 0.;
	double y = 0.;
	double speed = 0.;
	double sway = 0.;
	double phase = 0.;
	double radius = 0.;
	double opacity = 0.;

	// What of it is in the picture of the window now.
	QRect drawn;
	QPoint origin;
	int sprite = -1;
	int alpha = 0;
	bool erased = false;
	// A repaint of its place in the picture was asked for.
	bool asked = false;
};

inline constexpr auto kSnowLevels = 8;
inline constexpr auto kSnowPhases = 4;
inline constexpr auto kSnowRadiusMin = 1.2;
inline constexpr auto kSnowRadiusMax = 3.5;

[[nodiscard]] inline int SnowLevel(double radius, double unit) {
	const auto part = (radius / unit - kSnowRadiusMin)
		/ (kSnowRadiusMax - kSnowRadiusMin);
	return std::clamp(int(part * kSnowLevels), 0, kSnowLevels - 1);
}

[[nodiscard]] inline double SnowLevelRadius(int level, double unit) {
	return (kSnowRadiusMin
		+ (kSnowRadiusMax - kSnowRadiusMin) * (level + 0.5) / kSnowLevels)
		* unit;
}

class SnowField final {
public:
	std::vector<SnowFlake> flakes;

	// The last paint on the screen went by the painter: the pixels of
	// the window can't be used, the snow works as it did before.
	bool plain = false;
	// The next paint moves the flakes, nothing else is painted in it.
	bool fastWanted = false;
	bool fastDone = false;
	// The flakes that could not be moved, in the pixels of the widget.
	QRegion stuck;
	// The fast steps that did not happen in a row and how many steps
	// are made as before after that.
	int failed = 0;
	int rest = 0;

	void forget() {
		for (auto &flake : flakes) {
			flake.drawn = QRect();
			flake.asked = false;
		}
	}

	// The places of all the flakes are going to be updated as widgets.
	void ask() {
		for (auto &flake : flakes) {
			flake.asked = !flake.drawn.isEmpty();
		}
	}

	// A widget paint event. The color is of the snow, the unit is the
	// interface scale (1. for 100%), the size is of the widget.
	void paint(
			QPainter &p,
			const QWidget *widget,
			QColor color,
			double unit) {
		auto target = LiveTarget();
		const auto fast = std::exchange(fastWanted, false);
		if (!LiveTargetOf(p, widget, target)) {
			paintPlain(p, color);
			if (LiveOnScreen(p, widget)) {
				plain = true;
				forget();
			}
			return;
		}
		plain = false;
		prepare(target.ratio, unit, color);
		_bounds = QRect(
			target.shift,
			widget->size() * target.ratio
		).intersected(target.image->rect());
		_bits = const_cast<uchar*>(target.image->constBits());
		_stride = target.image->bytesPerLine();
		_shift = target.shift;
		if (fast) {
			paintFast(target.clip);
			fastDone = true;
		} else {
			paintNormal(target.clip);
		}
	}

private:
	void prepare(int ratio, double unit, QColor color) {
		_red = color.red();
		_green = color.green();
		_blue = color.blue();
		if ((_ratio == ratio) && (_unit == unit) && !_coverage.empty()) {
			return;
		}
		_ratio = ratio;
		_unit = unit;
		const auto largest = SnowLevelRadius(kSnowLevels - 1, unit) * ratio;
		_half = int(std::ceil(largest)) + 1;
		_side = _half * 2 + 1;
		const auto count = kSnowLevels * kSnowPhases * kSnowPhases;
		_coverage.assign(size_t(count) * size_t(_side) * size_t(_side), uchar(0));
		auto image = QImage(_side, _side, QImage::Format_ARGB32_Premultiplied);
		for (auto level = 0; level != kSnowLevels; ++level) {
			const auto radius = SnowLevelRadius(level, unit) * ratio;
			_reach[size_t(level)] = std::min(int(std::ceil(radius)) + 1, _half);
			for (auto py = 0; py != kSnowPhases; ++py) {
				for (auto px = 0; px != kSnowPhases; ++px) {
					image.fill(Qt::transparent);
					{
						auto q = QPainter(&image);
						q.setRenderHint(QPainter::Antialiasing);
						q.setPen(Qt::NoPen);
						q.setBrush(QColor(255, 255, 255));
						q.drawEllipse(
							QPointF(
								_half + (px + 0.5) / kSnowPhases,
								_half + (py + 0.5) / kSnowPhases),
							radius,
							radius);
					}
					const auto index = (level * kSnowPhases + py) * kSnowPhases
						+ px;
					auto to = _coverage.data()
						+ size_t(index) * size_t(_side) * size_t(_side);
					for (auto y = 0; y != _side; ++y) {
						const auto row = reinterpret_cast<const quint32*>(
							image.constScanLine(y));
						for (auto x = 0; x != _side; ++x) {
							*to++ = uchar(row[x] >> 24);
						}
					}
				}
			}
		}
		_under.assign(flakes.size() * size_t(_side) * size_t(_side), quint32(0));
		forget();
	}

	struct Place {
		QRect rect;
		QPoint origin;
		int sprite = 0;
		int alpha = 0;
	};

	// Where the flake is now: its square clipped by the widget, the
	// corner of its whole sprite, the sprite and its opacity (of 256).
	[[nodiscard]] Place place(const SnowFlake &flake) const {
		const auto cx = _shift.x()
			+ (flake.x + std::sin(flake.phase) * flake.sway) * _ratio;
		const auto cy = _shift.y() + flake.y * _ratio;
		const auto fx = std::floor(cx);
		const auto fy = std::floor(cy);
		const auto level = SnowLevel(flake.radius, _unit);
		const auto px = std::clamp(int((cx - fx) * kSnowPhases), 0, kSnowPhases - 1);
		const auto py = std::clamp(int((cy - fy) * kSnowPhases), 0, kSnowPhases - 1);
		const auto reach = _reach[size_t(level)];
		auto result = Place();
		result.origin = QPoint(int(fx) - _half, int(fy) - _half);
		result.rect = QRect(
			int(fx) - reach,
			int(fy) - reach,
			2 * reach + 1,
			2 * reach + 1
		).intersected(_bounds);
		result.sprite = (level * kSnowPhases + py) * kSnowPhases + px;
		result.alpha = std::clamp(int(flake.opacity * 256.), 0, 256);
		return result;
	}

	[[nodiscard]] quint32 *pixels(int x, int y) const {
		return reinterpret_cast<quint32*>(_bits + qsizetype(y) * _stride) + x;
	}

	[[nodiscard]] quint32 *kept(size_t index, const SnowFlake &flake, int x, int y) {
		return _under.data()
			+ index * size_t(_side) * size_t(_side)
			+ size_t(y - flake.origin.y()) * size_t(_side)
			+ size_t(x - flake.origin.x());
	}

	// The pixels of the window under a part of the flake are remembered.
	void keep(size_t index, const SnowFlake &flake, QRect part) {
		const auto bytes = size_t(part.width()) * sizeof(quint32);
		for (auto y = part.y(), till = part.y() + part.height(); y != till; ++y) {
			std::memcpy(kept(index, flake, part.x(), y), pixels(part.x(), y), bytes);
		}
	}

	void restore(size_t index, const SnowFlake &flake, QRect part) {
		const auto bytes = size_t(part.width()) * sizeof(quint32);
		for (auto y = part.y(), till = part.y() + part.height(); y != till; ++y) {
			std::memcpy(pixels(part.x(), y), kept(index, flake, part.x(), y), bytes);
		}
	}

	void blend(const SnowFlake &flake, QRect part) {
		const auto sprite = _coverage.data()
			+ size_t(flake.sprite) * size_t(_side) * size_t(_side);
		for (auto y = part.y(), till = part.y() + part.height(); y != till; ++y) {
			auto from = sprite
				+ size_t(y - flake.origin.y()) * size_t(_side)
				+ size_t(part.x() - flake.origin.x());
			auto to = pixels(part.x(), y);
			for (auto x = 0, width = part.width(); x != width; ++x, ++to) {
				const auto cover = (int(*from++) * flake.alpha + 128) >> 8;
				if (!cover) {
					continue;
				}
				const auto value = *to;
				const auto red = int((value >> 16) & 0xFFU);
				const auto green = int((value >> 8) & 0xFFU);
				const auto blue = int(value & 0xFFU);
				*to = 0xFF000000U
					| (quint32(red + (((_red - red) * cover) >> 8)) << 16)
					| (quint32(green + (((_green - green) * cover) >> 8)) << 8)
					| quint32(blue + (((_blue - blue) * cover) >> 8));
			}
		}
	}

	void put(size_t index, SnowFlake &flake, const Place &now) {
		flake.drawn = now.rect;
		flake.origin = now.origin;
		flake.sprite = now.sprite;
		flake.alpha = now.alpha;
		keep(index, flake, flake.drawn);
		blend(flake, flake.drawn);
	}

	void ensureUnder() {
		const auto wanted = flakes.size() * size_t(_side) * size_t(_side);
		if (_under.size() < wanted) {
			_under.resize(wanted, quint32(0));
		}
	}

	// Only the snow is painted: every flake is taken out of the picture
	// and put to its new place.
	void paintFast(const QRegion &clip) {
		ensureUnder();
		stuck = QRegion();
		for (auto i = flakes.size(); i != 0;) {
			auto &flake = flakes[--i];
			flake.erased = false;
			if (flake.drawn.isEmpty()) {
				flake.erased = true;
			} else if (LiveCovers(clip, flake.drawn)) {
				restore(i, flake, flake.drawn);
				flake.erased = true;
			} else {
				stuck += local(flake.drawn);
				flake.asked = true;
			}
		}
		for (auto i = size_t(0), count = flakes.size(); i != count; ++i) {
			auto &flake = flakes[i];
			if (!flake.erased) {
				continue;
			}
			const auto now = place(flake);
			if (LiveCovers(clip, now.rect)) {
				put(i, flake, now);
			} else {
				flake.drawn = QRect();
			}
		}
	}

	// The widgets under the snow were painted again in the clip, the
	// flakes are put over them and remember what is under them now.
	void paintNormal(const QRegion &clip) {
		ensureUnder();
		const auto bounds = clip.boundingRect();
		for (auto i = size_t(0), count = flakes.size(); i != count; ++i) {
			auto &flake = flakes[i];
			const auto now = place(flake);
			const auto asked = std::exchange(flake.asked, false);
			if (!flake.drawn.isEmpty()) {
				const auto moved = (flake.drawn != now.rect)
					|| (flake.origin != now.origin)
					|| (flake.sprite != now.sprite)
					|| (flake.alpha != now.alpha);
				if (moved && (asked || LiveCovers(clip, flake.drawn))) {
					// The repaint took it out of the picture: what was
					// not painted of an asked flake is not seen at all.
					flake.drawn = QRect();
				} else if (flake.drawn.intersects(bounds)) {
					// A moved flake is not painted at its old place, the
					// next step of the snow takes the rest of it out.
					for (const auto &rect : clip) {
						const auto part = rect.intersected(flake.drawn);
						if (!part.isEmpty()) {
							keep(i, flake, part);
							if (!moved) {
								blend(flake, part);
							}
						}
					}
				}
			}
			if (flake.drawn.isEmpty()
				&& now.rect.intersects(bounds)
				&& LiveCovers(clip, now.rect)) {
				put(i, flake, now);
			}
		}
	}

	// A grab of the window or a device that is not its picture.
	void paintPlain(QPainter &p, QColor color) const {
		p.save();
		p.setRenderHint(QPainter::Antialiasing);
		p.setPen(Qt::NoPen);
		p.setBrush(color);
		for (const auto &flake : flakes) {
			const auto x = flake.x + std::sin(flake.phase) * flake.sway;
			p.setOpacity(flake.opacity);
			p.drawEllipse(QPointF(x, flake.y), flake.radius, flake.radius);
		}
		p.restore();
	}

	[[nodiscard]] QRect local(QRect device) const {
		const auto left = (device.x() - _shift.x()) / _ratio;
		const auto top = (device.y() - _shift.y()) / _ratio;
		return QRect(
			left - 1,
			top - 1,
			device.width() / _ratio + 3,
			device.height() / _ratio + 3);
	}

	std::vector<uchar> _coverage;
	std::vector<quint32> _under;
	std::array<int, kSnowLevels> _reach = {};
	QRect _bounds;
	QPoint _shift;
	uchar *_bits = nullptr;
	qsizetype _stride = 0;
	double _unit = 0.;
	int _ratio = 0;
	int _half = 0;
	int _side = 0;
	int _red = 255;
	int _green = 255;
	int _blue = 255;

};

// A step of the snow without a repaint of what lies under it. False:
// the flakes have to be updated as any other widget is.
[[nodiscard]] inline bool SnowFastStep(QWidget *overlay, SnowField &field) {
	const auto window = overlay->window();
	if (field.plain || !PerfWatched(window)) {
		return false;
	} else if (field.rest > 0) {
		--field.rest;
		return false;
	}
	// A picture with the alpha is cleared by the platform before every
	// paint: a paint of the snow alone would leave nothing under it.
	const auto store = window->backingStore();
	const auto device = store ? store->paintDevice() : nullptr;
	if (!device
		|| (device->devType() != QInternal::Image)
		|| (static_cast<QImage*>(device)->format() != QImage::Format_RGB32)) {
		return false;
	}
	switch (LiveAboveOf(overlay)) {
	case LiveAbove::None: break;
	case LiveAbove::Sibling: overlay->raise(); return false;
	case LiveAbove::Parent: return false;
	}
	// What waits for a repaint is painted first: while the snow says it
	// is opaque nothing under it is painted, such a repaint would be lost.
	auto &perf = Perf();
	auto clean = false;
	for (auto i = 0; i != 3; ++i) {
		const auto before = perf.updates;
		QCoreApplication::sendPostedEvents(window, QEvent::UpdateRequest);
		if (perf.updates == before) {
			clean = true;
			break;
		}
	}
	if (!clean || !overlay->isVisible() || !overlay->updatesEnabled()) {
		return false;
	}
	field.fastWanted = true;
	field.fastDone = false;
	perf.snow = true;
	overlay->setAttribute(Qt::WA_OpaquePaintEvent, true);
	overlay->repaint();
	overlay->setAttribute(Qt::WA_OpaquePaintEvent, false);
	perf.snow = false;
	field.fastWanted = false;
	if (field.fastDone) {
		field.failed = 0;
	} else if (++field.failed >= 3) {
		// The window doesn't paint right away (it has an OpenGL child),
		// the snow works as before and tries again in a while.
		field.failed = 0;
		field.rest = 150;
	}
	return field.fastDone;
}

} // namespace Telewhite
