# Telewhite, batch 62: what the logs of b74 showed

The build b74 (batch 61) ran 2.5 hours: 337 events over 12 ms, 11 s in
all. Against b73 a paint pass is about twice cheaper, the save of the
archive is gone from the main thread, a click on a chat is the same.

## What is done

- `audio-close-thread`. The sound of a notification opens the audio
  device, 500 ms after the sound `Media::Player::internal::DetachFromDevice`
  closed it in the main thread and `alcCloseDevice` waited for the
  thread of WASAPI: 37 times by 28 ms. `DestroyPlaybackDevice()` gives
  the device to a thread now. At the quit it is closed in place, after
  the devices that are still being closed.
- `list-zone-once`. `Dialogs::Widget::listScrollUpdated()` rendered the
  rows under the glass of the search and made the zone on every call, a
  bunch of updates calls it many times in one event (13 events of about
  40 ms). The first call of an event makes the zone, the rest of the
  calls with the same scroll position make it once after the event.
  `Telewhite::Perf().eventSerial` is the number of the event.
- `language-known` (inside the pieces of the batch 50). The language of
  a text is kept by its hash, a chat that is opened again does not run
  the recognition of every message (195 ms in b74).
- The headers of the two logs say "batch 62".

## Not compiled by MSVC before the push

All the patches apply twice, `telewhite_live.h` compiles with Qt 6.8.
The pieces of the upstream files were only read.

## How to check

1. The sounds of the notifications play, also several in a row, music
   and voice messages play, Telewhite quits without a hang.
2. The rows scrolled under the search and the folders are seen through
   the glass, also when new messages come while the list is scrolled.
3. The translation bar offers the same languages as before.
