# Cut list - retro kid computer enclosure

Material: 6.0 mm plywood. Outside size: **329 W x 287 D x 245 H mm**. Sheets: 3 x 600 x 400 mm.

| Part | Qty | Size (mm) | Notes |
|---|---|---|---|
| base | 1 | 317.0 x 280.8 | Bottom. SBC tray screws through it from below. |
| back | 1 | 317.0 x 228.0 | Removable: screwed to the battens. DC jack, RJ45, fan grille. |
| top | 1 | 317.0 x 90.0 | Roof, from the screen face to the back. Covers the back panel's top edge. |
| face | 1 | 317.0 x 175.9 | Screen bezel with the display window and the 2 speaker cut-outs. |
| deck_front | 1 | 317.0 x 22.0 | Deck strip in front of the keyboard. |
| deck_back | 1 | 317.0 x 32.0 | Deck strip between keyboard and screen (cable notch). |
| front | 1 | 317.0 x 44.0 | Low front panel under the deck (plain: the jacks are on the sides). |
| kb_shelf | 1 | 317.0 x 88.0 | Keyboard rests on it. |
| screen_frame | 2 | 247.0 x 166.0 | Glued behind the face, 2 layers form the screen pocket. |
| screen_retainer | 1 | 247.0 x 166.0 | Screwed onto the pocket frames, clamps the screen. |
| sbc_tray | 1 | 107.0 x 82.0 | Swappable: re-cut for a new board. Screwed from under the base. |
| batten | 4 | 15.0 x 225.5 | 2 layers glued to each side wall; back panel screws in. |
| side_L | 1 | 286.8 x 244.7 | Left side profile, with the headphone and power button holes. |
| side_R | 1 | 286.8 x 244.7 | Right side profile: same as the left one (mirrored), plus the dual USB cut-out. |

Total: 18 pieces. Joints: **butt**.

## Corner strips (12 x 12 mm square, bought)

Glue one strip on each side wall, in the inside corner of each panel, then glue the panel onto it.

| For panel | Qty | Length (mm) |
|---|---|---|
| top | 2 | 56 |
| face | 2 | 60 |
| face | 2 | 60 |
| front | 2 | 20 |
| kb_shelf | 2 | 56 |
| base | 2 | 26 |
| base | 2 | 126 |

Total strip length: 0.81 m.

## Side panel outline

Corner points of the side profile (Y = depth from the front, Z = height), counter-clockwise, for marking out by hand:

| Point | Y (mm) | Z (mm) |
|---|---|---|
| A0 | 0.0 | 0.0 |
| A1 | 286.8 | 0.0 |
| A2 | 286.8 | 240.0 |
| A3 | 197.0 | 244.7 |
| A4 | 159.1 | 66.7 |
| A5 | 0.0 | 50.0 |

## Hardware

- 4 x M3 screws + 4 x M3 brass standoffs (6 mm) for the board
- 4 x short wood screws (3 x 10 mm) tray -> base, from below
- 4 x wood screws (3 x 12 mm) screen retainer -> pocket frames
- 4 x wood screws (3 x 16 mm) back panel -> battens (pre-drill the battens)
- M3 screws + nuts: 2 for the RJ45 extension, 2 for the dual USB extension, 4 for the audio board (on 3 mm spacers, from under the base)
- cable ties through the slot pairs in the base: 2 for the 5 V converter, 2 for the USB hub
- the 2 speakers drop into their cut-outs in the face from the front; glue them with a bead of hot glue or silicone around the body, from behind
- electronics and their panel holes: see ../../parts_connectivity.md
- 1 x 80 x 80 x 25 mm 5 V fan (e.g. Noctua NF-A8 5V), mounted inside the back panel, blowing OUT; 4 fan screws through the back panel
- XU4 heatsink 40 x 40 x 25 mm (Hardkernel 'tall blue', the XU4Q one) + thermal paste, replaces the stock fan heatsink
- a small 2-pin connector on the fan lead, so the back panel can come off
- wire fan guard (80 mm)
- wood glue, 4 rubber feet at least 10 mm tall (the air comes in under the base), thin foam tape to take up slack around the screen

## Cooling

- Air path: 1760 mm2 of intake slots in the base in front of the board -> up through the heatsink fins -> out through the 80 mm fan in the back panel.
- Fan centre 82 mm above the bottom of the back panel, frame bottom at 42 mm (above the board's plugs). Heatsink top at 46 mm.
- Grille: one round hole (hole saw) + wire guard.
- No other vents up high on purpose: an opening next to the fan would let it pull air in from there instead of across the board.

## Fit check (automatic 3D interference test)

- No overlapping pieces or components found.
- Screen pocket depth 12.0 mm for a 10.0 mm screen edge (slack 2.0 mm: shim with foam tape).
