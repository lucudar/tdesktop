/*
This file is part of Telewhite, a fork of Telegram Desktop.

For license and copyright information please follow this link:
https://github.com/telegramdesktop/tdesktop/blob/master/LEGAL
*/
#pragma once

class PeerData;

namespace Ui::Menu {
struct MenuCallback;
} // namespace Ui::Menu

namespace Window {
class SessionController;
} // namespace Window

namespace Telewhite {

// Batch 80: the whole history of a group goes into a new group by the history import of Telegram.
[[nodiscard]] bool CanCloneChat(not_null<PeerData*> peer);
void StartCloneChat(
	not_null<Window::SessionController*> controller,
	not_null<PeerData*> peer);

// "Клонировать в новую группу" in the menu of a chat.
void AddCloneChatAction(
	not_null<Window::SessionController*> controller,
	not_null<PeerData*> peer,
	const Ui::Menu::MenuCallback &addAction);

} // namespace Telewhite
