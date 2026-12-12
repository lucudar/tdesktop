/*
This file is part of Telewhite, a fork of Telegram Desktop.

For license and copyright information please follow this link:
https://github.com/telegramdesktop/tdesktop/blob/master/LEGAL
*/
#pragma once

#include "telewhite/telewhite_transcribe_api.h"

#include "core/application.h"
#include "core/core_settings.h"

// Batch 74: the settings of the service that puts the voice messages
// into text. They live in the settings of the application next to the
// mods: the address, the key and the model, see
// telewhite/telewhite_transcribe_api.h. Without a key nothing changes:
// Telegram does it under its own rules.

namespace Telewhite {

inline constexpr auto kTranscribeUrlKey = "telewhite-transcribe-url";
inline constexpr auto kTranscribeKeyKey = "telewhite-transcribe-key";
inline constexpr auto kTranscribeModelKey = "telewhite-transcribe-model";

struct TranscribeState {
	TranscribeSettings settings;
	bool loaded = false;
	bool ready = false;
	rpl::event_stream<> changes;
};

// Never destroyed, as the other states of Telewhite.
[[nodiscard]] inline TranscribeState &TranscribeStateRef() {
	static const auto result = new TranscribeState();
	return *result;
}

inline void TranscribeApply(const TranscribeSettings &settings) {
	auto &state = TranscribeStateRef();
	state.settings = TranscribeNormalized(settings);
	state.loaded = true;
	state.ready = !state.settings.key.isEmpty()
		&& TranscribeEndpoint(state.settings.url).isValid();
}

inline void TranscribeLoad() {
	auto &settings = Core::App().settings();
	TranscribeApply({
		QString::fromUtf8(
			settings.readPref<QByteArray>(kTranscribeUrlKey)),
		QString::fromUtf8(
			settings.readPref<QByteArray>(kTranscribeKeyKey)),
		QString::fromUtf8(
			settings.readPref<QByteArray>(kTranscribeModelKey)),
	});
}

// The settings with the address and the model of Groq in place of
// what was never typed.
[[nodiscard]] inline const TranscribeSettings &TranscribeStored() {
	auto &state = TranscribeStateRef();
	if (!state.loaded) {
		TranscribeLoad();
	}
	return state.settings;
}

// Whether the records go to the service of the user: there is a key
// and the address is an address.
[[nodiscard]] inline bool TranscribeOwnReady() {
	auto &state = TranscribeStateRef();
	if (!state.loaded) {
		TranscribeLoad();
	}
	return state.ready;
}

// Fires when the settings are saved: the messages on the screen take
// the button of the text again.
[[nodiscard]] inline rpl::producer<> TranscribeChanges() {
	return TranscribeStateRef().changes.events();
}

// The address and the model of Groq are kept as empty lines, so a
// newer build may change them for everyone who has not typed his own.
inline void TranscribeStore(const TranscribeSettings &settings) {
	TranscribeApply(settings);
	const auto &clean = TranscribeStateRef().settings;
	const auto own = [](const QString &value, const char *usual) {
		return (value == QString::fromLatin1(usual))
			? QByteArray()
			: value.toUtf8();
	};
	auto &app = Core::App().settings();
	app.writePref<QByteArray>(
		kTranscribeUrlKey,
		own(clean.url, kTranscribeUrl));
	app.writePref<QByteArray>(kTranscribeKeyKey, clean.key.toUtf8());
	app.writePref<QByteArray>(
		kTranscribeModelKey,
		own(clean.model, kTranscribeModel));
	Core::App().saveSettingsDelayed();
	TranscribeStateRef().changes.fire({});
}

// Who puts the records into text now, for the row of the settings.
[[nodiscard]] inline QString TranscribeLabel() {
	return TranscribeOwnReady()
		? TranscribeHost(TranscribeStored().url)
		: u"Telegram"_q;
}

[[nodiscard]] inline QString TranscribeAbout() {
	return u"Telegram расшифровывает голосовые сам только с\u00A0Premium: без него сервер даёт два сообщения в\u00A0неделю, и\u00A0обойти это из\u00A0приложения нельзя. Чтобы расшифровывать сколько угодно, вставьте ключ сервиса с\u00A0API как у\u00A0OpenAI. Адрес и\u00A0модель уже стоят для Groq: бесплатный ключ берётся на\u00A0console.groq.com, раздел API Keys. С\u00A0ключом запись уходит на\u00A0этот сервис, без ключа всё остаётся как в\u00A0Telegram."_q;
}

// Shown in place of the offer of Premium when Telegram gives no more
// records this week.
[[nodiscard]] inline QString TranscribeLockedText() {
	return u"Telegram без Premium расшифровывает два голосовых в\u00A0неделю. Без ограничений: Настройки → Telewhite Моды → Локальный премиум → «Расшифровка голосовых», вставьте ключ."_q;
}

} // namespace Telewhite
