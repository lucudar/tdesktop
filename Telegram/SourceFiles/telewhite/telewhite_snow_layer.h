/*
This file is part of Telewhite, a fork of Telegram Desktop.

For license and copyright information please follow this link:
https://github.com/telegramdesktop/tdesktop/blob/master/LEGAL
*/
#pragma once

// Batch 65: the snow of the whole window lives in its own transparent
// window over the main one and is drawn by its own thread. The main
// thread only moves that window together with the main one, a frame of
// the snow costs it nothing whatever the density and the speed are.
//
// Batch 67: a frame was made after a plain wait of 33 ms, that wait is
// rounded up by the system to 47 ms when nothing asks for an exact
// clock: 21-30 frames a second came out. The frames are paced by an
// exact timer now and follow the rate of the screen: 60 a second on
// the screens of 60, 120 and 240 Hz, 72 on 144 Hz.

#include <QtCore/QtGlobal>

#ifdef Q_OS_WIN

#include <windows.h>

#ifndef CREATE_WAITABLE_TIMER_HIGH_RESOLUTION
#define CREATE_WAITABLE_TIMER_HIGH_RESOLUTION 0x00000002
#endif // CREATE_WAITABLE_TIMER_HIGH_RESOLUTION

#include <algorithm>
#include <atomic>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <random>
#include <thread>
#include <vector>

namespace Telewhite {

class SnowLayer final {
public:
	SnowLayer() = default;
	SnowLayer(const SnowLayer &other) = delete;
	SnowLayer &operator=(const SnowLayer &other) = delete;
	~SnowLayer() {
		stop();
	}

	[[nodiscard]] bool start(HWND owner) {
		if (_window || !owner) {
			return false;
		}
		static const auto kClass = L"TelewhiteSnowLayer";
		static auto registered = false;
		const auto instance = GetModuleHandleW(nullptr);
		if (!registered) {
			auto description = WNDCLASSEXW();
			description.cbSize = sizeof(description);
			description.lpfnWndProc = DefWindowProcW;
			description.hInstance = instance;
			description.lpszClassName = kClass;
			registered = (RegisterClassExW(&description) != 0)
				|| (GetLastError() == ERROR_CLASS_ALREADY_EXISTS);
			if (!registered) {
				return false;
			}
		}
		_window = CreateWindowExW(
			WS_EX_LAYERED
				| WS_EX_TRANSPARENT
				| WS_EX_NOACTIVATE
				| WS_EX_TOOLWINDOW,
			kClass,
			L"",
			WS_POPUP,
			0,
			0,
			1,
			1,
			owner,
			nullptr,
			instance,
			nullptr);
		if (!_window) {
			return false;
		}
		_wake = CreateEventW(nullptr, TRUE, FALSE, nullptr);
		_done = CreateEventW(nullptr, TRUE, FALSE, nullptr);
		_visible = CreateEventW(nullptr, TRUE, FALSE, nullptr);
		if (!_wake || !_done || !_visible) {
			closeAll();
			return false;
		}
		_owner = owner;
		_thread = std::thread([this] {
			run();
			SetEvent(_done);
		});
		return true;
	}

	void stop() {
		if (_thread.joinable()) {
			SetEvent(_wake);
			// A call of the thread to this window may wait for this
			// thread: the sent messages are served while it finishes.
			while (MsgWaitForMultipleObjects(
					1,
					&_done,
					FALSE,
					INFINITE,
					QS_SENDMESSAGE) == (WAIT_OBJECT_0 + 1)) {
				auto message = MSG();
				PeekMessageW(
					&message,
					nullptr,
					0,
					0,
					PM_NOREMOVE | (QS_SENDMESSAGE << 16));
			}
			_thread.join();
		}
		closeAll();
	}

	[[nodiscard]] HWND owner() const {
		return _owner;
	}

	// The place in the client area of the owner, in device pixels.
	void place(int left, int top, int width, int height) {
		if (!_window || !_owner || width <= 0 || height <= 0) {
			return;
		}
		auto point = POINT{ LONG(left), LONG(top) };
		if (!ClientToScreen(_owner, &point)) {
			return;
		}
		auto now = RECT();
		if (GetWindowRect(_window, &now)
			&& (now.left == point.x)
			&& (now.top == point.y)
			&& ((now.right - now.left) == LONG(width))
			&& ((now.bottom - now.top) == LONG(height))) {
			return;
		}
		SetWindowPos(
			_window,
			nullptr,
			int(point.x),
			int(point.y),
			width,
			height,
			SWP_NOACTIVATE | SWP_NOZORDER | SWP_NOOWNERZORDER);
	}

