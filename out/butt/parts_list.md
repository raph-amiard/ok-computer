# Cut list - retro kid computer enclosure

Material: 6.0 mm plywood. Outside size: **329 W x 342 D x 263 H mm**. Sheets: 4 x 600 x 400 mm.

| Part | Qty | Size (mm) | Notes |
|---|---|---|---|
| base | 1 | 317.0 x 336.3 | Bottom. SBC tray screws through it from below. |
| back | 1 | 317.0 x 214.3 | Removable: screwed to the battens. Has the I/O hatch. |
| back_slope | 1 | 317.0 x 39.6 | Chamfer between roof and back, ventilation slots. |
| top | 1 | 317.0 x 100.0 | Roof. Overhangs the screen face like a brow. |
| face | 1 | 317.0 x 193.9 | Screen bezel with the display window. |
| deck_front | 1 | 317.0 x 22.0 | Deck strip in front of the keyboard. |
| deck_back | 1 | 317.0 x 42.0 | Deck strip between keyboard and screen (cable notch). |
| front | 1 | 317.0 x 44.0 | Low front panel under the deck. |
| kb_shelf | 1 | 317.0 x 88.0 | Keyboard rests on it. |
| screen_frame | 2 | 258.0 x 166.0 | Glued behind the face, 2 layers form the screen pocket. |
| screen_retainer | 1 | 258.0 x 166.0 | Screwed onto the pocket frames, clamps the screen. |
| sbc_tray | 1 | 107.0 x 82.0 | Swappable: re-cut for a new board. Screwed from under the base. |
| io_plate | 1 | 124.0 x 60.0 | Swappable I/O plate, cut its opening to match your board's ports. |
| batten | 4 | 15.0 x 211.8 | 2 layers glued to each side wall; back panel screws in. |
| side | 2 | 342.3 x 263.4 | Side profile, 2 identical (flip one). |

Total: 20 pieces. Joints: **butt**.

## Corner strips (12 x 12 mm square, bought)

Glue one strip on each side wall, in the inside corner of each panel, then glue the panel onto it.

| For panel | Qty | Length (mm) |
|---|---|---|
| back_slope | 2 | 16 |
| top | 2 | 76 |
| face | 2 | 170 |
| deck_back | 2 | 18 |
| front | 2 | 20 |
| kb_shelf | 2 | 64 |
| base | 2 | 242 |

Total strip length: 1.21 m.

## Side panel outline

Corner points of the side profile (Y = depth from the front, Z = height), counter-clockwise, for marking out by hand:

| Point | Y (mm) | Z (mm) |
|---|---|---|
| A0 | 0.0 | 0.0 |
| A1 | 342.3 | 0.0 |
| A2 | 342.3 | 226.3 |
| A3 | 310.5 | 258.2 |
| A4 | 210.7 | 263.4 |
| A5 | 169.1 | 67.8 |
| A6 | 0.0 | 50.0 |

## Hardware

- 4 x M3 screws + 4 x M3 brass standoffs (6 mm) for the board
- 4 x short wood screws (3 x 10 mm) tray -> base, from below
- 4 x wood screws (3 x 12 mm) screen retainer -> pocket frames
- 4 x wood screws (3 x 12 mm) I/O plate -> back panel
- 4 x wood screws (3 x 16 mm) back panel -> battens (pre-drill the battens)
- panel-mount DC jack (11 mm hole)
- 1 x 80 x 80 x 25 mm 5 V fan (e.g. Noctua NF-A8 5V), mounted inside the back panel, blowing OUT; 4 fan screws through the back panel
- XU4 heatsink 40 x 40 x 25 mm (Hardkernel 'tall blue', the XU4Q one) + thermal paste, replaces the stock fan heatsink
- a small 2-pin connector on the fan lead, so the back panel can come off
- wire fan guard (80 mm)
- wood glue, 4 rubber feet at least 10 mm tall (the air comes in under the base), thin foam tape to take up slack around the screen

## Cooling

- Air path: 1760 mm2 of intake slots in the base in front of the board -> up through the heatsink fins -> out through the 80 mm fan in the back panel.
- Fan centre 106 mm above the bottom of the back panel, frame bottom at 66 mm (just above the I/O plate). Heatsink top at 46 mm.
- Grille: one round hole (hole saw) + wire guard.
- The back slope has no vents on purpose: an opening next to the fan would let it pull air in from there instead of across the board.

## Fit check (automatic 3D interference test)

- No overlapping pieces or components found.
- Screen pocket depth 12.0 mm for a 10.0 mm screen edge (slack 2.0 mm: shim with foam tape).
