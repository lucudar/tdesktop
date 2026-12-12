/*
This file is part of Telewhite, a fork of Telegram Desktop.

For license and copyright information please follow this link:
https://github.com/telegramdesktop/tdesktop/blob/master/LEGAL
*/
#pragma once

// Batch 60: what the main thread does while an event takes long.
//
// The file of the frames says that a click took 200 ms, not what the
// click did. A thread on the side looks every few milliseconds whether
// the event that the main thread handles is a long one. If it is, the
// main thread is stopped for a moment, its registers and a part of its
// stack are copied, the thread goes on, and the stack is walked by the
// copy. The places go to telewhite_stalls.txt next to the file of the
// frames as offsets in Telewhite.exe, the linker map of the build turns
// them into the names of the functions (build/telewhite_symbolize.py).
//
// Between the stop and the start of the main thread nothing is
// allocated and no lock is taken: the stopped thread may hold any of
// them.

#include "telewhite/telewhite_live.h"

#if defined Q_OS_WIN && defined _M_X64

#include <windows.h>

#include <atomic>
#include <cstring>
#include <mutex>
#include <thread>
#include <typeinfo>
#include <vector>

#include <QtCore/QDateTime>
#include <QtCore/QFile>

namespace Telewhite {

constexpr auto kStallFrames = 72;
constexpr auto kStallSamples = 48;
constexpr auto kStallOfEvent = 40;
constexpr auto kStallCopy = DWORD64(256) * 1024;
constexpr auto kStallStackMax = DWORD64(64) * 1024 * 1024;
constexpr auto kStallFileMax = qint64(1024) * 1024;

struct StallSample {
	quint32 serial = 0;
	int ms = 0;
	int count = 0;
	DWORD64 frames[kStallFrames] = { 0 };
};

struct StallState {
	// Written by the main thread, read by the watching one.
	std::atomic<qint64> started = 0;
	std::atomic<quint32> serial = 0;
	std::atomic<DWORD64> limit = 0;

	// Set once before the watching thread starts.
	HANDLE thread = nullptr;
	DWORD64 stackBase = 0;
	DWORD64 exeBase = 0;
	DWORD64 exeEnd = 0;
	DWORD64 *copy = nullptr;
	qint64 perMs = 1;

	std::mutex mutex;
	StallSample samples[kStallSamples];
	int next = 0;

