/*
This file is part of Telewhite, a fork of Telegram Desktop.

For license and copyright information please follow this link:
https://github.com/telegramdesktop/tdesktop/blob/master/LEGAL
*/
#pragma once

#include "telewhite_live.h"
#include "telewhite_sheet.h"

#include <QtCore/QElapsedTimer>
#include <QtCore/QEvent>
#include <QtCore/QMetaObject>
#include <QtCore/QObject>
#include <QtCore/QVariant>
#include <QtGui/QGuiApplication>
#include <QtGui/QLinearGradient>
#include <QtGui/QPaintEvent>
#include <QtGui/QPixmap>
#include <QtGui/QScreen>
#include <QtWidgets/QApplication>

#include <functional>

namespace Telewhite {

// Batch 73: a notification on the desktop is a plate of the glass.
//
// Wkn, 12.12.2026: "the notifications in Liquid Glass too, not square".
// The window of a notification is translucent now. It keeps painting
// itself as it did, but its body is the glass: what was on the screen at
// its place right before it is shown, frosted, under the color of the
// theme. A transparent child over the content cuts the continuous
// corners and paints the rim, as SheetFrame does for a layer.
//
// The picture of the screen is taken once, lives in the memory of the
// plate and goes away with it. So the glass is not live: what moves
// under a shown notification is not seen through it. Without the
// picture the body is solid.

inline constexpr auto kNotifyRadius = 20.;
// How much of the color of the theme is in the glass: the title and the
// text lie right on it and must be read over a white window as well.
inline constexpr auto kNotifyTint = 0.86;

inline constexpr auto kNotifyFrameProperty = "telewhiteNotifyFrame";
// A test gives the picture of the screen itself.
inline constexpr auto kNotifyBackdropProperty = "telewhiteNotifyBackdrop";

struct NotifyFrameStyle {
	QColor body;
	double line = 1.;
	double ratio = 1.;
};

// What a plate under the cursor is covered with.
[[nodiscard]] inline QColor NotifyOverColor(QColor body) {
	return (body.lightnessF() < 0.5)
		? QColor(255, 255, 255, 18)
		: QColor(0, 0, 0, 12);
}

// Batch 77: the picture of the screen took 20-40 ms of the main thread
// for every notification (267 events, 5.5 s in two days of b89, the
// BitBlt of the screen waits for the compositor). Now it is taken from
// the picture of the active main window when the notification lies
// over it, that costs nothing. Otherwise one picture of the screen is
// taken for the column of the notifications and kept for a while: the
// next notifications in that column are cut out of it.
inline constexpr auto kNotifyGrabKeep = qint64(20000);
inline constexpr auto kNotifyGrabColumn = 4;

struct NotifyGrabCache {
	QRect area;
	QImage image;
	qint64 taken = 0;
};

[[nodiscard]] inline NotifyGrabCache &NotifyGrabbed() {
	static auto result = NotifyGrabCache();
	return result;
}

[[nodiscard]] inline qint64 NotifyGrabNow() {
	static auto timer = QElapsedTimer();
	if (!timer.isValid()) {
		timer.start();
	}
	return timer.elapsed();
}

// A part of a picture of "area", the picture may have more pixels.
[[nodiscard]] inline QImage NotifyGrabPart(
		const QImage &image,
		QRect area,
		QRect place) {
	if (image.isNull() || area.isEmpty() || !area.contains(place)) {
		return QImage();
	}
	const auto kx = double(image.width()) / area.width();
	const auto ky = double(image.height()) / area.height();
	const auto part = QRect(
		int(std::lround((place.x() - area.x()) * kx)),
		int(std::lround((place.y() - area.y()) * ky)),
		int(std::lround(place.width() * kx)),
		int(std::lround(place.height() * ky))
	).intersected(image.rect());
	if (part.isEmpty()) {
		return QImage();
	}
	auto result = image.copy(part);
	result.setDevicePixelRatio(1.);
	return result;
}

// What the active main window of Telewhite shows at the place, if the
// whole place lies over it.
[[nodiscard]] inline QImage NotifyFromWindow(
		const QWidget *notification,
		QRect place) {
	if (QGuiApplication::applicationState() != Qt::ApplicationActive) {
		return QImage();
	}
	for (const auto top : QApplication::topLevelWidgets()) {
		if (top == notification
			|| !PerfWatched(top)
			|| !top->isVisible()
			|| top->isMinimized()
			|| !top->isActiveWindow()) {
			continue;
		}
		const auto origin = top->mapToGlobal(QPoint());
		if (!QRect(origin, top->size()).contains(place)) {
			continue;
		}
		const auto view = LiveStoreView(
			top,
			QRect(place.topLeft() - origin, place.size()));
		if (view.isNull()) {
			continue;
		}
		// The view shares the pixels of the window, a copy is kept.
		auto result = view.copy().convertToFormat(
			QImage::Format_ARGB32_Premultiplied);
		result.setDevicePixelRatio(1.);
		return result;
	}
	return QImage();
}

// What is on the screen at the place of a window that is not shown yet,
// in the pixels of the screen.
[[nodiscard]] inline QImage NotifyGrab(const QWidget *window) {
	if (!window) {
		return QImage();
	}
	const auto given = window->property(kNotifyBackdropProperty);
	if (given.isValid()) {
		auto result = given.value<QImage>().convertToFormat(
			QImage::Format_ARGB32_Premultiplied);
		result.setDevicePixelRatio(1.);
		return result;
	}
#ifdef Q_OS_WIN
	const auto place = window->geometry();
	if (place.width() < 32 || place.height() < 32) {
		return QImage();
	}
	const auto started = PerfNow();
	if (auto result = NotifyFromWindow(window, place); !result.isNull()) {
		PerfAdd("nlive", PerfNow() - started);
		return result;
	}
	auto &cache = NotifyGrabbed();
	const auto now = NotifyGrabNow();
	if (!cache.image.isNull() && (now - cache.taken < kNotifyGrabKeep)) {
		auto result = NotifyGrabPart(cache.image, cache.area, place);
		if (!result.isNull()) {
			PerfAdd("nkept", PerfNow() - started);
			return result;
		}
	}
	const auto screen = QGuiApplication::screenAt(place.center());
	if (!screen) {
		return QImage();
	}
	const auto bounds = screen->geometry();
	auto area = place.adjusted(
		0,
		-(kNotifyGrabColumn - 1) * place.height(),
		0,
		0).intersected(bounds);
	if (!area.contains(place)) {
		area = place;
	}
	const auto origin = bounds.topLeft();
	const auto pixmap = screen->grabWindow(
		0,
		area.x() - origin.x(),
		area.y() - origin.y(),
		area.width(),
		area.height());
	if (pixmap.isNull()) {
		return QImage();
	}
	auto picture = pixmap.toImage().convertToFormat(
		QImage::Format_ARGB32_Premultiplied);
	picture.setDevicePixelRatio(1.);
	cache.area = area;
	cache.image = picture;
	cache.taken = now;
	PerfAdd("ngrab", PerfNow() - started);
	return NotifyGrabPart(picture, area, place);
#else // Q_OS_WIN
	return QImage();
#endif // else for Q_OS_WIN
}

class NotifyFrame final : public QWidget {
public:
	// The frame is a child of the window and lives as long as it does.
	// The window has to be translucent.
	static void Install(
			QWidget *window,
			std::function<NotifyFrameStyle()> look) {
		if (window && look && !Find(window)) {
			new NotifyFrame(window, std::move(look));
		}
	}

