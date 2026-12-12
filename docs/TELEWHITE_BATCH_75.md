# Telewhite, batch 75: a chat in its own window, the feed from the old posts

Wkn, 13.12.2026, two screenshots. The bar of the news says «Собираю
ленту с начала: 57 из 228»: "it does not work". "A separate new window
hangs and does not work". "Go on with the optimisation".

## 1. A chat in a window of its own froze (`pace-per-window`)

The pace of the frames (batch 59, `PaceDefer()` in `telewhite_live.h`)
puts off an update request that comes sooner than a frame of the screen
after the last one and brings it back by a timer. Its state was one for
the whole application. When a window waited for its frame and another
window asked for a frame, the wait was dropped: the timer of the first
window found another ticket and posted nothing. Qt posts no new update
request for a window while the old one is not handled, so that window
was never painted again: it took the clicks and showed the same picture.
The main window was saved by the snow and by the repaints made right
away, a window of one chat was not.

Now `PerfState` keeps `std::vector<PerfPace>`: the window (a `QPointer`,
a window that is gone gives its place away), the time of the last frame,
the wait, its ticket and the forced request of `PaceFlush()`. A request
of one window does not touch the wait of another.

`b75_pace_test.cpp` (Linux, Qt 6.8, offscreen): two windows wait at
once and both get their requests back; the old header fails the same
test on the first window.

## 2. The feed from the old posts (`news-old-first-live`)

Batch 70 showed nothing before every channel had answered: with 228
channels that is 228 `messages.getHistory` in a row. Telegram answers
`FLOOD_WAIT` to such a row, the request was repeated out of sight after
the wait and the bar stood at «57 из 228». Every opening of the news
made a new feed and started the same again.

- The posts are shown as soon as the first channel answers. A channel
  that did not answer yet does not hold the feed, its posts take their
  places when they come. The channels that answered are still shown
  only till the one that is loaded the least, so after the first round
  the feed is strict again.
- While the feed is collected and nobody scrolled it the list holds
  its start: the earlier posts push the shown ones down.
- `FLOOD_WAIT` comes to the feed (`handleFloodErrors()`): it waits as
  long as asked, the bar says «Telegram просит подождать», and for
  five minutes after that the channels are asked one by one, a request
  in 1.1 s. The chats of the user are opened by the same requests, the
  feed leaves them room.
- The channels that did not answer are asked without a demand, the
  rest is loaded only when the list needs more.
- One feed for an account while it works (`MakeNewsMemento()`): the
  news open at once the second time. The feed from the old posts is
  collected anew when the start of its period moved by 6 hours.

Not checked on the PC of Wkn: that the stop at 57 was `FLOOD_WAIT` is
read from the code, there is no log of it.

## 3. The updates keep the main window (`updates-main-window`)

`SetupUpdates()` is called for every window. A window of one chat took
the place of the main one, and when it was closed the toasts and the
boxes of the updates had no window to show in.

## What MSVC has not seen

All of it. The patches: 120 of 120 (`news-old-first-live` is the new
feature, the pace and the updates are edits inside the pieces of the
older batches), applied once (as the build does), twice and with
`--check`. Every one of the 27 places of the batch is met once in the
file it is for, in both trees.
