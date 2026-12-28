/*
This file is part of Telewhite, a fork of Telegram Desktop.

For license and copyright information please follow this link:
https://github.com/telegramdesktop/tdesktop/blob/master/LEGAL
*/
#include "telewhite/telewhite_sheet.h"
#include "telewhite/telewhite_snow_layer.h"

#include <cstdio>
#include <cstdlib>
#include <random>

namespace {

void Check(bool ok, const char *what) {
	if (!ok) {
		std::fprintf(stderr, "Failed: %s\n", what);
		std::exit(1);
	}
}

[[nodiscard]] QImage Pattern(QSize size) {
	auto result = QImage(size, QImage::Format_RGB32);
	auto random = std::mt19937(79);
	for (auto y = 0; y != size.height(); ++y) {
		const auto row = reinterpret_cast<QRgb*>(result.scanLine(y));
		for (auto x = 0; x != size.width(); ++x) {
			row[x] = 0xFF000000U | random();
		}
	}
	return result;
}

void CheckAmbient() {
	auto tiny = QImage(2, 1, QImage::Format_ARGB32_Premultiplied);
	tiny.setPixel(0, 0, qRgba(0, 0, 0, 0));
	tiny.setPixel(1, 0, qRgba(128, 40, 4, 128));
	const auto wide = Telewhite::LiquidStretch(tiny, QSize(3, 1), false);
	Check(wide.pixel(1, 0) == qRgba(64, 20, 2, 64), "interpolated alpha");
	Check(wide.pixel(0, 0) == 0, "transparent endpoint");
	for (const auto ratio : { 1, 2 }) {
		const auto size = QSize(542, 943);
		const auto ambient = Telewhite::LiquidAmbient(Pattern(QSize(64, 64)),
			size, ratio, true);
		Check(ambient.size() == size * ratio, "profile dimensions");
		Check(ambient.devicePixelRatio() == ratio, "profile DPR");
		for (auto y = 0; y < ambient.height(); y += 3) {
			const auto line = reinterpret_cast<const QRgb*>(ambient.constScanLine(y));
			for (auto x = 0; x != ambient.width(); ++x) {
				const auto pixel = line[x];
				const auto alpha = qAlpha(pixel);
				Check(alpha < 255 && qRed(pixel) <= alpha
					&& qBlue(pixel) <= alpha && qGreen(pixel) <= alpha, "premultiplied");
			}
		}
	}
}

void CheckReduction() {
	const auto source = Pattern(QSize(91, 83));
	Check(Telewhite::LiveReduce(source, source.rect(), 0).isNull(), "block");
	Check(Telewhite::LiveReduce(source, QRect(-1, 0, 4, 4), 4).isNull(), "bounds");
	for (const auto block : { 1, 3, 4, 8, 12 }) {
		for (auto w = 1; w <= 23; ++w) {
			for (auto h = 1; h <= 23; ++h) {
				const auto area = QRect(3, 5, w, h);
				const auto scaled = Telewhite::LiveReduce(source, area, block);
				Check(scaled.width() == (w + block - 1) / block, "width");
				Check(scaled.height() == (h + block - 1) / block, "height");
				for (auto y = 0; y < h; y += block) {
					for (auto x = 0; x < w; x += block) {
						auto r = 0, g = 0, b = 0, n = 0;
						for (auto j = y; j < std::min(h, y + block); ++j) {
							for (auto i = x; i < std::min(w, x + block); ++i) {
								const auto c = source.pixel(3 + i, 5 + j);
								r += qRed(c);
								g += qGreen(c);
								b += qBlue(c);
								++n;
							}
						}
						const auto mean = [&](int sum) { return (sum + n / 2) / n; };
						Check(scaled.pixel(x / block, y / block)
							== qRgb(mean(r), mean(g), mean(b)), "partial blocks");
					}
				}
			}
		}
	}
}

void CheckFrost() {
	const auto source = Pattern(QSize(1323, 705));
	const auto target = QSize(165, 88);
	const auto image = Telewhite::SheetShrink(source, target);
	for (auto y = 0; y != target.height(); ++y) {
		for (auto x = 0; x != target.width(); ++x) {
			auto r = 0, g = 0, b = 0;
			for (auto j = 0; j != 4; ++j) {
				for (auto i = 0; i != 4; ++i) {
					const auto pixel = source.pixel(
						int((4 * x + i + 0.5) * source.width() / (4 * target.width())),
						int((4 * y + j + 0.5) * source.height() / (4 * target.height())));
					r += qRed(pixel);
					g += qGreen(pixel);
					b += qBlue(pixel);
				}
			}
			Check(image.pixel(x, y) == qRgb(r / 16, g / 16, b / 16), "frost");
		}
	}
	auto &workers = Telewhite::LiquidWorkers();
	const auto threads = workers.maxThreadCount();
	workers.setMaxThreadCount(1);
	const auto frost = Telewhite::SheetFrost(source);
	workers.setMaxThreadCount(4);
	Check(frost.size() == source.size(), "frost size");
	for (auto i = 0; i != 4; ++i) {
		Check(frost == Telewhite::SheetFrost(source), "parallel frost");
	}
	workers.setMaxThreadCount(threads);
}

void CheckSheet() {
	const auto outer = QSize(524, 336);
	auto frost = Pattern(outer);
	for (const auto dark : { false, true }) {
		for (const auto ratio : { 1., 1.5, 2. }) {
			const auto render = [&](QRect rect, double tint, double shine, int blur) {
				return Telewhite::SheetGlass(
					frost,
					rect,
					outer,
					ratio,
					18.,
					dark ? QColor(26, 30, 43) : QColor(250, 250, 251),
					dark,
					1.,
					tint,
					shine,
					blur);
			};
			const auto rect = QRect(8, 8, 274, 320);
			const auto glass = render(rect, 0.72, 1., 9);
			Check(glass.size() == rect.size() * ratio, "glass size");
			Check(glass.devicePixelRatio() == ratio, "pixel ratio");
			Check(!qAlpha(glass.pixel(0, 0)), "clear corner");
			Check(qAlpha(glass.pixel(glass.rect().center())) == 255, "solid middle");
			Check(glass != render(rect, 0.95, 1., 9), "tint");
			Check(glass != render(rect, 0.72, 0., 9), "shine");
			Check(glass != render(rect, 0.72, 1., 2), "blur");
			Check(render(QRect(), 0.72, 1., 9).isNull(), "empty sheet");
			Check(!render(QRect(0, 0, 7, 5), 0.72, 1., 9).isNull(), "small sheet");
		}
	}
	frost.fill(Qt::white);
	const auto bright = Telewhite::SheetGlass(
		frost, QRect(0, 0, 100, 100), outer, 1., 18.,
		QColor(27, 30, 40), true, 1., 0.30, 2., 9);
	Check(qGray(bright.pixel(50, 50)) < 120, "text over white wallpaper");
	frost = QImage();
	Check(!Telewhite::SheetGlass(
		frost, QRect(0, 0, 100, 100), outer, 1., 18.,
		Qt::black, true, 1., 0.72, 1., 9).isNull(), "no backdrop");
}

#ifdef Q_OS_WIN
void CheckWorker() {
	const auto owner = CreateWindowExW(
		WS_EX_TOOLWINDOW, L"STATIC", L"", WS_POPUP, -32000, -32000,
		200, 150, nullptr, nullptr, GetModuleHandleW(nullptr), nullptr);
	Check(owner != nullptr, "owner");
	auto layer = Telewhite::SnowLayer();
	for (auto i = 0; i != 8; ++i) {
		Check(layer.start(owner), "start");
		layer.place(0, 0, 200, 150);
		layer.setLook(i % 4, i % 4, 0xFFFFFFU, 1000);
		if (i % 2) {
			layer.setShown(true);
			Sleep(30);
			layer.setLook(3, 2, 0x8060FFU, 2000);
			layer.place(0, 0, 140, 80);
			layer.setShown(false);
			Sleep(25);
			layer.setShown(true);
		}
		layer.stop();
		Check(layer.owner() == nullptr, "stop");
	}
	DestroyWindow(owner);
}
#endif // Q_OS_WIN

} // namespace

int main() {
	CheckAmbient();
	CheckReduction();
	CheckFrost();
	CheckSheet();
#ifdef Q_OS_WIN
	CheckWorker();
#endif // Q_OS_WIN
	std::puts("Telewhite effects OK");
}
