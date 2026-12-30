/*
This file is part of Telewhite, a fork of Telegram Desktop.

For license and copyright information please follow this link:
https://github.com/telegramdesktop/tdesktop/blob/master/LEGAL
*/
#pragma once

#include "telewhite_live.h"
#include "telewhite_sheet.h"

#include <QtCore/QEvent>
#include <QtCore/QMetaObject>
#include <QtCore/QObject>
#include <QtCore/QVariant>
#include <QtGui/QGuiApplication>
#include <QtGui/QLinearGradient>
#include <QtGui/QPaintEvent>
#include <QtWidgets/QApplication>

#include <functional>

namespace Telewhite {

// Batch 73: a notification on the desktop is a plate of the glass.
//
// Wkn, 12.12.2026: "the notifications in Liquid Glass too, not square".
// A transparent child over the notification cuts the continuous
// corners and paints the rim, as SheetFrame does for a layer.
//
// Sample the Telewhite backing store once. Outside the active window
// use the palette and a soft reflection. A desktop grab waits for the
// compositor on the UI thread, even when the notification is small.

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

// Use a provided image or the part of our own active window under the toast.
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
#endif // Q_OS_WIN
	return QImage();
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
		} else {
			auto p = QPainter(&result);
			auto light = QLinearGradient(0., 0., extent.width(), extent.height());
			const auto dark = look.body.lightnessF() < 0.5;
			light.setColorAt(0., QColor(255, 255, 255, dark ? 12 : 20));
			light.setColorAt(0.6, QColor(255, 255, 255, 0));
			light.setColorAt(1., QColor(25, 30, 60, dark ? 7 : 10));
			p.fillRect(QRect(QPoint(), extent), light);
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
