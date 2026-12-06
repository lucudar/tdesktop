# Telewhite, batch 54: everything in the glass, part 1

Wkn approved the full mockups of 06.12.2026 (22 frames). The work is
split into three batches: 54 (this one), 55 (the controls and the bars of
a chat), 56 (the media viewer, the calls, the notifications).

## What is done

- The material v3 (`telewhite_liquid.h`, feature `glass-v3`). The corners
  are continuous: a corner of the radius r is a piece of a superellipse in
  a box of 1.5 r (`LiquidCornerFor`, `LiquidPath`, `LiquidEdgeAt`), a
  capsule and a circle stay round. The body is deeper (less white in it),
  the bevel became a glow, the lens is 5 px instead of 9, a grain hides
  the banding, the rim is lit from the top left.
- The chats list goes under the glass (`glass-list-zone`). The rows that
  are scrolled away are painted in the zone over the list, blurred and
  fading to the top, the search, the menu button and the folders are
  glass islands over them. The zone is made on every step of the scroll
  (under 1 ms at 100% scale): `ListZone`, `ListZoneOverlay` in
  `telewhite_frame.h`. The field of the search paints no background.
- The boxes and the layers (`glass-frames`). A box is a glass sheet: the
  dimmed frost of the window under 84% of its color (a light theme keeps
  the box solid, its content fills parts of it with the same color). A
  box, the settings and a profile get the continuous corners of 20 px
  and the rim: `SheetFrame`, a transparent child over the content. All of
  it works only over the frost of the window, which is now made before
  the layers are grabbed for the animation.

## What is not here

The cards inside of the settings, the buttons, the toggles, the fields
and the bars of a chat are batch 55. The settings and a profile are not
seen through: their content is solid.

## How to check

1. The chats list: scroll it, the rows are seen under the search and the
   folders. The search field has no dark rectangle, the text is typed as
   before. A forum and the archive look as before.
2. A chat: the corners of the header, of the pinned bar and of the menu
   are smoother, the glass is deeper, there are no bands on it.
3. Any dialog (delete a message, forward): rounder corners, a thin rim,
   no square tips in the corners.
4. The settings and a profile opened over the chat: rounder corners and
   the rim, nothing sticks out of the corners while the pages slide.
5. All of it in the dark, the AMOLED and the light theme.

Not compiled by MSVC before the push, not seen in the client.
