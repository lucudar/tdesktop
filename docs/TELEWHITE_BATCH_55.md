# Telewhite batch 55: the speed of the glass, the button under a chat

On top of the batch 54 (PR #41).

## Why

The build b67 lagged while a chat was scrolled. On every step of the scroll
each glass bar of the chat (the header, the pinned message, the input
capsule) was made again: `LiquidBody()` counted every pixel of the bar in
the floating point, the shadow and the rim were stroked as paths. It took
6-8 ms for a bar of 1500 px, 18-25 ms for a step.

## What is done

- `telewhite/telewhite_liquid_fast.h`: `LiquidFastBody()` makes the same
  glass of the reduced blurred backdrop right away, in the integers. The
  color of the body and the saturation are mixed into the small picture, a
  row of the island is stretched from two of its rows, the lens along a
  straight side is a shift of those rows, only the corners are counted for
  a pixel from a table kept for the form. The look is the same (the
  difference is 0.6 of a level on the average), a bar takes 0.7-0.9 ms.
- The shadow and the rim of a bar are kept as a picture (`LiquidDecoFor`),
  the rim of the input capsule is a part of its frame.
- `GlassScroll`: the bars are left alone when the messages under them are
  the same as before, a glass that took more than 5 ms is made again not
  sooner than in three of its times (the list itself keeps scrolling).
- `SheetFrost()`: `LiquidStretch()` instead of `QImage::scaled()`, 7 ms
  instead of 20 ms for a window of 1911x1035 on every show of a layer.
- The button that is shown under a chat instead of the field ("Mute",
  "Join", "Start", "Unblock") lies on the glass capsule: the chat paints
  the glass, `Ui::FlatButton` paints its text only (the properties
  `telewhiteGlassCapsule` and `telewhiteGlassRadius`).

## Not here

The settings and a profile are not see-through yet, the cards inside of
the settings, the popup menus in the new form, the player bar, the media
viewer and the calls.
