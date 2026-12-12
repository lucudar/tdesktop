/*
This file is part of Telewhite, a fork of Telegram Desktop.

For license and copyright information please follow this link:
https://github.com/telegramdesktop/tdesktop/blob/master/LEGAL
*/
#pragma once

class HistoryItem;

namespace HistoryView {
class ElementDelegate;
} // namespace HistoryView

namespace Main {
class Session;
} // namespace Main

namespace Ui {
class GenericBox;
class PopupMenu;
} // namespace Ui

namespace Window {
class SectionMemento;
class SessionController;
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

// Batch 50: the channels hidden from the feed, a list for each account.
// The box has a checkbox for every channel of the chats list.
[[nodiscard]] rpl::producer<> NewsHiddenChanges();
[[nodiscard]] QString NewsChannelsText(not_null<Main::Session*> session);
void NewsChannelsBox(
	not_null<Ui::GenericBox*> box,
	not_null<Main::Session*> session);

// "Remove the channel from the news" in the menu of a post of the feed.
void AddNewsChannelAction(
	not_null<Ui::PopupMenu*> menu,
	const HistoryView::ElementDelegate *delegate,
	not_null<Window::SessionController*> controller,
	not_null<HistoryItem*> item);

} // namespace Telewhite
