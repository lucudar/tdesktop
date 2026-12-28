/*
This file is part of Telewhite, a fork of Telegram Desktop.

For license and copyright information please follow this link:
https://github.com/telegramdesktop/tdesktop/blob/master/LEGAL
*/
#include "telewhite/telewhite_update_channel.h"

#include <QtCore/QFile>

#include <cstdio>
#include <cstdlib>

namespace {

void Check(bool ok, const char *what) {
	if (!ok) {
		std::fprintf(stderr, "Failed: %s\n", what);
		std::exit(1);
	}
}

QByteArray Read(const char *path) {
	auto file = QFile(QString::fromLocal8Bit(path));
	Check(file.open(QIODevice::ReadOnly), "fixture");
	return file.readAll();
}

} // namespace

int main(int argc, char **argv) {
	using namespace Telewhite;
	const auto releases = QJsonDocument::fromJson(R"([
		{"name":"Telewhite 7.4.1 beta 1234567890","tag_name":"tw-7.4.1-b93",
		 "draft":false,"prerelease":true,
		 "assets":[{"name":"SHA256SUMS.txt"},{"name":"Telewhite-x64.zip"}]},
		{"name":"Telewhite 7.4.1 abcdef1234","tag_name":"tw-7.4.1-b92",
		 "draft":false,"prerelease":false,
		 "assets":[{"name":"SHA256SUMS.txt"},{"name":"Telewhite-x64.zip"}]},
		{"name":"Telewhite 7.4.1 beta 0123456789","tag_name":"tw-7.4.1-b94",
		 "draft":false,"prerelease":true,
		 "assets":[{"name":"SHA256SUMS.txt"},{"name":"Telewhite-x64.zip"}]},
		{"name":"Telewhite 7.4.1 9999999999","tag_name":"tw-7.4.1-b95",
		 "draft":true,"prerelease":false,
		 "assets":[{"name":"SHA256SUMS.txt"},{"name":"Telewhite-x64.zip"}]},
		{"name":"Telewhite 7.4.1 1111111111","tag_name":"tw-7.4.1-b96",
		 "draft":false,"prerelease":false,"assets":[{"name":"Telewhite-x64.zip"}]}
	])");
	const auto stable = PickUpdateRelease(releases, false);
	const auto beta = PickUpdateRelease(releases, true);
	Check(!stable.beta && stable.number == 92, "stable filter");
	Check(beta.beta && beta.number == 94, "highest complete beta");
	Check(!stable.newerThan(94, beta.sha), "no downgrade");
	Check(!beta.newerThan(94, stable.sha), "no same build");
	Check(!beta.newerThan(93, beta.sha.left(8)), "no same commit");
	Check(beta.newerThan(92, stable.sha), "upgrade");
	Check(!ReadUpdateRelease(
		QStringLiteral("tw-7.4.1-b95"),
		QStringLiteral("Telewhite 7.4.1 beta 0123456789"),
		false).number, "beta title on stable");
	Check(!ReadUpdateRelease(
		QStringLiteral("tw-7.4.1-b95"),
		QStringLiteral("Telewhite 7.4.1 bad-tag"),
		true).number, "invalid source");
	auto promoted = releases.array().at(1).toObject();
	promoted.insert(QStringLiteral("tag_name"), QStringLiteral("tw-7.4.1-b97"));
	auto list = releases.array();
	list.append(promoted);
	Check(PickUpdateRelease(QJsonDocument(list), true).number == 97,
		"beta includes stable");
	Check(PickUpdateRelease(QJsonDocument(promoted), false).number == 97,
		"single stable");
	promoted.insert(QStringLiteral("prerelease"), true);
	Check(!PickUpdateRelease(QJsonDocument(promoted), false).number,
		"reject mismatched flags");
	const auto xml = QByteArray(R"(<feed>
		<entry><id>repo/tw-7.4.1-b96</id>
		<title>Telewhite 7.4.1 beta 2222222222</title></entry>
		<entry><id>repo/tw-7.4.1-b92</id>
		<title>Telewhite 7.4.1 abcdef1234</title></entry></feed>)");
	Check(PickUpdateFeed(xml, true).number == 96, "feed beta");
	Check(PickUpdateFeed(xml, false).number == 92, "feed stable");
	Check(!PickUpdateFeed(xml.chopped(4), true).number, "truncated feed");
	if (argc == 3) {
		const auto api = QJsonDocument::fromJson(Read(argv[1]));
		const auto feed = Read(argv[2]);
		for (const auto enabled : { false, true }) {
			const auto a = PickUpdateRelease(api, enabled);
			const auto b = PickUpdateFeed(feed, enabled);
			std::printf("beta=%d, API b%d, Atom b%d\n", int(enabled), a.number, b.number);
			Check(a.number && a.number == b.number && a.sha == b.sha, "API vs Atom");
		}
	}
	std::puts("Telewhite update channels OK");
}
