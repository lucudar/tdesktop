'''
This file is part of Telewhite, a fork of Telegram Desktop.

For license and copyright information please follow this link:
https://github.com/telegramdesktop/tdesktop/blob/master/LEGAL

Batch 74: the voice messages are put into text by a service of the user.

Wkn, 12.12.2026: "the transcription of the voice messages in the local
premium", then "find something or just take it from Telegram". Telegram
counts it on the server: two messages a week without Premium, so it
can't be just taken. With a key in "Local premium" the record goes to
any service with the API of OpenAI (the address and the model of Groq
by default) and the text comes back into the same place under the
message. Without a key everything is as in Telegram.
See telewhite/telewhite_transcribe_api.h, telewhite_transcribe.h,
telewhite_transcribe_send.h, telewhite_patch.py for the format and
docs/TELEWHITE_BATCH_74.md.
'''
import os
import sys

import telewhite_patch
import telewhite_patch_batch73
from telewhite_patch_batch48 import _place

TRANSCRIBES = 'Telegram/SourceFiles/api/api_transcribes.cpp'
BUTTON = ('Telegram/SourceFiles/history/view/'
    'history_view_transcribe_button.cpp')
SESSION = 'Telegram/SourceFiles/data/data_session.cpp'
SETTINGS = 'Telegram/SourceFiles/telewhite/telewhite_settings.cpp'
SNOWFALL = 'Telegram/SourceFiles/telewhite/telewhite_snowfall.cpp'
STALL_H = 'Telegram/SourceFiles/telewhite/telewhite_stall.h'

OWN = []
HEADERS = []

# The requests of the text.

_place(
    OWN,
    TRANSCRIBES,
    r'''#include "api/api_text_entities.h"''',
    r'''#include "api/api_text_entities.h"
#include "telewhite/telewhite_transcribe_send.h"''')

_place(
    OWN,
    TRANSCRIBES,
    r'''			return _session->settings().isTranscriptionRated(transcribeId);
		}
	}
	return false;
}''',
    r'''			return _session->settings().isTranscriptionRated(transcribeId);
		}
	}
	// Telewhite, batch 74: a text Telegram has not made can't be rated.
	return true;
}''')

_place(
    OWN,
    TRANSCRIBES,
    r'''bool Transcribes::freeFor(not_null<HistoryItem*> item) const {
	if (const auto channel = item->history()->peer->asMegagroup()) {''',
    r'''bool Transcribes::freeFor(not_null<HistoryItem*> item) const {
	// Telewhite, batch 74: the service of the user has no limits.
	if (Telewhite::TranscribeOwnReady()) {
		return true;
	}
	if (const auto channel = item->history()->peer->asMegagroup()) {''')

_place(
    OWN,
    TRANSCRIBES,
    r'''bool Transcribes::trialsSupport() {
	if (!_trialsSupport) {''',
    r'''bool Transcribes::trialsSupport() {
	if (Telewhite::TranscribeOwnReady()) {
		return true;
	}
	if (!_trialsSupport) {''')

_place(
    OWN,
    TRANSCRIBES,
    r'''crl::time Transcribes::trialsMaxLengthMs() const {
	return 1000 * _session->appConfig().get<int>(''',
    r'''crl::time Transcribes::trialsMaxLengthMs() const {
	if (Telewhite::TranscribeOwnReady()) {
		return crl::time(24) * 3600 * 1000;
	}
	return 1000 * _session->appConfig().get<int>(''')

_place(
    OWN,
    TRANSCRIBES,
    r'''	const auto id = item->fullId();
	const auto requestId = _api.request(MTPmessages_TranscribeAudio(''',
    r'''	const auto id = item->fullId();
	// Telewhite, batch 74: with a key in the settings the record goes
	// to the service of the user, see telewhite_transcribe_send.h. An
	// error is told by a toast and forgotten: the next click tries again.
	if (Telewhite::TranscribeOwnReady()) {
		{
			auto &own = _map.emplace(id).first->second;
			own.requestId = -1;
			own.shown = true;
			own.failed = false;
			own.pending = false;
		}
		Telewhite::TranscribeItem(item, crl::guard(_session, [=](
				const QString &text,
				const QString &error) {
			const auto now = _session->data().message(id);
			if (!error.isEmpty()) {
				const auto i = _map.find(id);
				if (i != _map.end()) {
					_map.erase(i);
				}
				Telewhite::TranscribeToast(error);
			} else {
				auto &done = _map[id];
				done.requestId = 0;
				done.pending = false;
				done.failed = false;
				done.shown = true;
				done.result = text;
				if (now) {
					toggleRound(now, done);
				}
			}
			if (now) {
				_session->data().requestItemResize(now);
			}
		}));
		return;
	}
	const auto requestId = _api.request(MTPmessages_TranscribeAudio(''')

# The button under the lock: where the limit is lifted, not Premium.

_place(
    OWN,
    BUTTON,
    r'''#include "api/api_transcribes.h"''',
    r'''#include "api/api_transcribes.h"
#include "telewhite/telewhite_transcribe.h"''')

_place(
    OWN,
    BUTTON,
    r'''				} else {
					ShowPremiumPreviewBox(
						controller,
						PremiumFeature::VoiceToText);
				}''',
    r'''				} else {
					// Telewhite, batch 74: the way without Premium.
					controller->showToast(
						Telewhite::TranscribeLockedText(),
						crl::time(8000));
				}''')

# The messages on the screen take the button again with a new key.

_place(
    OWN,
    SESSION,
    r'''#include "data/data_session.h"''',
    r'''#include "data/data_session.h"

#include "telewhite/telewhite_transcribe.h"''')

