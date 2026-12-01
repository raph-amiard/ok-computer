# OK Computer

A retro computer for a kid, in a plywood enclosure.

![The enclosure, finger-joint version](out/finger/hq_hero_front.png)

<p align="center">
  <img src="out/finger/hq_hero_back.png" width="32%" alt="Back view">
  <img src="out/finger/hq_side_cutaway.png" width="32%" alt="Side cutaway">
  <img src="out/finger/hq_exploded.png" width="32%" alt="Exploded view">
</p>

An all-in-one computer inspired by the TRS-80 Model 4. A 10.1" HAMTYSAN touch screen sits in a hooded face,
and a G-Lab Keyz Hydrogen keyboard is sunk into the sloped deck. The single-board computer (an Odroid XU4 for
now) sits on a swappable tray. None of its ports reach the outside: panel-mount extensions bring USB and
Ethernet to fixed holes in the panels, so a new board only needs a new tray. The electronics are listed in
[`parts_connectivity.md`](parts_connectivity.md).

## Dependencies

| Software | Needed for | Tested with |
|---|---|---|
| Python 3.10+ | everything | 3.12 |
| Python packages in [`requirements.txt`](requirements.txt) (shapely 2, numpy, matplotlib, ezdxf, Pillow) | the model, cut files, previews | see `requirements.txt` |
| [OpenSCAD](https://openscad.org) | the quick `render_*.png` renders (skipped if missing) | 2021.01 |
| [Blender](https://www.blender.org) | the `--blender` renders only (skipped if missing) | 5.3 |

```
pip install -r requirements.txt
```

OpenSCAD and Blender must be on the `PATH` as `openscad` and `blender` (their default Windows install
folders are also searched). The Blender labels use Segoe UI or Arial if present, otherwise DejaVu Sans.

## Usage

`enclosure.py` is the single source of truth. Every piece is defined **flat** (a 2D outline with its tabs,
slots and holes) together with its position in 3D, so the cut files and the 3D model always match. All
parameters are in the `P` dict at the top of the file.

```
python enclosure.py                       # finger joints (laser/CNC), with OpenSCAD renders
python enclosure.py --joints=butt         # flat panels for hand cutting
python enclosure.py --no-render           # faster: skip the PNG renders
python enclosure.py --blender             # + high-quality Blender renders (Cycles, ~1-2 min on a GPU)
python enclosure.py --blender --fast      # same with EEVEE, preview quality
```

Each run also does a **3D interference check**: it slices the model every 1 mm across the width and reports
any piece or component (screen, keyboard, board) that overlaps another. It also prints how much wood is left
between each jack hole and the nearest edge, finger-joint notch or other hole, and warns below `min_web`
(4 mm).

### Joint styles

- **finger** (default): every panel around the profile has tabs that go through notches in the side panels.
  Self-aligning and strong. Needs a laser or CNC.
- **butt**: every panel is a plain rectangle (only straight cuts, plus the screen window and keyboard well),
  butted between the two sides. A square pine strip (`cleat`, 12 x 12 mm by default) is glued along each
  inside corner. The strips are auto-shortened so they don't hit each other, the back battens or the parts
  mounted on the walls; their lengths are in `parts_list.md`. The side outline is given as a table of corner
  points for marking out by hand.

### Outputs

In `out/finger/` or `out/butt/`:

| File | What |
|---|---|
| `sheet_N.svg` / `sheet_N.dxf` | nested cut sheets (red / layer CUT = cut, blue / layer LABEL = part names, don't cut) |
| `parts/*.dxf`, `parts/*.svg` | each unique part on its own |
| `parts_list.md` | cut list, hardware, fit-check result |
| `assembly.scad` | 3D assembly. In OpenSCAD, use Window > Customizer to explode it or hide the sides / roof |
| `render_*.png`, `section_views.png`, `section_cooling.png`, `sheets_preview.png` | quick previews |
| `layout.png` | the base seen from above with every part on it, plus the back panel and both side walls with their holes |
| `hq_*.png`, `okcomputer.blend` | Blender renders (`--blender`): front and back, side cutaway, exploded, keyboard and speaker close-ups, plus the scene to orbit in Blender |
| `scene.json` | every piece's outline and 3D frame, read by `render_blender.py` |

### Blender renders

`render_blender.py` rebuilds every wood piece from `scene.json` with birch grain and visible plywood layers
on the edges (laser-burnt in finger mode). It replaces the component boxes with detailed models: a 65 %
AZERTY keyboard, the screen showing an image, the XU4 with its ports and heatsink, the fan, the two speakers
(rim, rubber surround, cone, magnet, and their wires to the amplifier), the USB and RJ45 panel extensions,
the power button, screws, the DC jack and cord, and rubber feet.

To show your own screen image, put a 1024 x 600 screenshot at `assets/screen.png`; it is stretched to the
active area. Otherwise a generated placeholder (`assets/screen_placeholder.png`) is used.

## Construction

- **The case is exactly as wide as the keyboard** (`W = kb_w + kb_side_clr + 2t`). The keyboard drops between
  the two side walls onto a shelf, between a front and a back deck strip. Its cable runs under the back strip
  through a small notch (`kb_cable_notch`). If the plug doesn't clear, set `kb_cable_gap` to open a gap.
- The profile is six panels: base, square back, roof, screen face, deck, front. `top_len` (roof length) sets
  the depth and `face_len` mostly sets the height. The minimum is about `top_len=40` (the fan behind the
  screen); the interference check flags anything shorter.
- Where two profile panels meet at an angle they are butted and glued. On the obtuse outside corners this
  leaves a small V-groove to sand or fill.
- **The back panel is removable.** It is not glued: 4 screws go into vertical battens (2 layers of plywood)
  glued inside each side wall. The screen goes in through that opening.
- **Screen:** the face has a window slightly larger than the active area. Pocket frames glued behind it hold
  the screen edges, and a screwed-on retainer frame clamps it.
- **Board:** mounted with standoffs on `sbc_tray`, which screws to the base from below. For a new board,
  change the `sbc_*` parameters and re-cut only the tray. Its port edge sits `sbc_back_gap` (45 mm) from the
  back panel, so the plugs and their cable bends fit.
- **Panel jacks** (positions and sizes in the "panel jacks" section of `P`). Nothing is on the front, so
  the mouse and headphone cables don't trail across the desk in front of the keyboard.
  - right side (mouse side): dual USB extension, low under the keyboard shelf;
  - left side: headphone jack and power button, at the same height, away from the mouse hand. The
    headphone hole is 10 mm, wider than the jack, so the plug reaches through 6 mm of wood. Widen
    `hp_hole_d` if your plug's body is fatter;
  - face: two speakers, left and right of the screen, dropped into 31.5 mm cut-outs from the front with the
    cone open. The screen frame is only `frame_side` (6 mm) wide on the sides to make room, so its retainer
    screws sit in the top and bottom borders;
  - back: 12 V DC jack and RJ45 extension side by side under the fan grille.
- **Inside, on the base** (see `layout.png`):
  - the audio board (headphone jack + amplifier on perfboard) on 4 short spacers, screwed from under the
    base, against the left wall right behind the headphone hole;
  - the 5 V converter and the USB hub, each held by 2 cable ties through slot pairs in the base.
- **Cooling** (no noisy stock fan): the XU4 gets the 40 x 40 x 25 mm passive "tall blue" heatsink
  (Hardkernel, from the XU4Q), and an 80 mm 5 V fan is screwed inside the back panel, above the board's
  plugs, blowing **out**. Air comes in through slots in the base in front of the board, rises through the
  heatsink fins and leaves through the fan, so the case must stand on feet (`feet_h`, 10 mm). There are no
  vents up high on purpose, so the fan doesn't just pull air in next to itself. The grille is a hex pattern of
  holes with finger joints, or one hole-saw hole plus a wire guard in butt mode (`fan_grille`). Put a small
  connector on the fan lead so the back panel comes off. `section_cooling.png` shows the air path.

## Suggested assembly order

1. Glue the screen frames behind the face (use the screw holes to align them).
2. Drop the speakers into the face from the front and glue them from behind (a bead of hot glue or silicone
   around the body). Fit the dual USB into the right wall and the power button into the left one.
3. Dry-fit everything first. Then glue base + front + deck + face + top + keyboard shelf into one side, add
   the other side, clamp, and check that it's square.
4. Glue the battens to the side walls (2 layers each side), using the back panel as a spacer.
5. Mount the screen and its retainer, the board on its tray, the audio board, the converter and the hub. Fit
   the DC jack and the RJ45 extension into the back panel. Cable up, then screw the back on.

## Before cutting: measure these

Already measured: keyboard 316 x 104 x 30, screen outer 234 x 142. Still estimates:

- **plywood thickness `t`.** "6 mm" sheets are often 5.5-6.2 mm. The case width and the joints depend on it.
- **screen:** edge thickness `scr_edge_thk`, total thickness `scr_thk`, and where the visible area sits
  (`act_w`, `act_h`, `act_dx`, `act_dy`; the bottom bezel is often thicker).
- **keyboard:** total height `kb_h` (30) and key height `kb_keys_h` (10). The keyboard case sits
  `kb_key_inset` (1 mm) below the deck surface so only the keys stick out. Also where the cable leaves it.
- **Odroid XU4 mounting holes `sbc_holes`** (currently a guess), where the SoC sits (`hs_dx`, `hs_dy`:
  heatsink centre vs board centre) and how tall the port strip is (`sbc_port_h`).
- **the panel parts, once they arrive:** RJ45 and dual USB extensions (opening, screw spacing, body size:
  `rj45_*`, `usb_*`), the FS352 jack height (`hp_z` follows from spacer + board + jack), and the USB hub
  (`hub`). Also check that the DC jack, power button and RJ45 threads and screws are long enough for 6 mm wood.
- your laser's kerf (`kerf`) and sheet size (`sheet_w`, `sheet_h`).

Test-cut one corner (a side offcut and a few tabs) to tune `fit` before cutting the whole set.