	// The glass under a part of the window or of a child of it, "area"
	// and the painter are in the coordinates of that widget. False: the
	// window has no frame, the widget fills the part as before.
	[[nodiscard]] static bool PaintBody(
			QWidget *widget,
			QPainter &p,
			QRect area) {
		const auto window = widget ? widget->window() : nullptr;
		const auto frame = Find(window);
		if (!frame) {
			return false;
		}
		const auto &glass = frame->body();
		if (glass.isNull()) {
			return false;
		}
		const auto shift = (widget == window)
			? QPoint()
			: widget->mapTo(window, QPoint());
		p.save();
		p.setClipRect(area, Qt::IntersectClip);
		p.drawImage(QPointF(-shift.x(), -shift.y()), glass);
		p.restore();
		return true;
	}

	// The part "place" of the glass of the window at the start of a
	// picture of its own, the left "fade" pixels of it fade to nothing:
	// what the buttons of a notification lie on over its text.
	[[nodiscard]] static bool PaintBodyFading(
			QWidget *window,
			QPainter &p,
			QRect place,
			int fade) {
		const auto frame = Find(window);
		if (!frame || place.isEmpty()) {
			return false;
		}
		const auto &glass = frame->body();
		if (glass.isNull()) {
			return false;
		}
		const auto whole = QRect(QPoint(), place.size());
		p.save();
		p.setClipRect(whole, Qt::IntersectClip);
		p.drawImage(QPointF(-place.x(), -place.y()), glass);
		if (fade > 0) {
			auto gradient = QLinearGradient(0., 0., double(fade), 0.);
			gradient.setColorAt(0., QColor(0, 0, 0, 0));
			gradient.setColorAt(1., QColor(0, 0, 0, 255));
			p.setCompositionMode(QPainter::CompositionMode_DestinationIn);
			p.fillRect(QRect(0, 0, fade, place.height()), gradient);
		}
		p.restore();
		return true;
	}

protected:
	bool eventFilter(QObject *watched, QEvent *e) override {
		const auto window = parentWidget();
		if (window && watched == window) {
			const auto type = e->type();
			if (type == QEvent::Resize) {
				setGeometry(window->rect());
				raise();
			} else if (type == QEvent::ChildAdded) {
				// The frame stays over the content that comes later.
				QMetaObject::invokeMethod(this, [=] {
					raise();
				}, Qt::QueuedConnection);
			} else if (type == QEvent::Show) {
				// The window is not on the screen yet.
				if (!_grabbed) {
					takePicture();
				}
			}
		}
		return false;
	}

