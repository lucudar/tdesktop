# Telewhite, batch 56: the deep speed

Build b68 (batch 55) still lagged: on a scroll of a chat, with the snow and
on opening a layer. The glass itself was fast already, the window was
painted more times than needed.

## What was slow

- The glass bars of a chat (the header, the pinned message, the call, the
  requests, the translation) were opaque for Qt, so nothing was painted
  under them. `GlassScroll::capture()` rendered the covered part of the
  list a second time on every step of the scroll, and every bar painted
  the wallpaper with that picture again, reduced and sharp.
- The strip of the messages below the list (it is seen through the input
  capsule) was rendered whole on every step.
- The snow asked for an update of every flake 30 times a second. Qt paints
  every widget under an updated rect, so the whole window was painted 30
  times a second.
- A layer and the emoji panel painted the whole window once more to make
  the frost under them.

## What is done

New file `Telegram/SourceFiles/telewhite/telewhite_live.h` (Qt only) and
`Telegram/build/telewhite_patch_batch56.py` with two features.

`glass-live`:

- A bar is not opaque anymore, the list paints itself under it. In its
  paint the bar reads the pixels under it right from the picture of the
  window (`LiveTargetOf`, `LiveReduce`), blurs them and makes the island
  (`PaintGlassIslandLive`). The same pixels reuse the island. When the
  picture of the window can't be read, everything works as in batch 55.
- The strip below the list is shifted with the scroll (`memmove`), only
  the rows that came into it are rendered. It is rendered whole 180 ms
  after the list stopped.
- The shadow, the cut and the rim of the input capsule are pictures
  (`ValidateComposeDeco`).
- The frost under a layer and under the emoji panel is made of the pixels
  the window shows (`LiveStoreFresh`), with the old grab as a fallback.

`snow-fast`:

- `SnowField` keeps the pixels under every flake. A step of the snow takes
  the flakes out of the picture of the window and puts them to the new
  places, nothing under the snow is painted (`SnowFastStep`). The overlay
  says it is opaque for the time of its own `repaint()`, the repaints that
  wait are delivered before that.
- The fast step is not made when a layer lies over the window, when the
  picture of the window has the alpha or is not a 32 bit image: the snow
  works as before then.

The measure:

- The frames of a main window are timed (`PerfWatch`), with the classes of
  the widgets that painted them. Every 5 seconds of activity a line goes
  to `telewhite_perf.txt` in the working folder (next to `tdata`): the
  count of the frames, the average and the longest one, the frames over
  16 and 33 ms, the hitches, the steps of the snow, the parts of the glass
  and the ten slowest widgets. The file is started again over 256 KB.
- While the frames are slower than three quarters of a frame of the
  screen, a bar makes its glass not more often than once in 30 ms.

## Checked

- The snow on Qt 6.8 Widgets (offscreen, pixel ratio 1 and 2), 21
  scenarios: the picture of the window equals the reference to the pixel,
  no widget under the snow is painted on a fast step.
- The live bars on Qt 6.8 Widgets, 14 checks at both ratios.
- The patches: 73 of 73, twice. The new code of tdesktop passed a syntax
  check with stubs; MSVC sees it in CI for the first time.
- The times are from a sandbox, not from the PC of the owner: a live
  island 0.8 ms (1200 px wide), a step of 200 flakes 0.06 ms.

## Not done

- The zone of the chats list and the sheet of the main menu are made as
  before.
- No new glass surfaces: the places without the glass need screenshots.

## How to check

1. Scroll a long chat with a pinned message, with and without the snow.
2. Turn the snow on, open and close the main menu, a box, the emoji panel,
   resize the window: no trails of the flakes.
3. Use the app for a minute and send `telewhite_perf.txt`.