	void setShown(bool shown) {
		if (!_window) {
			return;
		}
		if (!shown) {
			ResetEvent(_visible);
		}
		if ((IsWindowVisible(_window) != FALSE) != shown) {
			ShowWindow(_window, shown ? SW_SHOWNOACTIVATE : SW_HIDE);
		}
		if (shown) {
			SetEvent(_visible);
		}
	}

	// density, speed: 0 .. 3; color: 0xRRGGBB; unit: device pixels in
	// a pixel of the 100% scale, multiplied by 1000.
	void setLook(int density, int speed, std::uint32_t color, int unit) {
		_density = std::clamp(density, 0, 3);
		_speed = std::clamp(speed, 0, 3);
		_color = color;
		_unit = std::clamp(unit, 500, 8000);
	}

private:
	struct Flake {
		double x = 0.;
		double y = 0.;
		double radius = 0.;
		double speed = 0.;
		double sway = 0.;
		double phase = 0.;
		double opacity = 0.;
	};
	struct Canvas {
		HDC dc = nullptr;
		HBITMAP bitmap = nullptr;
		HGDIOBJ was = nullptr;
		std::uint32_t *bits = nullptr;
		int width = 0;
		int height = 0;
	};

	void closeAll() {
		if (_window) {
			DestroyWindow(_window);
			_window = nullptr;
		}
		if (_wake) {
			CloseHandle(_wake);
			_wake = nullptr;
		}
		if (_visible) {
			CloseHandle(_visible);
			_visible = nullptr;
		}
		if (_done) {
			CloseHandle(_done);
			_done = nullptr;
		}
		_owner = nullptr;
	}

	static void Free(Canvas &canvas) {
		if (canvas.bitmap) {
			SelectObject(canvas.dc, canvas.was);
			DeleteObject(canvas.bitmap);
		}
		canvas.bitmap = nullptr;
		canvas.was = nullptr;
		canvas.bits = nullptr;
		canvas.width = 0;
		canvas.height = 0;
	}

	[[nodiscard]] static bool Resize(Canvas &canvas, int width, int height) {
		Free(canvas);
		auto info = BITMAPINFO();
		info.bmiHeader.biSize = sizeof(info.bmiHeader);
		info.bmiHeader.biWidth = width;
		info.bmiHeader.biHeight = -height;
		info.bmiHeader.biPlanes = 1;
		info.bmiHeader.biBitCount = 32;
		info.bmiHeader.biCompression = BI_RGB;
		auto bits = (void*)(nullptr);
		canvas.bitmap = CreateDIBSection(
			canvas.dc,
			&info,
			DIB_RGB_COLORS,
			&bits,
			nullptr,
			0);
		if (!canvas.bitmap || !bits) {
			if (canvas.bitmap) {
				DeleteObject(canvas.bitmap);
				canvas.bitmap = nullptr;
			}
			return false;
		}
		canvas.was = SelectObject(canvas.dc, canvas.bitmap);
		canvas.bits = static_cast<std::uint32_t*>(bits);
		canvas.width = width;
		canvas.height = height;
		return true;
	}

	template <typename Random>
	static void Respawn(
			Flake &flake,
			Random &random,
			double unit,
			int width,
			int height,
			bool anywhere) {
		auto value = std::uniform_real_distribution<double>(0., 1.);
		const auto depth = value(random);
		flake.radius = (1.2 + depth * depth * 2.3) * unit;
		flake.x = value(random) * width;
		flake.y = anywhere
			? (value(random) * height)
			: -(flake.radius * 2. + value(random) * 20. * unit);
		flake.speed = (18. + value(random) * 38.)
			* unit
			* (flake.radius / unit);
		flake.sway = (6. + value(random) * 18.) * unit;
		flake.phase = value(random) * 6.2831853;
		flake.opacity = 0.28 + depth * 0.32 + value(random) * 0.2;
	}