	void paintEvent(QPaintEvent *e) override {
		const auto look = _look();
		const auto shape = QRectF(rect());
		const auto radius = std::min(
			kNotifyRadius * look.line,
			std::min(shape.width(), shape.height()) / 2.);
		// Nothing of the frame is in the middle of the plate.
		const auto edge = int(std::ceil(1.5 * radius)) + 2;
		if (rect().adjusted(edge, edge, -edge, -edge).contains(e->rect())) {
			return;
		}
		const auto outline = LiquidPath(shape, radius);
		auto around = QPainterPath();
		around.addRect(shape);
		around.addPath(outline);
		auto p = QPainter(this);
		p.setRenderHint(QPainter::Antialiasing);
		p.setCompositionMode(QPainter::CompositionMode_DestinationOut);
		p.fillPath(around, QColor(0, 0, 0));
		p.setCompositionMode(QPainter::CompositionMode_SourceOver);
		// The dark line around a light plate would be seen in the cut
		// corners only.
		p.setClipPath(outline);
		auto rim = LiquidLook();
		rim.dark = (look.body.lightnessF() < 0.5);
		LiquidRim(p, shape, radius, rim, look.line);
	}

private:
	NotifyFrame(QWidget *window, std::function<NotifyFrameStyle()> look)
	: QWidget(window)
	, _look(std::move(look)) {
		setAttribute(Qt::WA_TransparentForMouseEvents);
		window->setProperty(
			kNotifyFrameProperty,
			QVariant::fromValue(static_cast<QObject*>(this)));
		window->installEventFilter(this);
		setGeometry(window->rect());
		show();
	}

	[[nodiscard]] static NotifyFrame *Find(const QWidget *window) {
		const auto object = window
			? window->property(kNotifyFrameProperty).value<QObject*>()
			: nullptr;
		return static_cast<NotifyFrame*>(object);
	}

	void takePicture() {
		_grabbed = true;
		const auto window = parentWidget();
		const auto picture = NotifyGrab(window);
		_frost = picture.isNull() ? QImage() : SheetFrost(picture, 8);
		_frostExtent = window ? window->size() : QSize();
		_body = QImage();
	}

	// The glass of the whole plate, opaque: the corners are cut by the
	// frame over the content.
	[[nodiscard]] const QImage &body() {
		const auto window = parentWidget();
		if (!window || window->width() <= 0 || window->height() <= 0) {
			_body = QImage();
			return _body;
		}
		if (!_grabbed && !window->isVisible()) {
			takePicture();
		}
		const auto look = _look();
		const auto extent = window->size();
		const auto color = look.body.rgb();
		if (!_body.isNull()
			&& (_extent == extent)
			&& (_ratio == look.ratio)
			&& (_color == color)) {
			return _body;
		}
		_extent = extent;
		_ratio = look.ratio;
		_color = color;
		auto result = QImage(
			QSize(
				int(std::ceil(extent.width() * look.ratio)),
				int(std::ceil(extent.height() * look.ratio))),
			QImage::Format_ARGB32_Premultiplied);
		result.setDevicePixelRatio(look.ratio);
		result.fill(QColor(color));
		if (!_frost.isNull() && !_frostExtent.isEmpty()) {
			auto p = QPainter(&result);
			p.setRenderHint(QPainter::SmoothPixmapTransform);
			const auto wide = double(extent.width());
			const auto high = double(extent.height());
			const auto taken = std::min(double(_frostExtent.height()), high);
			const auto part = _frost.height() * taken / _frostExtent.height();
			p.drawImage(
				QRectF(0., 0., wide, taken),
				_frost,
				QRectF(0., 0., _frost.width(), part));
			if (high > taken) {
				// The plate has grown down: its last row goes on.
				p.drawImage(
					QRectF(0., taken, wide, high - taken),
					_frost,
					QRectF(0., _frost.height() - 1., _frost.width(), 1.));
			}
			auto tint = QColor(color);
			tint.setAlpha(int(std::lround(255. * kNotifyTint)));
			p.fillRect(QRectF(0., 0., wide, high), tint);
		}
		_body = std::move(result);
		return _body;
	}

	const std::function<NotifyFrameStyle()> _look;

	bool _grabbed = false;
	QImage _frost;
	QSize _frostExtent;

	QImage _body;
	QSize _extent;
	double _ratio = 0.;
	QRgb _color = 0;

};

} // namespace Telewhite
