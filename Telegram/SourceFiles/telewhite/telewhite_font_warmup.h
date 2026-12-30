/*
This file is part of Telewhite, a fork of Telegram Desktop.

For license and copyright information please follow this link:
https://github.com/telegramdesktop/tdesktop/blob/master/LEGAL
*/
#pragma once

#include <QtCore/QTimer>
#include <QtGui/QFont>
#include <QtGui/QGuiApplication>
#include <QtGui/QImage>
#include <QtGui/QPainter>

#include <algorithm>
#include <array>

namespace Telewhite {

class DialogFontWarmup final {
public:
	DialogFontWarmup(
		const QFont &regular,
		const QFont &bold,
		const QFont &date,
		const QFont &peerName,
		int ratio)
	: _fonts{ regular, bold, peerName, date }
	, _ratio(ratio) {
	}

	[[nodiscard]] bool step() {
		static constexpr auto samples = std::array{
			u"еаоиртнсвлкмдпу",
			u"0123456789:.,",
			u"ПАСМДВКНОЕИТ",
			u"яьызчбгхшюжцщэ",
			u"БГУЗРЛЧХФЯЁЙ",
			u"йёфъ!?-…•/()",
			u"etaoinshrdlucm",
			u"wfgypbvkjxqz",
			u"ABCDEFGHIJKLM",
			u"NOPQRSTUVWXYZ",
			u"→←✓★☆♡",
			u"中文",
			u"مرحبا",
			u"한글",
			u"שלום",
			u"हिन्दी",
			u"𝒜𝓑 𝔗 𝕮 ℳ",
			u"⛧ ☣ ֍",
		};
		constexpr auto count = int(samples.size()) * 3 + 1;
		if (_index >= count) {
			return false;
		}
		const auto index = _index++;
		const auto date = (index == 3);
		const auto part = index - (index > 3 ? 1 : 0);
		const auto &font = _fonts[date ? 3 : (part % 3)];
		const auto text = QString::fromUtf16(samples[date ? 1 : (part / 3)]);
		const auto height = std::max(font.pixelSize() * 2, 32);
		auto image = QImage(
			height * 9 * _ratio,
			height * _ratio,
			QImage::Format_RGB32);
		image.setDevicePixelRatio(_ratio);
		image.fill(Qt::black);
		auto p = QPainter(&image);
		p.setFont(font);
		p.setPen(Qt::white);
		p.drawText(QPoint(0, height * 3 / 4), text);
		return _index < count;
	}

private:
	std::array<QFont, 4> _fonts;
	int _ratio = 1;
	int _index = 0;

};

inline void WarmDialogFonts(
		const QFont &regular,
		const QFont &bold,
		const QFont &date,
		const QFont &peerName,
		int ratio) {
	// Windows caches glyphs on the drawing thread. Use one short run per
	// tick, with the user's font and device ratio, while the app is active.
	const auto timer = new QTimer(qGuiApp);
	timer->setInterval(16);
	QObject::connect(timer, &QTimer::timeout, timer, [
		timer,
		warm = DialogFontWarmup(regular, bold, date, peerName, ratio)
	]() mutable {
		if (QGuiApplication::mouseButtons() != Qt::NoButton) {
			return;
		}
		if (!warm.step()) {
			timer->stop();
			timer->deleteLater();
		}
	});
	const auto activate = [=](Qt::ApplicationState state) {
		if (state == Qt::ApplicationActive) {
			timer->start();
		} else {
			timer->stop();
		}
	};
	QObject::connect(
		qGuiApp,
		&QGuiApplication::applicationStateChanged,
		timer,
		activate);
	activate(QGuiApplication::applicationState());
}

} // namespace Telewhite
