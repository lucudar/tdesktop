/*
This file is part of Telewhite, a fork of Telegram Desktop.

For license and copyright information please follow this link:
https://github.com/telegramdesktop/tdesktop/blob/master/LEGAL
*/
#pragma once

namespace HistoryView {
class ElementDelegate;
} // namespace HistoryView

namespace Main {
class Session;
} // namespace Main

namespace Window {
class SectionMemento;
} // namespace Window

namespace Telewhite {

// The "News" tab: the posts of the channels of the chats list in one
// feed, the newest on top. Built on the client, the channels are loaded
// only as deep as the feed is scrolled.
[[nodiscard]] bool NewsShown();
[[nodiscard]] std::shared_ptr<Window::SectionMemento> MakeNewsMemento(
	not_null<Main::Session*> session);

// The posts of the feed are painted with the userpic of the channel.
[[nodiscard]] bool IsNewsList(const HistoryView::ElementDelegate *delegate);

} // namespace Telewhite
