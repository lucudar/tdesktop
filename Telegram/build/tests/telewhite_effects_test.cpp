/*
This file is part of Telewhite, a fork of Telegram Desktop.

For license and copyright information please follow this link:
https://github.com/telegramdesktop/tdesktop/blob/master/LEGAL
*/
#include "telewhite/telewhite_contrast.h"
#include "telewhite/telewhite_preview.h"
#include "telewhite/telewhite_frame.h"
#include "telewhite/telewhite_notify_frame.h"
#include "telewhite/telewhite_sheet.h"
#include "telewhite/telewhite_surface.h"

#include <QtWidgets/QApplication>
#include "telewhite/telewhite_snow_layer.h"

#include <cstdio>
#include <cstdlib>
#include <random>
#include <thread>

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

void CheckPreview() {
	using Telewhite::SquarePreview;
	Check(SquarePreview({}, 16).isNull(), "null image");
	Check(SquarePreview(Pattern({ 32, 24 }), 0).isNull(), "empty preview");
	Check(SquarePreview(Pattern({ 641, 32 }), 16).isNull(), "wide image");
	Check(SquarePreview(Pattern({ 32, 641 }), 16).isNull(), "tall image");
	const auto thumbnail = Pattern({ 92, 48 });
	const auto scaled = thumbnail.scaled(
		QSize(16, 16),
		Qt::KeepAspectRatioByExpanding,
		Qt::SmoothTransformation);
	const auto original = scaled.copy((scaled.width() - 16) / 2, 0, 16, 16);
	Check(SquarePreview(thumbnail, 16) == original.convertToFormat(
		QImage::Format_ARGB32_Premultiplied), "small image fidelity");
	for (const auto size : { QSize(2048, 512), QSize(512, 2048) }) {
		auto image = QImage(size, QImage::Format_ARGB32);
		image.fill(Qt::red);
		const auto offset = QPoint((size.width() - 512) / 2, (size.height() - 512) / 2);
		{
			auto p = QPainter(&image);
			p.setCompositionMode(QPainter::CompositionMode_Source);
			p.fillRect(QRect(offset, QSize(512, 512)), Qt::transparent);
			p.fillRect(QRect(offset, QSize(256, 512)), QColor(20, 200, 80, 128));
		}
		for (const auto ratio : { 1, 2 }) {
			image.setDevicePixelRatio(ratio);
			const auto key = image.cacheKey();
			const auto square = SquarePreview(image, 16 * ratio);
			Check(square.size() == QSize(16, 16) * ratio, "crop size");
			Check(square.format() == QImage::Format_ARGB32_Premultiplied,
				"premultiplied preview");
			Check(square.pixel(0, 0) == qPremultiply(qRgba(20, 200, 80, 128)),
				"crop transparency");
			Check(square.pixel(square.width() - 1, 0) == 0, "transparent half");
			Check(image.cacheKey() == key, "unchanged source");
		}
	}
	// A regular nearest-neighbour grid can turn fine stripes into wide bands.
	for (const auto format : {
		QImage::Format_RGB32,
		QImage::Format_ARGB32_Premultiplied,
		QImage::Format_ARGB32,
	}) {
		auto image = QImage(2160, 2160, format);
		for (auto y = 0; y != image.height(); ++y) {
			const auto line = reinterpret_cast<QRgb*>(image.scanLine(y));
			for (auto x = 0; x != image.width(); ++x) {
				line[x] = ((x / 3) & 1) ? qRgb(0, 0, 0) : qRgb(255, 255, 255);
			}
		}
		for (const auto side : { 16, 32 }) {
			const auto result = SquarePreview(image, side);
			Check(result == SquarePreview(image, side), "stable photo sample");
			auto error = 0;
			for (auto y = 0; y != side; ++y) {
				for (auto x = 0; x != side; ++x) {
					const auto pixel = result.pixel(x, y);
					Check(qAlpha(pixel) == 255, "opaque preview");
					error += std::abs(qRed(pixel) - 128);
				}
			}
			Check(error < 14 * side * side, "fine stripes in a preview");
		}
	}
}