_place(
    OWN,
    SESSION,
    r'''						requestItemResize(item);
					}
				}
			}
		}, _lifetime);

		_stories->loadMore(Data::StorySourcesList::NotHidden);''',
    r'''						requestItemResize(item);
					}
				}
			}
		}, _lifetime);

		// Telewhite, batch 74.
		Telewhite::TranscribeChanges(
		) | rpl::on_next([=] {
			for (const auto &[document, items] : _documentItems) {
				if (document->isVoiceMessage()) {
					for (const auto &item : items) {
						requestItemResize(item);
					}
				}
			}
		}, _lifetime);

		_stories->loadMore(Data::StorySourcesList::NotHidden);''')

# The settings: a row in "Local premium".

_place(
    OWN,
    SETTINGS,
    r'''#include "telewhite/telewhite_update_setup.h"''',
    r'''#include "telewhite/telewhite_update_setup.h"
#include "telewhite/telewhite_transcribe.h"''')

_place(
    OWN,
    SETTINGS,
    r'''void BuildPremium(SectionBuilder &builder) {''',
    r'''// Batch 74: the service that puts the voice messages into text.
void TranscribeBox(not_null<Ui::GenericBox*> box) {
	box->setTitle(rpl::single(u"Расшифровка голосовых"_q));
	box->addRow(object_ptr<Ui::FlatLabel>(
		box,
		rpl::single(TranscribeAbout()),
		st::boxLabel));
	const auto stored = TranscribeStored();
	const auto margins = st::boxRowPadding + style::margins(
		0,
		st::boxLittleSkip,
		0,
		0);
	const auto key = box->addRow(
		object_ptr<Ui::InputField>(
			box,
			st::defaultInputField,
			rpl::single(u"Ключ API"_q),
			stored.key),
		margins);
	const auto url = box->addRow(
		object_ptr<Ui::InputField>(
			box,
			st::defaultInputField,
			rpl::single(u"Адрес API"_q),
			stored.url),
		margins);
	const auto model = box->addRow(
		object_ptr<Ui::InputField>(
			box,
			st::defaultInputField,
			rpl::single(u"Модель"_q),
			stored.model),
		margins);
	box->setFocusCallback([=] {
		key->setFocusFast();
	});
	const auto save = [=] {
		const auto typed = TranscribeNormalized({
			url->getLastText(),
			key->getLastText(),
			model->getLastText(),
		});
		if (!TranscribeEndpoint(typed.url).isValid()) {
			url->showError();
			return;
		}
		TranscribeStore(typed);
		box->closeBox();
	};
	for (const auto field : { key, url, model }) {
		field->submits(
		) | rpl::on_next([=] {
			save();
		}, field->lifetime());
	}
	box->addButton(tr::lng_settings_save(), save);
	box->addLeftButton(tr::lng_telewhite_texts_reset(), [=] {
		TranscribeStore({});
		box->closeBox();
	});
	box->addButton(tr::lng_cancel(), [=] { box->closeBox(); });
}

void AddTranscribeRow(SectionBuilder &builder) {
	const auto controller = builder.controller();
	const auto title = u"Расшифровка голосовых"_q;
	const auto &rowSt = HelpRowStyle(false);
	const auto button = builder.addButton({
		.id = u"telewhite/premium/transcribe"_q,
		.title = rpl::single(title),
		.st = &rowSt,
		.label = rpl::single(rpl::empty) | rpl::then(
			TranscribeChanges()
		) | rpl::map([=] {
			return TranscribeLabel();
		}),
		.onClick = [=] {
			controller->show(Box(TranscribeBox));
		},
		.keywords = {
			u"голосовые"_q,
			u"расшифровка"_q,
			u"текст"_q,
			u"whisper"_q,
			u"groq"_q,
		},
	});
	AttachLabelHelp(button, rowSt, [=] {
		ShowHelp(controller, rpl::single(title), TranscribeAbout());
	});
}

void BuildPremium(SectionBuilder &builder) {''')

_place(
    OWN,
    SETTINGS,
    r'''take(u"premium/unlimited-search"_q);''',
    r'''take(u"premium/unlimited-search"_q);
	AddTranscribeRow(builder);''')

# The headers of the logs.

_place(
    HEADERS,
    SNOWFALL,
    r'''perf.header = u"batch 73, scale %1, ratio %2"_q.arg(''',
    r'''perf.header = u"batch 74, scale %1, ratio %2"_q.arg(''')

_place(
    HEADERS,
    STALL_H,
    r'''"# Telewhite, the stacks of the long events: batch 73."''',
    r'''"# Telewhite, the stacks of the long events: batch 74."''')

FEATURES = [
    {
        'id': 'transcribe-own',
        'title': 'the voice messages into text by a service of the user',
        'pieces': OWN,
    },
    {
        'id': 'log-headers-74',
        'title': 'the headers of the logs: batch 74',
        'pieces': HEADERS,
    },
]

_known = {feature['id'] for feature in telewhite_patch.FEATURES}
telewhite_patch.FEATURES.extend(
    feature for feature in FEATURES
    if feature['pieces'] and feature['id'] not in _known)


if __name__ == '__main__':
    arguments = sys.argv[1:]
    root = os.path.dirname(os.path.dirname(os.path.dirname(
        os.path.abspath(__file__))))
    if '--root' in arguments:
        root = arguments[arguments.index('--root') + 1]
    sys.exit(0 if telewhite_patch.run(
        root,
        check=('--check' in arguments)) else 1)