	[[nodiscard]] static RECT Draw(
			const Canvas &canvas,
			const Flake &flake,
			std::uint32_t color) {
		const auto cx = flake.x + std::sin(flake.phase) * flake.sway;
		const auto cy = flake.y;
		const auto reach = flake.radius + 0.5;
		const auto inner = (std::max)(flake.radius - 0.5, 0.);
		const auto opacity = flake.opacity * 255.;
		const auto solid = int(opacity + 0.5);
		const auto left = (std::max)(int(std::floor(cx - reach)), 0);
		const auto top = (std::max)(int(std::floor(cy - reach)), 0);
		const auto right = (std::min)(
			int(std::ceil(cx + reach)),
			canvas.width - 1);
		const auto bottom = (std::min)(
			int(std::ceil(cy + reach)),
			canvas.height - 1);
		auto result = RECT();
		if (left > right || top > bottom) {
			return result;
		}
		result.left = left;
		result.top = top;
		result.right = right + 1;
		result.bottom = bottom + 1;
		const auto red = int((color >> 16) & 0xFFU);
		const auto green = int((color >> 8) & 0xFFU);
		const auto blue = int(color & 0xFFU);
		for (auto y = top; y <= bottom; ++y) {
			const auto line = canvas.bits
				+ std::size_t(y) * std::size_t(canvas.width);
			const auto dy = (y + 0.5) - cy;
			for (auto x = left; x <= right; ++x) {
				const auto dx = (x + 0.5) - cx;
				const auto squared = dx * dx + dy * dy;
				if (squared >= reach * reach) {
					continue;
				}
				const auto alpha = (squared <= inner * inner)
					? solid
					: int((reach - std::sqrt(squared)) * opacity + 0.5);
				if (alpha <= 0) {
					continue;
				}
				const auto now = line[x];
				if (!now && color == 0xFFFFFFU) {
					line[x] = std::uint32_t(alpha) * 0x01010101U;
					continue;
				}
				const auto rest = 255 - alpha;
				const auto a = alpha + int((now >> 24) & 0xFFU) * rest / 255;
				const auto r = red * alpha / 255
					+ int((now >> 16) & 0xFFU) * rest / 255;
				const auto g = green * alpha / 255
					+ int((now >> 8) & 0xFFU) * rest / 255;
				const auto b = blue * alpha / 255
					+ int(now & 0xFFU) * rest / 255;
				line[x] = (std::uint32_t((std::min)(a, 255)) << 24)
					| (std::uint32_t((std::min)(r, 255)) << 16)
					| (std::uint32_t((std::min)(g, 255)) << 8)
					| std::uint32_t((std::min)(b, 255));
			}
		}
		return result;
	}

	static void Clear(const Canvas &canvas, const RECT &rect) {
		const auto count = std::size_t(rect.right - rect.left);
		for (auto y = int(rect.top); y < int(rect.bottom); ++y) {
			std::fill_n(
				canvas.bits
					+ std::size_t(y) * std::size_t(canvas.width)
					+ std::size_t(rect.left),
				count,
				std::uint32_t(0));
		}
	}

	// The time of a frame in milliseconds: every frame of the screen
	// or every second, third and so on, not more than 75 a second.
	[[nodiscard]] static double FramePeriod(HWND owner) {
		auto rate = 60;
		const auto monitor = MonitorFromWindow(
			owner,
			MONITOR_DEFAULTTONEAREST);
		auto info = MONITORINFOEXW();
		info.cbSize = static_cast<DWORD>(sizeof(info));
		auto mode = DEVMODEW();
		mode.dmSize = static_cast<WORD>(sizeof(mode));
		if (monitor
			&& GetMonitorInfoW(monitor, &info)
			&& EnumDisplaySettingsW(
				info.szDevice,
				ENUM_CURRENT_SETTINGS,
				&mode)
			&& (mode.dmDisplayFrequency > 1)) {
			rate = int(mode.dmDisplayFrequency);
		}
		rate = std::clamp(rate, 30, 480);
		const auto each = (rate + 74) / 75;
		return (1000. * each) / rate;
	}

	// Waits for the time in milliseconds or for the stop, true when
	// it is the stop.
	[[nodiscard]] bool pause(HANDLE timer, double delay) const {
		if (delay < 0.5) {
			return WaitForSingleObject(_wake, 0) != WAIT_TIMEOUT;
		} else if (timer) {
			auto due = LARGE_INTEGER();
			due.QuadPart = -static_cast<LONGLONG>(delay * 10000.);
			if (SetWaitableTimer(timer, &due, 0, nullptr, nullptr, FALSE)) {
				const HANDLE handles[2] = { _wake, timer };
				const auto result = WaitForMultipleObjects(
					2,
					handles,
					FALSE,
					static_cast<DWORD>(delay) + 200);
				return (result != (WAIT_OBJECT_0 + 1))
					&& (result != WAIT_TIMEOUT);
			}
		}
		return WaitForSingleObject(
			_wake,
			static_cast<DWORD>(delay + 0.5)) != WAIT_TIMEOUT;
	}

