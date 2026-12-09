# Telewhite, batch 61: the stalls found by the black box

The build b73 (batch 60) wrote `telewhite_stalls.txt`: 27 minutes, 425
events over 12 ms, 14.6 s in all. The stacks were turned into names with
`Telewhite-x64-map.zip` of the release. This batch fixes what the stacks
showed and what is safe to fix without a rewrite of upstream code.

## What is done

- `archive-save-thread`. The archive of the deleted and edited messages
  was serialized, hashed and encrypted whole in the main thread every
  10-20 seconds: 40-47 ms each time, more as the archive grows. Now the
  main thread only serializes, `Storage::Account::telewhiteDataWriter()`
  gives a function that encrypts and writes in a thread. The saves keep
  their order by a generation under a mutex, the save at the end of a
  session stays synchronous and waits for a write in progress.
- `logs-thread`. `telewhite_perf.txt` and `telewhite_stalls.txt` are
  written by a thread (`LogAppend()` in `telewhite_live.h`), a write
  held the main thread up to 77 ms. The lines keep their order, a file
  over its limit is renamed to `*_old.txt` and the new one starts with
  the header.
- `replaces-shared`. `Ui::InputField::setInstantReplaces()` copied the
  whole tree of the instant replaces for every field and freed it with
  the chat (78 + 162 ms of the clicks on the chats). The two sets of
  Telegram live forever, a field keeps a pointer to them.
- `third-column-later`. In three columns the info of the next chat was
  built inside the click on a chat (up to 71 ms). It is built 1 ms
  later, when the chat is already shown. Only for the info: the tabbed
  selector in the third column works as before.
- `fast-text`. `QT_NO_GUI_THREADPOOL=1`: Qt split the fills between
  threads and waited for them in the main one. And an experimental
  option "Telewhite: fast text (DirectWrite)", off by default, restart
  required: the fonts of the interface get `PreferVerticalHinting`,
  with it Qt makes DirectWrite engines and the glyphs are not measured
  by calls to GDI (598 + 386 ms of the layouts of the messages).

## Not compiled by MSVC before the push

Checked in the sandbox: all the patches apply twice, `LogAppend()` is
compiled and tested with Qt 6.8 (order, two files, a missing folder,
ThreadSanitizer), `telewhite_stall.h` passes a syntax check. The pieces
of upstream files were only read.

## How to check

1. Chats open as before, the info in the third column follows the chat.
2. Delete and edit messages in a chat, restart: the deleted and the
   versions are in place.
3. Instant replaces in the input field work ("--" to a dash).
4. `telewhite_perf.txt` and `telewhite_stalls.txt` grow, the header says
   "batch 61".
5. The option in Settings > Advanced > Experimental settings, restart,
   look at the letters.

## Later

JPEG decoded in the main thread (20-45 ms a photo), the tray icon and
the taskbar counter (10-25 ms each time), the glass zone of the chats
list (up to 68 ms), the cost of the new chat view itself.
