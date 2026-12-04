/*
This file is part of Telewhite, a fork of Telegram Desktop.

For license and copyright information please follow this link:
https://github.com/telegramdesktop/tdesktop/blob/master/LEGAL
*/
#pragma once

#include <QtCore/QChar>
#include <QtCore/QLocale>
#include <QtCore/QString>
#include <QtCore/QStringView>

#include <algorithm>
#include <array>
#include <vector>

namespace Telewhite {

// Batch 50, what the translation of a chat takes for a foreign text.
// The recognizer of the system is wrong on short texts and on texts in
// two languages, so the writing of the letters is checked first: a text
// mostly in a writing of the languages of the user is his own, a text
// mostly in another writing is foreign. The recognizer is trusted only
// for a long text in a writing of the user (Ukrainian for a Russian).
// Links, mentions, hashtags, commands and codes with digits don't count,
// a hieroglyph counts as three letters.
// The pieces are in telewhite_patch_batch50.py.

enum class Writing {
	Other,
	Latin,
	Cyrillic,
	Han,
	Kana,
	Hangul,
	Arabic,
	Hebrew,
	Greek,
	Thai,
	Indic,
	Armenian,
	Georgian,

	kCount,
};

inline constexpr auto kTranslateForeignPercent = 60;
inline constexpr auto kTranslateForeignLetters = 10;
inline constexpr auto kTranslateForeignGlyphs = 2;
inline constexpr auto kTranslateGlyphWeight = 3;
inline constexpr auto kTranslateTrustLetters = 30;

[[nodiscard]] inline bool WritingOfGlyphs(Writing writing) {
	return (writing == Writing::Han)
		|| (writing == Writing::Kana)
		|| (writing == Writing::Hangul);
}

[[nodiscard]] inline Writing WritingOf(QChar ch) {
	switch (ch.script()) {
	case QChar::Script_Latin: return Writing::Latin;
	case QChar::Script_Cyrillic: return Writing::Cyrillic;
	case QChar::Script_Han: return Writing::Han;
	case QChar::Script_Hiragana:
	case QChar::Script_Katakana: return Writing::Kana;
	case QChar::Script_Hangul: return Writing::Hangul;
	case QChar::Script_Arabic: return Writing::Arabic;
	case QChar::Script_Hebrew: return Writing::Hebrew;
	case QChar::Script_Greek: return Writing::Greek;
	case QChar::Script_Thai: return Writing::Thai;
	case QChar::Script_Devanagari:
	case QChar::Script_Bengali: return Writing::Indic;
	case QChar::Script_Armenian: return Writing::Armenian;
	case QChar::Script_Georgian: return Writing::Georgian;
	default: return Writing::Other;
	}
}

// The writings a reader of the language knows, as bits.
[[nodiscard]] inline unsigned WritingsOf(QLocale::Language language) {
	const auto bit = [](Writing writing) {
		return 1U << int(writing);
	};
	switch (language) {
	case QLocale::Russian:
	case QLocale::Ukrainian:
	case QLocale::Belarusian:
	case QLocale::Bulgarian:
	case QLocale::Serbian:
	case QLocale::Macedonian:
	case QLocale::Kazakh:
	case QLocale::Kyrgyz:
	case QLocale::Tajik:
	case QLocale::Mongolian: return bit(Writing::Cyrillic);
	case QLocale::Chinese:
	case QLocale::Cantonese: return bit(Writing::Han);
	case QLocale::Japanese: return bit(Writing::Kana) | bit(Writing::Han);
	case QLocale::Korean: return bit(Writing::Hangul) | bit(Writing::Han);
	case QLocale::Arabic:
	case QLocale::Persian:
	case QLocale::Urdu: return bit(Writing::Arabic);
	case QLocale::Hebrew: return bit(Writing::Hebrew);
	case QLocale::Greek: return bit(Writing::Greek);
	case QLocale::Thai: return bit(Writing::Thai);
	case QLocale::Hindi:
	case QLocale::Bengali: return bit(Writing::Indic);
	case QLocale::Armenian: return bit(Writing::Armenian);
	case QLocale::Georgian: return bit(Writing::Georgian);
	default: return bit(Writing::Latin);
	}
}

// The language to offer the translation from when the recognizer
// doesn't name a language of this writing.
[[nodiscard]] inline QLocale::Language LanguageOf(Writing writing) {
	switch (writing) {
	case Writing::Latin: return QLocale::English;
	case Writing::Cyrillic: return QLocale::Russian;
	case Writing::Han: return QLocale::Chinese;
	case Writing::Kana: return QLocale::Japanese;
	case Writing::Hangul: return QLocale::Korean;
	case Writing::Arabic: return QLocale::Arabic;
	case Writing::Hebrew: return QLocale::Hebrew;
	case Writing::Greek: return QLocale::Greek;
	case Writing::Thai: return QLocale::Thai;
	case Writing::Indic: return QLocale::Hindi;
	case Writing::Armenian: return QLocale::Armenian;
	case Writing::Georgian: return QLocale::Georgian;
	default: return QLocale::AnyLanguage;
	}
}

// A link, a mention, a hashtag, a command, a file name or a code with
// digits: Latin letters that say nothing about the language.
[[nodiscard]] inline bool TranslateSkipsWord(QStringView word) {
	if (word.isEmpty()) {
		return true;
	}
	const auto first = word.front();
	if (first == QChar('@') || first == QChar('#') || first == QChar('/')) {
		return true;
	} else if (word.contains(QStringView(u"://"))
		|| word.startsWith(QStringView(u"www."), Qt::CaseInsensitive)) {
		return true;
	}
	auto digit = false;
	auto joined = false;
	const auto size = int(word.size());
	for (auto i = 0; i != size; ++i) {
		const auto ch = word[i];
		if (ch.isLetter()) {
			if (WritingOf(ch) != Writing::Latin) {
				return false;
			}
		} else if (ch.isDigit()) {
			digit = true;
		} else if ((ch == QChar('.') || ch == QChar('_') || ch == QChar('/'))
			&& (i > 0)
			&& (i + 1 < size)
			&& word[i - 1].isLetterOrNumber()
			&& word[i + 1].isLetterOrNumber()) {
			joined = true;
		}
	}
	return digit || joined;
}

// The language of the text for the translation of a chat: a language
// out of the skipped ones for a foreign text, the first skipped one for
// a text of the user or without words. Id is LanguageId.
template <typename Id>
[[nodiscard]] inline Id TranslateLanguage(
		const QString &text,
		Id recognized,
		const std::vector<Id> &skip) {
	if (skip.empty()) {
		return recognized;
	}
	const auto own = skip.front();
	auto known = 0U;
	for (const auto &id : skip) {
		known |= WritingsOf(id.value);
	}
	const auto mine = [&](Writing writing) {
		return (known & (1U << int(writing))) != 0;
	};
	const auto skipped = [&](const Id &id) {
		return std::find(skip.begin(), skip.end(), id) != skip.end();
	};

	auto counts = std::array<int, int(Writing::kCount)>();
	auto total = 0;
	auto letters = 0;
	const auto view = QStringView(text);
	const auto size = int(view.size());
	for (auto i = 0; i < size;) {
		while (i < size && view[i].isSpace()) {
			++i;
		}
		const auto from = i;
		while (i < size && !view[i].isSpace()) {
			++i;
		}
		const auto word = view.mid(from, i - from);
		if (TranslateSkipsWord(word)) {
			continue;
		}
		for (const auto ch : word) {
			if (ch.isLetter()) {
				const auto writing = WritingOf(ch);
				const auto weight = WritingOfGlyphs(writing)
					? kTranslateGlyphWeight
					: 1;
				counts[int(writing)] += weight;
				total += weight;
				++letters;
			}
		}
	}
	if (letters < kTranslateForeignGlyphs) {
		return own;
	}
	auto foreign = 0;
	auto glyphs = 0;
	auto best = Writing::Other;
	auto bestCount = 0;
	for (auto i = 0; i != int(Writing::kCount); ++i) {
		const auto writing = Writing(i);
		if (mine(writing) || !counts[i]) {
			continue;
		}
		foreign += counts[i];
		if (WritingOfGlyphs(writing)) {
			glyphs += counts[i];
		}
		if (counts[i] > bestCount) {
			bestCount = counts[i];
			best = writing;
		}
	}
	const auto enough = (glyphs
			>= kTranslateForeignGlyphs * kTranslateGlyphWeight)
		|| (foreign >= kTranslateForeignLetters);
	if (enough && (foreign * 100 >= kTranslateForeignPercent * total)) {
		if (recognized.known()
			&& !skipped(recognized)
			&& (WritingsOf(recognized.value) & (1U << int(best)))) {
			return recognized;
		}
		const auto guess = Id{ LanguageOf(best) };
		if (guess.known() && !skipped(guess)) {
			return guess;
		} else if (recognized.known() && !skipped(recognized)) {
			return recognized;
		}
		return own;
	} else if (recognized.known()
		&& !skipped(recognized)
		&& (letters >= kTranslateTrustLetters)
		&& (WritingsOf(recognized.value) & known)) {
		return recognized;
	}
	return own;
}

// In a translated chat the texts in the languages of the user stay.
template <typename Id>
[[nodiscard]] inline bool TranslateOwn(Id language, const std::vector<Id> &skip) {
	return language.known()
		&& (std::find(skip.begin(), skip.end(), language) != skip.end());
}

} // namespace Telewhite