	// The main thread only.
	bool running = false;
	bool failed = false;
	bool headerWritten = false;
	int depth = 0;
	QString path;
};

[[nodiscard]] inline StallState &Stall() {
	// Never destroyed: the watching thread lives till the process ends.
	static const auto result = new StallState();
	return *result;
}

[[nodiscard]] inline qint64 StallNow() {
	LARGE_INTEGER value;
	value.QuadPart = 0;
	QueryPerformanceCounter(&value);
	return qint64(value.QuadPart);
}

// Only plain data here: a fault of a broken stack is caught.
inline int StallUnwind(
		CONTEXT *context,
		DWORD64 low,
		DWORD64 high,
		DWORD64 stop,
		DWORD64 *frames,
		int limit) {
	auto count = 0;
	__try {
		while (count < limit && context->Rip) {
			const auto pc = DWORD64(context->Rip);
			const auto sp = DWORD64(context->Rsp);
			if ((sp < low) || (sp + 8 > high) || (sp > stop) || (sp & 7)) {
				break;
			}
			frames[count] = pc;
			++count;
			DWORD64 base = 0;
			const auto entry = RtlLookupFunctionEntry(pc, &base, nullptr);
			if (entry) {
				PVOID handlerData = nullptr;
				DWORD64 establisherFrame = 0;
				RtlVirtualUnwind(
					UNW_FLAG_NHANDLER,
					base,
					pc,
					entry,
					context,
					&handlerData,
					&establisherFrame,
					nullptr);
			} else {
				context->Rip = *reinterpret_cast<const DWORD64*>(sp);
				context->Rsp = sp + 8;
			}
			if (DWORD64(context->Rip) == pc && DWORD64(context->Rsp) == sp) {
				break;
			}
		}
	} __except (EXCEPTION_EXECUTE_HANDLER) {
	}
	return count;
}

// The places of the main thread right now, from the innermost one.
inline int StallCapture(StallState *state, DWORD64 limit, DWORD64 *frames) {
	CONTEXT context;
	memset(&context, 0, sizeof(context));
	context.ContextFlags = CONTEXT_CONTROL | CONTEXT_INTEGER;
	auto bottom = DWORD64(0);
	auto size = DWORD64(0);
	if (SuspendThread(state->thread) == DWORD(-1)) {
		return 0;
	}
	if (GetThreadContext(state->thread, &context)) {
		bottom = DWORD64(context.Rsp);
		if (!(bottom & 7)
			&& (bottom < state->stackBase)
			&& (state->stackBase - bottom < kStallStackMax)) {
			size = state->stackBase - bottom;
			if (size > kStallCopy) {
				size = kStallCopy;
			}
			memcpy(
				state->copy,
				reinterpret_cast<const void*>(bottom),
				size_t(size));
		}
	}
	ResumeThread(state->thread);
	if (!size) {
		return 0;
	}

	// The copy is walked as if it was the stack: what points into the
	// copied part of the stack points into the copy now.
	const auto top = bottom + size;
	const auto low = reinterpret_cast<DWORD64>(state->copy);
	const auto delta = low - bottom;
	const auto words = size / 8;
	for (auto i = DWORD64(0); i != words; ++i) {
		const auto value = state->copy[i];
		if ((value >= bottom) && (value < top)) {
			state->copy[i] = value + delta;
		}
	}
	const auto moved = [&](DWORD64 value) {
		return ((value >= bottom) && (value < top))
			? (value + delta)
			: value;
	};
	context.Rsp = moved(context.Rsp);
	context.Rbp = moved(context.Rbp);
	context.Rbx = moved(context.Rbx);
	context.Rsi = moved(context.Rsi);
	context.Rdi = moved(context.Rdi);
	context.R12 = moved(context.R12);
	context.R13 = moved(context.R13);
	context.R14 = moved(context.R14);
	context.R15 = moved(context.R15);
	const auto stop = ((limit >= bottom) && (limit < top))
		? (limit + delta)
		: (low + size);
	return StallUnwind(
		&context,
		low,
		low + size,
		stop,
		frames,
		kStallFrames);
}

inline void StallWatch(StallState *state) {
	static StallSample sample;
	auto last = quint32(0);
	auto taken = 0;
	auto after = qint64(0);
	for (;;) {
		Sleep(4);
		const auto started = state->started.load();
		if (!started) {
			continue;
		}
		const auto serial = state->serial.load();
		if (serial != last) {
			last = serial;
			taken = 0;
			after = 12 * state->perMs;
		}
		const auto spent = StallNow() - started;
		if ((spent < after) || (taken >= kStallOfEvent)) {
			continue;
		}
		const auto count = StallCapture(
			state,
			state->limit.load(),
			sample.frames);
		if (!count
			|| (state->started.load() != started)
			|| (state->serial.load() != serial)) {
			continue;
		}
		sample.serial = serial;
		sample.ms = int(spent / state->perMs);
		sample.count = count;
		{
			std::lock_guard<std::mutex> guard(state->mutex);
			state->samples[state->next] = sample;
			state->next = (state->next + 1) % kStallSamples;
		}
		++taken;
		after = spent + ((taken < 24) ? 8 : 32) * state->perMs;
	}
}

// Called by the main thread.
inline void StallStart(StallState &state, const QString &path) {
	state.failed = true;
	if (!DuplicateHandle(
			GetCurrentProcess(),
			GetCurrentThread(),
			GetCurrentProcess(),
			&state.thread,
			THREAD_SUSPEND_RESUME
				| THREAD_GET_CONTEXT
				| THREAD_QUERY_INFORMATION,
			FALSE,
			0)
		|| !state.thread) {
		return;
	}
	const auto tib = reinterpret_cast<const NT_TIB*>(NtCurrentTeb());
	state.stackBase = reinterpret_cast<DWORD64>(tib->StackBase);
	const auto exe = GetModuleHandleW(nullptr);
	if (!exe || !state.stackBase) {
		return;
	}
	const auto dos = reinterpret_cast<const IMAGE_DOS_HEADER*>(exe);
	const auto nt = reinterpret_cast<const IMAGE_NT_HEADERS*>(
		reinterpret_cast<const char*>(exe) + dos->e_lfanew);
	state.exeBase = reinterpret_cast<DWORD64>(exe);
	state.exeEnd = state.exeBase + DWORD64(nt->OptionalHeader.SizeOfImage);
	state.copy = static_cast<DWORD64*>(VirtualAlloc(
		nullptr,
		SIZE_T(kStallCopy),
		MEM_COMMIT | MEM_RESERVE,
		PAGE_READWRITE));
	if (!state.copy) {
		return;
	}
	LARGE_INTEGER frequency;
	frequency.QuadPart = 0;
	QueryPerformanceFrequency(&frequency);
	state.perMs = qint64(frequency.QuadPart / 1000);
	if (state.perMs <= 0) {
		return;
	}
	state.path = path;
	std::thread(StallWatch, &state).detach();
	state.failed = false;
	state.running = true;
}

inline void StallAppendPlace(
		QByteArray &text,
		const StallState &state,
		DWORD64 address) {
	if ((address >= state.exeBase) && (address < state.exeEnd)) {
		text.append(QByteArray::number(
			qulonglong(address - state.exeBase),
			16));
		return;
	}
	HMODULE module = nullptr;
	wchar_t path[MAX_PATH + 1] = { 0 };
	if (GetModuleHandleExW(
			GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS
				| GET_MODULE_HANDLE_EX_FLAG_UNCHANGED_REFCOUNT,
			reinterpret_cast<LPCWSTR>(static_cast<uintptr_t>(address)),
			&module)
		&& module
		&& (GetModuleFileNameW(module, path, MAX_PATH) > 0)) {
		const wchar_t *name = path;
		for (auto i = path; *i; ++i) {
			if (*i == L'\\' || *i == L'/') {
				name = i + 1;
			}
		}
		text.append(QString::fromWCharArray(name).toUtf8());
		text.append('+');
		text.append(QByteArray::number(
			qulonglong(address - reinterpret_cast<DWORD64>(module)),
			16));
	} else {
		text.append("?+");
		text.append(QByteArray::number(qulonglong(address), 16));
	}
}

// Called by the main thread when a long event ends.
inline void StallWrite(
		StallState &state,
		quint32 serial,
		int spentMs,
		const std::type_info *type,
		int event) {
	auto list = std::vector<StallSample>();
	{
		std::lock_guard<std::mutex> guard(state.mutex);
		for (auto i = 0; i != kStallSamples; ++i) {
			const auto &sample = state.samples[
				(state.next + i) % kStallSamples];
			if ((sample.serial == serial)
				&& (sample.count > 0)
				&& (sample.ms <= spentMs)) {
				list.push_back(sample);
			}
		}
	}
	if (list.empty()) {
		return;
	}
	auto text = QByteArray();
	if (!state.headerWritten) {
		state.headerWritten = true;
		text.append("# Telewhite, the stacks of the long events: batch 60."
			" A sample is \"+ms\" and the places from the innermost one:"
			" an offset in Telewhite.exe or module+offset, \"~N\" is the"
			" last N places of the sample before.\n");
	}
	auto name = QByteArray(type ? type->name() : "?");
	name.replace("class ", "");
	name.replace("struct ", "");
	text.append(QDateTime::currentDateTime().toString(
		QStringLiteral("MM-dd HH:mm:ss")).toLatin1());
	text.append(" stall ");
	text.append(QByteArray::number(spentMs));
	text.append(' ');
	text.append(name);
	text.append('/');
	text.append(QByteArray::number(event));
	text.append(" samples ");
	text.append(QByteArray::number(int(list.size())));
	text.append('\n');
	const StallSample *before = nullptr;
	for (const auto &sample : list) {
		auto same = 0;
		if (before) {
			while ((same < sample.count)
				&& (same < before->count)
				&& (sample.frames[sample.count - 1 - same]
					== before->frames[before->count - 1 - same])) {
				++same;
			}
		}
		text.append('+');
		text.append(QByteArray::number(sample.ms));
		for (auto i = 0; i != sample.count - same; ++i) {
			text.append(' ');
			StallAppendPlace(text, state, sample.frames[i]);
		}
		if (same > 0) {
			text.append(" ~");
			text.append(QByteArray::number(same));
		}
		text.append('\n');
		before = &sample;
	}

	auto file = QFile(state.path);
	if (file.size() > kStallFileMax) {
		// Two files: the stacks before this one are kept.
		auto old = state.path;
		old.replace(QStringLiteral(".txt"), QStringLiteral("_old.txt"));
		QFile::remove(old);
		QFile::rename(state.path, old);
	}
	if (file.open(QIODevice::WriteOnly | QIODevice::Append)) {
		file.write(text);
		file.close();
	}
}

class StallScope final {
public:
	StallScope(QObject *receiver, QEvent *e) {
		auto &state = Stall();
		if (!state.running) {
			const auto &path = Perf().path;
			if (state.failed || path.isEmpty()) {
				return;
			}
			auto stalls = path;
			stalls.replace(
				QStringLiteral("telewhite_perf.txt"),
				QStringLiteral("telewhite_stalls.txt"));
			if (stalls == path) {
				state.failed = true;
				return;
			}
			StallStart(state, stalls);
			if (!state.running) {
				return;
			}
		}
		_counted = true;
		if (state.depth++) {
			return;
		}
		_armed = true;
		_type = receiver ? &typeid(*receiver) : nullptr;
		_event = int(e->type());
		_started = StallNow();
		_serial = state.serial.load() + 1;
		state.limit.store(DWORD64(reinterpret_cast<uintptr_t>(this)));
		state.serial.store(_serial);
		state.started.store(_started);
	}
	StallScope(const StallScope &other) = delete;
	StallScope &operator=(const StallScope &other) = delete;
	~StallScope() {
		if (!_counted) {
			return;
		}
		auto &state = Stall();
		--state.depth;
		if (!_armed) {
			return;
		}
		state.started.store(0);
		const auto spent = StallNow() - _started;
		if (spent >= 12 * state.perMs) {
			StallWrite(
				state,
				_serial,
				int(spent / state.perMs),
				_type,
				_event);
		}
	}

private:
	const std::type_info *_type = nullptr;
	qint64 _started = 0;
	quint32 _serial = 0;
	int _event = 0;
	bool _counted = false;
	bool _armed = false;

};

} // namespace Telewhite

#else // Q_OS_WIN && _M_X64

namespace Telewhite {

class StallScope final {
public:
	StallScope(QObject *receiver, QEvent *e) {
	}

};

} // namespace Telewhite

#endif // Q_OS_WIN && _M_X64