void CheckSheetWorkers() {
	auto backdrop = Telewhite::LiquidBackdrop();
	backdrop.image = Pattern(QSize(181, 149));
	backdrop.kx = backdrop.ky = 0.125;
	const auto render = [&](int index) {
		const auto ratio = 1. + 0.25 * index;
		const auto size = QSize(281 + index, 527);
		return Telewhite::LiquidFastBody(
			backdrop,
			size * ratio,
			ratio,
			QRectF(QPointF(), QSizeF(size)),
			Telewhite::kSheetRadius,
			QColor(26, 30, 43),
			Telewhite::LiquidLook(),
			1.);
	};
	auto &pool = Telewhite::LiquidWorkers();
	const auto threads = pool.maxThreadCount();
	pool.setMaxThreadCount(1);
	auto expected = std::array<QImage, 5>();
	for (auto i = 0; i != 5; ++i) {
		expected[i] = render(i);
		Check(!expected[i].isNull(), "reference sheet");
	}
	pool.setMaxThreadCount(4);
	const auto compare = [&](int offset) {
		for (auto i = 0; i != 15; ++i) {
			const auto index = (i + offset) % 5;
			Check(render(index) == expected[index], "parallel glass pixels");
		}
	};
	auto other = std::thread(compare, 2);
	compare(0);
	other.join();
	pool.setMaxThreadCount(threads);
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

void CheckSurfaces() {
	using namespace Telewhite;
	const auto bounds = QRect(0, 0, 232, 56);
	const auto dark = QColor(42, 44, 58);
	const auto light = QColor(245, 248, 251);
	for (const auto scale : { 1., 1.25, 1.5, 1.75, 2. }) {
		for (const auto color : { dark, light }) {
			for (const auto role : {
					SurfaceKind::Bar,
					SurfaceKind::Panel,
					SurfaceKind::Row,
					SurfaceKind::Section,
					SurfaceKind::Hint }) {
				const auto surface = GlassSurface(bounds, 6. * scale, role);
				Check(!surface.empty(), "surface path");
				auto dst = QImage(bounds.size() * scale,
					QImage::Format_ARGB32_Premultiplied);
				dst.setDevicePixelRatio(scale);
				dst.fill(Qt::transparent);
				{
					auto p = QPainter(&dst);
					p.setOpacity(0.75);
					p.setClipRect(bounds.adjusted(0, 0, -20, 0));
					const auto before = p.clipRegion();
					surface.paint(p, color);
					surface.clipped(p, [&] { p.fillRect(bounds, Qt::red); });
					Check(p.opacity() == 0.75, "surface opacity");
					Check(p.clipRegion() == before, "surface clip restored");
				}
				Check(!qAlpha(dst.pixel(0, 0)), "no square hover");
				Check(qAlpha(dst.pixel(dst.rect().center())) > 0, "body");
				Check(!qAlpha(dst.pixel(dst.width() - 3, dst.height() / 2)),
					"partial repaint");
			}
		}
	}
	Check(GlassSurface(QRect(0, 0, 1, 1), 6., SurfaceKind::Bar).empty(),
		"tiny bar");
	const auto normal = GlassSurface(bounds, 6., SurfaceKind::Bar).path();
	GlassTuningRef().uiRadius = 4;
	Check(normal != GlassSurface(bounds, 6., SurfaceKind::Bar).path(),
		"explicit rounding");
	GlassTuningRef() = GlassTuning();
	SetGlassUiEnabled(false);
	auto flat = QImage(bounds.size(), QImage::Format_ARGB32_Premultiplied);
	flat.fill(Qt::transparent);
	{
		auto p = QPainter(&flat);
		PaintSectionSurface(p, bounds, 6., Qt::white, dark);
	}
	Check(flat.pixelColor(0, 0) == dark, "no glass with setting off");
}

void CheckBadgeInk() {
	using namespace Telewhite;
	for (auto r = 0; r <= 255; r += 15) {
		for (auto g = 0; g <= 255; g += 15) {
			for (auto b = 0; b <= 255; b += 15) {
				const auto fill = QColor(r, g, b);
				for (const auto ink : { QColor(Qt::white), QColor(Qt::black),
						QColor(190, 245, 50), QColor(140, 160, 122) }) {
					const auto chosen = BadgeInk(ink, fill);
					const auto a = BadgeLuminance(chosen) + 0.05;
					const auto c = BadgeLuminance(fill) + 0.05;
					Check(std::max(a, c) / std::min(a, c) >= 4.5, "badge contrast");
				}
			}
		}
	}
	Check(BadgeInk(Qt::white, QColor(194, 248, 39)) == Qt::black, "lime counter");
	Check(BadgeInk(Qt::white, QColor(60, 35, 122)) == Qt::white, "purple counter");
}

void CheckSettingsRows() {
	using namespace Telewhite;
	auto sheet = QWidget();
	auto row = QWidget(&sheet);
	row.resize(392, 40);
	sheet.setProperty(kSettingsPage, true);
	auto backgrounds = 0;
	auto ripples = 0;
	const auto render = [&](bool dark, double scale, bool over, bool ripple) {
		const auto bg = dark ? QColor(31, 25, 44) : QColor(248, 248, 250);
		const auto ink = dark ? QColor(Qt::white) : QColor(Qt::black);
		auto result = QImage(row.size() * scale, QImage::Format_ARGB32_Premultiplied);
		result.setDevicePixelRatio(scale);
		result.fill(bg);
		auto p = QPainter(&result);
		PaintSettingsRow(p, &row, 6., ink, Qt::blue, over, ripple,
			[&](bool) { ++backgrounds; },
			[&](const QColor *color) {
				++ripples;
				if (color) {
					p.fillRect(row.rect(), Qt::red);
				}
			});
		p.end();
		return result;
	};
	SetGlassUiEnabled(true);
	for (const auto dark : { false, true }) {
		for (const auto scale : { 1., 1.25, 1.5, 1.75, 2. }) {
			const auto idle = render(dark, scale, false, false);
			const auto center = idle.rect().center();
			const auto base = qGray(idle.pixel(center));
			for (const auto shine : { 0., 1., 2. }) {
				GlassTuningRef().shine = shine;
				const auto active = render(dark, scale, true, false);
				const auto mid = qGray(active.pixel(center));
				Check((dark ? mid - base : base - mid) >= 8, "visible feedback");
				for (auto y = 0; y < active.height(); ++y) {
					const auto value = qGray(active.pixel(center.x(), y));
					Check(std::abs(value - base) <= 27, "quiet top reflection");
					Check(active.pixel(0, y) == idle.pixel(0, y), "inset hover");
				}
			}
			const auto pressed = render(dark, scale, false, true);
			Check(pressed.pixelColor(center) == Qt::red, "ripple on release");
			Check(pressed.pixel(0, 0) == idle.pixel(0, 0), "clipped ripple");
			row.setProperty(kNestedRowInset, 26);
			for (const auto rtl : { false, true }) {
				row.setLayoutDirection(rtl ? Qt::RightToLeft : Qt::LeftToRight);
				const auto nested = render(dark, scale, true, true);
				const auto y = center.y();
				for (auto x = 0; x < int(26 * scale); ++x) {
					const auto at = rtl ? nested.width() - 1 - x : x;
					Check(nested.pixel(at, y) == idle.pixel(at, y), "rail bounds");
				}
				Check(nested.pixelColor(center) == Qt::red, "nested ripple");
			}
			row.setLayoutDirection(Qt::LeftToRight);
			row.setProperty(kNestedRowInset, QVariant());
		}
	}
	Check(backgrounds == 0 && ripples == 30, "no idle sheet paint");
	SetGlassUiEnabled(false);
	render(true, 1., true, false);
	Check(backgrounds == 1 && ripples == 31, "classic row callbacks");
	GlassTuningRef() = GlassTuning();
}

void CheckSheetSlides() {
	using namespace Telewhite;
	for (const auto ratio : { 1., 2. }) {
		const auto size = QSize(391, 130);
		auto a = QPixmap(size * ratio);
		auto b = QPixmap(size * ratio);
		a.setDevicePixelRatio(ratio);
		b.setDevicePixelRatio(ratio);
		a.fill(Qt::red);
		b.fill(Qt::blue);
		for (const auto custom : { false, true }) {
			for (auto i = 0; i <= 32; ++i) {
				auto dst = QImage(a.size(), QImage::Format_ARGB32_Premultiplied);
				dst.setDevicePixelRatio(ratio);
				dst.fill(Qt::green);
				auto p = QPainter(&dst);
				p.setClipRect(0, 0, size.width() - 1, size.height());
				const auto clip = p.clipRegion();
				PaintSheetSlide(p, a, b, 8, custom, i / 32.);
				Check(p.opacity() == 1. && p.clipRegion() == clip, "slide state");
				p.end();
				Check(dst.pixelColor(0, 0) == Qt::green, "fixed header corners");
				Check(dst.pixelColor(dst.width() - 1, 34) == Qt::green, "slide clip");
				Check((dst.pixelColor(150, 0) != Qt::green) == custom, "top skip");
				auto right = false;
				for (auto x = 0; x < dst.width() - ratio; ++x) {
					const auto color = dst.pixelColor(x, 34);
					right = right || color == Qt::blue;
					Check(color == (right ? Qt::blue : Qt::red), "one opaque edge");
					if (i == 0 || i == 32) {
						Check(right == (i == 32), "slide endpoints");
					}
				}
			}
		}
	}
}

void CheckNotifyBackdrop() {
	using namespace Telewhite;
	auto toast = QWidget();
	toast.resize(320, 96);
	auto body = QColor(28, 27, 38);
	Check(NotifyGrab(&toast).isNull(), "no desktop capture for a hidden toast");
	NotifyFrame::Install(&toast, [&] {
		return NotifyFrameStyle{ body, 1., 1. };
	});
	const auto paint = [&] {
		auto image = QImage(toast.size(), QImage::Format_ARGB32_Premultiplied);
		image.fill(Qt::transparent);
		auto p = QPainter(&image);
		Check(NotifyFrame::PaintBody(&toast, p, toast.rect()), "toast material");
		p.end();
		return image;
	};
	const auto first = paint();
	Check(first == paint(), "stable toast image");
	Check(first.pixelColor(4, 4) != first.pixelColor(310, 80), "toast reflection");
	Check(qAlpha(first.pixel(100, 50)) == 255, "opaque text backing");
	body = QColor(242, 242, 248);
	Check(first != paint(), "toast palette refresh");
	toast.resize(320, 150);
	Check(qAlpha(paint().pixel(310, 146)) == 255, "expanded toast");
	auto provided = Pattern({ 120, 45 });
	toast.setProperty(kNotifyBackdropProperty, provided);
	Check(NotifyGrab(&toast) == provided.convertToFormat(
		QImage::Format_ARGB32_Premultiplied), "provided backdrop");
}

void CheckPageFrost() {
	using namespace Telewhite;
	auto stack = QWidget();
	auto layer = QWidget(&stack);
	auto page = QWidget(&layer);
	stack.resize(340, 320);
	layer.setGeometry(20, 25, 280, 260);
	page.setGeometry(12, 72, 220, 100);
	SetGlassUiEnabled(true);
	stack.setProperty(kSheetFrostProperty, Pattern({ 42, 40 }));
	auto theme = QColor(37, 42, 61);
	SheetFrame::Install(&layer, [&] {
		return SheetFrameStyle{ QColor(0, 0, 0, 80), theme, 1. };
	}, true);
	const auto render = [&](QRect clip, bool expected) {
		auto dst = QImage(page.size(), QImage::Format_ARGB32_Premultiplied);
		dst.fill(Qt::transparent);
		auto p = QPainter(&dst);
		Check(SheetFrame::PaintUnder(&page, p, clip) == expected, "page frost");
		Check(p.transform().isIdentity(), "page transform restored");
		p.end();
		return dst;
	};
	// Header, content and bottom padding must be slices of the same
	// image, including the corners when the window is short.
	for (const auto h : { 123, 302 }) {
		stack.resize(480, 410);
		layer.setGeometry(30, 30, 392, h);
		page.setGeometry(0, 56, 392, h - 64);
		auto whole = QImage(layer.size(), QImage::Format_ARGB32_Premultiplied);
		whole.fill(Qt::transparent);
		auto parts = whole.copy();
		{
			auto p = QPainter(&whole);
			Check(SheetFrame::PaintBody(&layer, p, layer.rect(), true), "full frame");
		}
		{
			auto p = QPainter(&parts);
			Check(SheetFrame::PaintBody(&layer, p, QRect(0, 0, 392, 56), true),
				"header paint");
			p.drawImage(page.pos(), render(page.rect(), true));
			Check(SheetFrame::PaintBody(&layer, p, QRect(0, h - 8, 392, 8), true),
				"footer paint");
		}
		Check(whole == parts, "continuous footer and header");
	}
	stack.resize(340, 320);
	layer.setGeometry(20, 20, 295, 265);
	page.setGeometry(0, 42, 218, 125);
	const auto full = render(page.rect(), true);
	const auto clip = QRect(20, 20, 100, 40);
	const auto part = render(clip, true);
	Check(!qAlpha(part.pixel(0, 0)), "outside page clip");
	Check(full.copy(clip) == part.copy(clip), "stable page coordinates");
	page.move(16, 75);
	Check(full != render(page.rect(), true), "page translation");
	theme = QColor(245, 248, 252);
	const auto light = render(page.rect(), true);
	Check(full != light, "palette change");
	page.move(36, 105);
	const auto shifted = render(page.rect(), true);
	Check(light != shifted, "backdrop visible in light theme");
	GlassTuningRef().tint = 0.45;
	++GlassTuningRef().revision;
	Check(shifted != render(page.rect(), true), "refresh on tint change");
	page.move(0, 0);
	const auto rounded = render(page.rect(), true);
	GlassTuningRef().uiRadius = 6;
	++GlassTuningRef().revision;
	Check(rounded != render(page.rect(), true), "refresh on radius change");
	GlassTuningRef() = GlassTuning();
	stack.setProperty(kSheetFrostProperty, QImage());
	render(page.rect(), false);
	stack.setProperty(kSheetFrostProperty, Pattern({ 42, 40 }));
	SetGlassUiEnabled(false);
	render(page.rect(), false);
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

int main(int argc, char **argv) {
	const auto app = QApplication(argc, argv);
	CheckSurfaces();
	CheckBadgeInk();
	CheckSettingsRows();
	CheckSheetSlides();
	CheckPageFrost();
	{
		using namespace Telewhite;
		const auto place = QRect(20, 20, 300, 240);
		const auto outline = LiquidPath(QRectF(0., 0., 300., 240.), 24.);
		const auto body = QColor(26, 34, 17);
		const auto modal = SheetFrameBody(Pattern({ 40, 35 }), place,
			{ 360, 300 }, 1., outline, { Qt::black, body, 1. }, true);
		Check(modal.pixelColor(150, 100) == body, "modal hides text below");
		Check(modal.pixelColor(0, 0).alpha() == 0, "modal rounded corners");
	}
	CheckNotifyBackdrop();
	CheckAmbient();
	CheckReduction();
	CheckFrost();
	CheckPreview();
	CheckSheet();
	CheckSheetWorkers();
#ifdef Q_OS_WIN
	CheckWorker();
#endif // Q_OS_WIN
	std::puts("Telewhite effects OK");
}