	void run() {
		using Clock = std::chrono::steady_clock;
		static constexpr double kPerMegapixel[] = { 45., 90., 160., 260. };
		static constexpr int kMaxCount[] = { 120, 220, 380, 600 };
		static constexpr double kSpeeds[] = { 0.5, 1., 1.6, 2.4 };
		// The least time between two frames and the wait while the
		// window is not seen, in milliseconds.
		constexpr auto kRest = 4.;
		constexpr auto kIdle = 100.;

		auto canvas = Canvas();
		canvas.dc = CreateCompatibleDC(nullptr);
		if (!canvas.dc) {
			return;
		}
		// A plain wait is rounded up to 15.6 ms, this timer is exact.
		// An old system has no such timer: the plain wait is left.
		const auto timer = CreateWaitableTimerExW(
			nullptr,
			nullptr,
			CREATE_WAITABLE_TIMER_HIGH_RESOLUTION,
			TIMER_ALL_ACCESS);
		const auto zero = Clock::now();
		const auto now = [&] {
			return std::chrono::duration<double, std::milli>(
				Clock::now() - zero).count();
		};
		auto random = std::mt19937(std::random_device()());
		auto flakes = std::vector<Flake>();
		auto drawn = std::vector<RECT>();
		auto period = 1000. / 60.;
		auto measured = -10000.;
		auto last = now();
		auto next = last;
		auto scale = 0.;
		const HANDLE ready[] = { _wake, _visible };
		while (!pause(timer, next - now())) {
			if (WaitForSingleObject(_visible, 0) == WAIT_TIMEOUT) {
				if (WaitForMultipleObjects(2, ready, FALSE, INFINITE)
					!= (WAIT_OBJECT_0 + 1)) {
					break;
				}
				last = next = now();
			}
			const auto started = now();
			if (started - measured > 2000.) {
				measured = started;
				period = FramePeriod(_owner);
			}
			auto rect = RECT();
			if (!IsWindow(_owner)
				|| !IsWindowVisible(_window)
				|| IsIconic(_owner)
				|| !GetWindowRect(_window, &rect)) {
				last = started;
				next = started + kIdle;
				continue;
			}
			const auto width = int(rect.right - rect.left);
			const auto height = int(rect.bottom - rect.top);
			if (width < 8 || height < 8) {
				last = started;
				next = started + kIdle;
				continue;
			}
			if ((width != canvas.width) || (height != canvas.height)) {
				drawn.clear();
				if (!Resize(canvas, width, height)) {
					last = started;
					next = started + kIdle;
					continue;
				}
			}
			const auto unit = _unit.load() / 1000.;
			if (scale != unit) {
				scale = unit;
				flakes.clear();
			}
			const auto density = std::clamp(_density.load(), 0, 3);
			const auto speed = kSpeeds[std::clamp(_speed.load(), 0, 3)];
			const auto color = _color.load();
			const auto area = (double(width) * double(height))
				/ (unit * unit * 1000000.);
			const auto count = std::clamp(
				int(area * kPerMegapixel[density]),
				12,
				kMaxCount[density]);
			const auto was = int(flakes.size());
			flakes.resize(std::size_t(count));
			for (auto i = was; i < count; ++i) {
				Respawn(
					flakes[std::size_t(i)],
					random,
					unit,
					width,
					height,
					true);
			}
			const auto dt = std::clamp((started - last) / 1000., 0., 0.1);
			last = started;

			for (const auto &place : drawn) {
				Clear(canvas, place);
			}
			drawn.clear();
			for (auto &flake : flakes) {
				flake.y += flake.speed * dt * speed;
				flake.phase += dt * 1.3 * speed;
				if ((flake.y - flake.radius > height)
					|| (flake.x > width + flake.sway)) {
					Respawn(flake, random, unit, width, height, false);
				}
				const auto place = Draw(canvas, flake, color);
				if (place.right > place.left) {
					drawn.push_back(place);
				}
			}

			auto size = SIZE{ LONG(width), LONG(height) };
			auto source = POINT{ 0, 0 };
			auto blend = BLENDFUNCTION();
			blend.BlendOp = AC_SRC_OVER;
			blend.SourceConstantAlpha = 255;
			blend.AlphaFormat = AC_SRC_ALPHA;
			UpdateLayeredWindow(
				_window,
				nullptr,
				nullptr,
				&size,
				canvas.dc,
				&source,
				0,
				&blend,
				ULW_ALPHA);

			// The next frame is a whole period after the planned time
			// of this one: the frames keep their place between the
			// frames of the screen. A late frame is not caught up.
			next += period;
			const auto finished = now();
			if (next < finished + kRest) {
				next = finished + kRest;
			}
		}
		if (timer) {
			CloseHandle(timer);
		}
		Free(canvas);
		DeleteDC(canvas.dc);
	}

	HWND _window = nullptr;
	HWND _owner = nullptr;
	HANDLE _wake = nullptr;
	HANDLE _done = nullptr;
	HANDLE _visible = nullptr;
	std::thread _thread;
	std::atomic<int> _density = 1;
	std::atomic<int> _speed = 1;
	std::atomic<std::uint32_t> _color = 0xFFFFFFU;
	std::atomic<int> _unit = 1000;

};

} // namespace Telewhite

#endif // Q_OS_WIN
