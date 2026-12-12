# Telewhite, batch 74: voice messages into text

Wkn, 12.12.2026: "add the transcription of the voice messages to the local
premium", then "find something or just take it from Telegram".

## Why not Telegram's own

`messages.transcribeAudio` is counted on the server: without Premium it is
`transcribe_audio_trial_weekly_number` messages a week (2), free only in the
supergroups of boost level 6 and higher. Nothing on the side of the
application lifts it.

## What is done

- A row "Расшифровка голосовых" in Telewhite Mods, "Локальный премиум": the
  key, the address of the API and the model. The address and the model are
  those of Groq (`https://api.groq.com/openai/v1`, `whisper-large-v3-turbo`),
  so one free key from console.groq.com is enough. Any service with the API
  of OpenAI fits (`POST <address>/audio/transcriptions`), a local one too.
- With a key the button of the text is shown on every voice and video
  message, without the weekly limit and the limit of the length; the record
  is taken from the cache (or loaded), sent in one request, the text is shown
  in the usual place. An error is told by a toast, the next click tries again.
- Without a key everything is as in Telegram. Where Telegram used to offer
  Premium after the weekly limit, a toast tells where the key is typed.
- The record goes to the chosen service: the box of the settings says so.

## Files

- `telewhite/telewhite_transcribe_api.h`: Qt only, the address, the form,
  the answers. Tested on Linux (`b74_api_test.cpp`).
- `telewhite/telewhite_transcribe.h`: the settings.
- `telewhite/telewhite_transcribe_send.h`: the file of the message and the
  request.
- `build/telewhite_patch_batch74.py`: feature `transcribe-own` in
  `api/api_transcribes.cpp`, `history/view/history_view_transcribe_button.cpp`,
  `data/data_session.cpp`, `telewhite/telewhite_settings.cpp`.

## Not done

The key is shown as plain text in the box. No language hint is sent. Records
over 25 MB are not sent. A local model inside the application is not made.
