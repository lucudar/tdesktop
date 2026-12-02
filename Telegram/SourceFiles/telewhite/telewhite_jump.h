/*
This file is part of Telewhite, a fork of Telegram Desktop.

For license and copyright information please follow this link:
https://github.com/telegramdesktop/tdesktop/blob/master/LEGAL
*/
#pragma once

#include "apiwrap.h"
#include "data/data_peer.h"
#include "data/data_thread.h"
#include "dialogs/dialogs_key.h"
#include "main/main_session.h"
#include "ui/widgets/menu/menu_add_action_callback.h"
#include "window/window_session_controller.h"
#include "styles/style_menu_icons.h"

namespace Telewhite {

// August 2013: no chat has a message that is older, so the server
// answers with the very first message of the chat or of the topic.
inline constexpr auto kJumpToBeginningTime = TimeId(1375315200);

// "To the beginning of the chat" in the menu of a chat and of a topic.
inline void AddJumpToBeginningAction(
		not_null<Window::SessionController*> controller,
		Data::Thread *thread,
		const Ui::Menu::MenuCallback &addAction) {
	if (!thread) {
		return;
	}
	const auto window = base::make_weak(controller);
	const auto weak = base::make_weak(thread);
	addAction(u"В начало чата"_q, [=] {
		const auto strong = weak.get();
		if (!strong) {
			return;
		}
		const auto key = Dialogs::Key(strong);
		const auto inside = (key.topic() != nullptr)
			|| (key.sublist() != nullptr);
		const auto open = [=](not_null<PeerData*> peer, MsgId id) {
			const auto shown = window.get();
			if (!shown) {
				return;
			} else if (!inside) {
				shown->showPeerHistory(
					peer,
					Window::SectionShow::Way::Forward,
					id);
			} else if (const auto current = weak.get()) {
				shown->showThread(
					current,
					id,
					Window::SectionShow::Way::Forward);
			}
		};
		strong->peer()->session().api().resolveJumpToTime(
			key,
			kJumpToBeginningTime,
			open);
	}, &st::menuIconShowInChat);
}

} // namespace Telewhite
