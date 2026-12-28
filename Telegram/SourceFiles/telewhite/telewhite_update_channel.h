/*
This file is part of Telewhite, a fork of Telegram Desktop.

For license and copyright information please follow this link:
https://github.com/telegramdesktop/tdesktop/blob/master/LEGAL
*/
#pragma once

#include <QtCore/QJsonArray>
#include <QtCore/QJsonDocument>
#include <QtCore/QJsonObject>
#include <QtCore/QRegularExpression>
#include <QtCore/QXmlStreamReader>

namespace Telewhite {

struct UpdateRelease {
	int number = 0;
	bool beta = false;
	QString sha;
	QString base;

	[[nodiscard]] bool newerThan(int built, const QString &current) const {
		return (number > built)
			&& !current.isEmpty()
			&& !sha.isEmpty()
			&& !sha.startsWith(current)
			&& !current.startsWith(sha);
	}
};

[[nodiscard]] inline UpdateRelease ReadUpdateRelease(
		const QString &tag,
		const QString &name,
		bool allowBeta) {
	static const auto format = QRegularExpression(QStringLiteral(
		"^tw-([0-9]+(?:\\.[0-9]+){1,3})-b([1-9][0-9]*)$"));
	static const auto hash = QRegularExpression(
		QStringLiteral("^[a-f0-9]{7,40}$"));
	const auto match = format.match(tag);
	if (!match.hasMatch()) {
		return {};
	}
	const QString version = QStringLiteral("Telewhite ")
		+ match.captured(1)
		+ QChar(u' ');
	const auto sha = name.section(QChar(u' '), -1);
	const auto beta = (name == version + QStringLiteral("beta ") + sha);
	if (!hash.match(sha).hasMatch()
		|| (beta ? !allowBeta : (name != version + sha))) {
		return {};
	}
	return {
		.number = match.captured(2).toInt(),
		.beta = beta,
		.sha = sha,
		.base = QStringLiteral("https://github.com/lucudar/telewhite-build/releases/download/")
			+ tag + QChar(u'/'),
	};
}

[[nodiscard]] inline UpdateRelease PickUpdateRelease(
		const QJsonDocument &document,
		bool allowBeta) {
	const auto list = document.isObject()
		? QJsonArray{ document.object() }
		: document.array();
	auto best = UpdateRelease();
	for (const auto &entry : list) {
		const auto item = entry.toObject();
		const auto flag = item.value(u"prerelease");
		if (item.value(u"draft").toBool(true) || !flag.isBool()) {
			continue;
		}
		const auto candidate = ReadUpdateRelease(
			item.value(u"tag_name").toString(),
			item.value(u"name").toString().trimmed(),
			allowBeta);
		if ((candidate.number <= best.number)
			|| (flag.toBool() != candidate.beta)) {
			continue;
		}
		auto archive = false;
		auto sums = false;
		for (const auto &asset : item.value(u"assets").toArray()) {
			const auto file = asset.toObject().value(u"name").toString();
			archive |= (file == u"Telewhite-x64.zip");
			sums |= (file == u"SHA256SUMS.txt");
		}
		if (archive && sums) {
			best = candidate;
		}
	}
	return best;
}

[[nodiscard]] inline UpdateRelease PickUpdateFeed(
		const QByteArray &bytes,
		bool allowBeta) {
	auto reader = QXmlStreamReader(bytes);
	auto best = UpdateRelease();
	while (reader.readNextStartElement()) {
		if (reader.name() != u"feed") {
			return {};
		}
		while (reader.readNextStartElement()) {
			if (reader.name() != u"entry") {
				reader.skipCurrentElement();
				continue;
			}
			auto tag = QString();
			auto name = QString();
			while (reader.readNextStartElement()) {
				if (reader.name() == u"id") {
					tag = reader.readElementText().trimmed().section(QChar(u'/'), -1);
				} else if (reader.name() == u"title") {
					name = reader.readElementText().trimmed();
				} else {
					reader.skipCurrentElement();
				}
			}
			const auto candidate = ReadUpdateRelease(tag, name, allowBeta);
			if (candidate.number > best.number) {
				best = candidate;
			}
		}
	}
	return reader.hasError() ? UpdateRelease() : best;
}

} // namespace Telewhite
