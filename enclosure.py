#!/usr/bin/env python3
"""
Parametric plywood enclosure for a small retro all-in-one computer
(TRS-80 Model 4 inspired): 10.1" touch screen in a hood, 60% keyboard
sunk into a sloped front deck, single-board computer inside.

The design is built *flat first*: every piece is a 2D outline (with its
tabs, slots and holes) plus a placement in 3D. So the cut files and the 3D
model come from exactly the same geometry.

Run:   python enclosure.py            (writes everything to ./out)
       python enclosure.py --no-render  (skip OpenSCAD PNG renders)

Coordinates (3D): X = width (left->right), Y = depth (front->back), Z = up.
The "profile" is the side silhouette in the (Y, Z) plane.
"""
import math
import os
import shutil
import subprocess
import sys
from dataclasses import dataclass

import numpy as np
import shapely
from shapely import affinity
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")

# ----------------------------------------------------------------------------
# PARAMETERS  (all in mm / degrees).  Items marked MEASURE are estimates.
# ----------------------------------------------------------------------------
P = dict(
    # --- joinery ---
    # "finger": tabs through notches in the sides (laser / CNC).
    # "butt":   plain rectangles butted against the sides, held by glued square
    #           corner strips (hand saw / jigsaw friendly, a bit less rigid).
    joints="finger",
    cleat=12.0,        # butt mode: square strip size (buy e.g. 12x12 mm pine)

    # --- material / cutting ---
    t=6.0,             # plywood thickness (measure your sheet! nominal 6 is often 5.6-6.2)
    kerf=0.0,          # laser kerf (full cut width). 0 = your laser software compensates
    fit=0.1,           # extra gap per side in slots/notches (0.05 = tight, 0.15 = loose)
    tab_len=22.0,      # target finger/tab length along an edge
    tab_margin=10.0,   # keep tabs this far from panel ends

    # --- overall shape (side profile) ---
    W=None,                # outside width; None = keyboard width + kb_side_clr + 2 sides (snug)
    front_h=50.0,          # front panel height
    deck_len=160.0,       # sloped keyboard deck length
    deck_slope=6.0,        # deck angle (deg, rising towards the back)
    face_len=182.0,       # screen face length
    face_tilt=12.0,        # screen tilt back from vertical (deg)
    top_len=90.0,        # top (roof) length, from the face to the back panel (sets the depth)
    top_slope=3.0,         # roof slope down towards the back (deg)

    # --- keyboard: The G-Lab Keyz Hydrogen (measured) ---
    # The keyboard sits directly between the two side panels: the case is
    # exactly as wide as the keyboard + kb_side_clr + 2 x t.
    kb_w=316.0, kb_d=104.0, kb_h=30.0,   # outer size incl. keycaps
    kb_keys_h=10.0,        # how much of kb_h is keys (above the keyboard's own case)
    kb_key_inset=1.0,      # keyboard case top this far below the deck surface (only the keys stick out)
    kb_side_clr=1.0,       # total left+right play between keyboard and side walls
    kb_clr=1.0,            # gap in front of / behind the keyboard
    kb_front_margin=22.0,  # deck strip in front of the keyboard
    kb_cable_gap=0.0,      # extra open gap behind keyboard (0 = cable goes under the back strip)
    kb_cable_notch=(0.0, 24.0, 10.0),  # notch in the back deck strip for the cable: (x offset, width, depth)
    kb_sink=None,          # keyboard bottom below the deck surface (None = kb_h - kb_keys_h + kb_key_inset)

    # --- screen: HAMTYSAN 10.1" 1024x600 ---
    scr_w=234.0, scr_h=142.0,    # outer size of the screen module (measured)
    scr_edge_thk=10.0,           # thickness at the edges (where it gets clamped)
    scr_thk=20.0,                # total thickness incl. driver board bump
    act_w=222.72, act_h=125.28,  # visible (active) area
    act_dx=0.0, act_dy=0.0,      # active area offset from module centre (+x right, +y up)
    win_margin=1.0,              # window bigger than active area by this, per side
    scr_clr=0.5,                 # gap around screen in its pocket
    frame_border=12.0,           # width of the pocket frames above and below the screen
    frame_side=6.0,              # ... and left / right of it (narrow: leaves room for the speakers)
    retainer_lip=8.0,            # how far the retainer overlaps the screen back
    scr_offset=0.0,              # move screen up (+) / down (-) on the face

    # --- single-board computer: Odroid XU4 (MEASURE holes!) ---
    sbc_w=83.0, sbc_d=58.0,      # board size (x along width, y towards back)
    sbc_h=3.0,                   # PCB + chips (heatsink and ports modelled separately)
    sbc_port_d=16.0, sbc_port_h=17.0,  # port strip along the back edge (USB3 stack, RJ45, HDMI)
    # heatsink: Hardkernel 40 x 40 x 25 mm "tall blue" (the XU4Q passive one)
    hs_w=40.0, hs_d=40.0, hs_h=25.0,
    hs_dx=0.0, hs_dy=-8.0,       # heatsink centre offset from board centre (MEASURE: over the SoC)
    hs_z=3.0,                    # heatsink base above PCB bottom (PCB + SoC + paste)
    # mounting holes, from the board's front-left corner (VERIFY on your board)
    sbc_holes=[(3.5, 3.5), (79.5, 3.5), (3.5, 54.5), (79.5, 54.5)],
    sbc_hole_d=3.2,              # M3
    sbc_x_offset=50.0,           # board centre right of case centre
    sbc_back_gap=45.0,           # gap between board and back panel (room for the plugs + cable bends)
    standoff_h=6.0,              # standoff height between tray and PCB
    tray_margin=12.0,

    # --- panel jacks (none of the board's ports reach the outside: panel-mount extensions) ---
    # Positions: "u" = distance from the inside of the LEFT side wall (as seen from the front),
    # "y" = depth from the front of the case, "z" = centre height above the bottom of the case.
    # Nothing on the front: the cables (mouse, headphones) leave on the sides.
    # Sizes marked MEASURE are guesses until the parts arrive.
    min_web=4.0,                                   # warn if less wood than this is left next to a jack hole
    # back panel
    # DC jack + RJ45 side by side at the same height, the pair centred under the fan grille
    back_io_z=26.0, back_io_gap=40.0,              # centre height, DC-to-RJ45 centre distance
    back_io_u=None,                                # pair centre (None = under the fan)
    dc_jack_d=8.0,                                 # Gotronic SC215: 8 mm hole
    dc_body=(12.0, 16.0),                          # body behind the panel: diameter, depth
    rj45_cut=(16.5, 14.0), rj45_screws=27.0,       # RJ45 extension: opening (w, h), screw spacing (MEASURE)
    rj45_body=(20.0, 18.0, 32.0),                  # body w, h, depth incl. cable (MEASURE)
    # right side wall (mouse side), under the keyboard shelf
    usb_cut=(15.0, 16.5), usb_screws=30.0,         # dual stacked USB: opening (w, h), screw spacing (MEASURE)
    usb_y=110.0, usb_z=19.0, usb_body=(17.0, 17.0, 35.0),
    # left side wall, under the keyboard shelf (headphone cable away from the mouse hand)
    hp_hole_d=10.0,               # headphone hole: wide enough for the plug body to enter the 6 mm wood
    hp_y=100.0,                   # (its height follows from the audio board: spacer + board + jack)
    power_btn_d=5.0,              # Gotronic R1381B: 5 mm hole
    btn_dy=-50.0, btn_z=None,     # button vs the headphone hole: y offset (in front of it: the audio board
                                  # is behind), height (None = same height as the jack, so they line up)
    # face, left and right of the screen (centred in the strip between side wall and screen frame)
    # surface mounted from the front (cone open, no grille)
    spk_d=32.0, spk_depth=14.5,   # Dayton Audio CE32A-8: flange 32 mm round, 14.5 mm deep overall
    spk_cut_d=31.5,               # Dayton's baffle cut-out
    spk_flange=1.0,               # flange thickness proud of the face (MEASURE)
    # inside, on the base
    audio_board=(50.0, 40.0),     # perfboard cut to size (w, d): headphone jack + amplifier
    audio_spacer=3.0,             # Gotronic plastic spacers (3 mm long)
    conv=(34.0, 67.0, 22.0), conv_u=32.0,          # Joy-IT 12->5 V converter, cable-tied to the base
    hub=(35.0, 90.0, 15.0), hub_u=80.0,            # your spare USB hub (w, d, h) (MEASURE)
    tie_slot=(2.5, 5.0),          # cable-tie slot pairs in the base

    # --- cooling: 80 mm case fan on the back panel, exhausting ---
    # Air comes in through the base slots in front of the board, rises through the
    # heatsink fins and leaves through the fan. No other openings up high, so the fan
    # can't short-circuit by pulling air in right next to itself.
    fan_size=80.0, fan_thk=25.0,
    fan_pitch=71.5,              # screw hole spacing (71.5 for 80 mm fans)
    fan_screw_d=4.5,             # clearance hole for fan screws
    fan_z0=42.0,                 # fan frame bottom above the bottom of the case (clears the board's plugs)
    fan_x_offset=None,           # fan centre right of case centre (None = above the board)
    fan_grille="auto",           # "holes" = hex hole grille, "open" = one round hole + wire guard,
                                 # "auto" = holes for finger joints, open for butt (hole saw)
    grille_hole_d=6.0, grille_pitch=8.0,
    intake_slots=11,             # base slots in front of the board (4 x 40 mm each)
    feet_h=10.0,                 # rubber feet height: keeps the base intake off the table

    # --- back panel fixing battens ---
    batten_w=15.0,

    # --- screws ---
    screw_clear=3.4, screw_pilot=2.5,

    # --- cut sheet layout ---
    sheet_w=600.0, sheet_h=400.0, sheet_gap=4.0,
)

def find_openscad():
    exe = shutil.which("openscad")
    if exe:
        return exe
    c = r"C:\Program Files\OpenSCAD\openscad.exe"
    return c if os.path.exists(c) else None

# ----------------------------------------------------------------------------
# small geometry helpers
# ----------------------------------------------------------------------------
def rad(d):
    return math.radians(d)


def unit(a):
    return np.array([math.cos(a), math.sin(a)])


def rot90(v):
    return np.array([-v[1], v[0]])


def v2(x, y):
    return np.array([float(x), float(y)])


def circle(x, y, d):
    return Point(x, y).buffer(d / 2, quad_segs=24)


def rect_c(cx, cy, w, h):
    return box(cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2)


WOOD = "#d9b382"
WOOD2 = "#c99e6a"
WOOD3 = "#b8895a"
CMP = "#555555"   # bought electronic parts


@dataclass
class Piece:
    name: str          # instance name
    part: str          # cut-part id ("" for components)
    shape: Polygon     # 2D outline in local (u, v)
    O: np.ndarray      # 3D origin
    U: np.ndarray      # 3D direction of local u
    V: np.ndarray      # 3D direction of local v
    N: np.ndarray      # 3D direction of thickness
    w0: float          # thickness starts at w0 along N
    thk: float
    color: str = WOOD
    kind: str = "cut"  # "cut" or "component"
    explode: tuple = (0.0, 0.0, 0.0)
    note: str = ""

    def to3d(self, u, v, w=0.0):
        return self.O + u * self.U + v * self.V + (self.w0 + w) * self.N


def tab_intervals(a, b, P):
    """Spread tabs along [a, b] with roughly equal tabs and gaps."""
    L = b - a
    m = P["tab_margin"]
    if L - 2 * m < 12:
        m = L * 0.2
    avail = L - 2 * m
    tl = P["tab_len"]
    n = max(1, int((avail + tl) / (2 * tl)))
    if n == 1:
        w = min(tl, avail)
        c = (a + b) / 2
        return [(c - w / 2, c + w / 2)]
    w = min(tl, avail / (2 * n - 1))
    step = (avail - w) / (n - 1)
    return [(a + m + i * step, a + m + i * step + w) for i in range(n)]


# ----------------------------------------------------------------------------
# build the design
# ----------------------------------------------------------------------------
def finalize(P):
    """Fill in derived parameters (in place)."""
    if P.get("W") is None:
        P["W"] = P["kb_w"] + P["kb_side_clr"] + 2 * P["t"]
    if P.get("kb_sink") is None:
        P["kb_sink"] = P["kb_h"] - P["kb_keys_h"] + P["kb_key_inset"]
    assert P["joints"] in ("finger", "butt"), "joints must be 'finger' or 'butt'"
    return P


def build(P):
    finalize(P)
    t, W, fit = P["t"], P["W"], P["fit"]
    finger = P["joints"] == "finger"
    inner = W - 2 * t
    if inner < P["kb_w"]:
        raise SystemExit(f"case too narrow for the keyboard ({inner:.1f} < {P['kb_w']:.1f})")
    pieces = []
    side_cuts = []
    cleats = []   # butt mode: (panel name, length)
    info = {}

    # ---- side profile (counter-clockwise in the Y/Z plane) ----
    A6 = v2(0, P["front_h"])
    A5 = A6 + P["deck_len"] * unit(rad(P["deck_slope"]))
    A4 = A5 + P["face_len"] * v2(math.sin(rad(P["face_tilt"])), math.cos(rad(P["face_tilt"])))
    A3 = A4 + P["top_len"] * unit(rad(-P["top_slope"]))
    D = A3[0]
    A1, A0 = v2(D, 0), v2(0, 0)
    VERT = [A0, A1, A3, A4, A5, A6]
    NAMES = ["base", "back", "top", "face", "deck", "front"]
    iTOP, iFACE, iDECK = 2, 3, 4
    # Who covers each corner: 'in' = panel arriving at the vertex, 'out' = leaving it
    # (the top covers the back panel's top edge, so the back can come off)
    OWNER = {0: "in", 1: "in", 2: "out", 3: "in", 4: None, 5: "in"}
    nE = len(VERT)
    L = [float(np.linalg.norm(VERT[(i + 1) % nE] - VERT[i])) for i in range(nE)]
    E = [(VERT[(i + 1) % nE] - VERT[i]) / L[i] for i in range(nE)]
    s0, s1 = [0.0] * nE, list(L)
    for j in range(nE):
        ein, eout = E[(j - 1) % nE], E[j]
        turn = math.atan2(ein[0] * eout[1] - ein[1] * eout[0], float(ein @ eout))
        if turn <= 1e-9:
            continue  # concave/straight corner: both panels run to the vertex
        d = t / math.sin(turn)
        if turn < math.pi / 2 - 1e-9:
            d = min(d, t * math.tan(turn))
        if OWNER[j] == "in":
            s0[j] = d
        else:
            s1[(j - 1) % nE] = L[(j - 1) % nE] - d
    profile = Polygon([tuple(p) for p in VERT])
    info.update(D=D, H=max(p[1] for p in VERT), profile=VERT)

    def span_frame(p2, e):
        n = rot90(e)
        return (np.array([t, p2[0], p2[1]]), np.array([1.0, 0, 0]),
                np.array([0, e[0], e[1]]), np.array([0, n[0], n[1]]))

    SU, SV, SN = np.array([0.0, 1, 0]), np.array([0.0, 0, 1]), np.array([1.0, 0, 0])

    def add_span(name, part, p2, e, a, b, w0=0.0, open_edge=True, color=WOOD, tabs=True,
                 explode=None, note="", cleat=True):
        O, U, Vv, N = span_frame(p2, e)
        n = rot90(e)
        geoms = [box(0, a, inner, b)]
        if not finger and tabs and cleat:
            # square corner strips glued in the inside corner, left and right
            c = P["cleat"]
            ca, cb = a + c, b - c
            if cb - ca >= 15:
                q = Polygon([tuple(p2 + v * e + w * n) for v, w in
                             ((ca, w0 + t), (cb, w0 + t), (cb, w0 + t + c), (ca, w0 + t + c))])
                for sd, x0 in (("L", t), ("R", W - t - c)):
                    pc = Piece(f"cleat_{name}_{sd}", "cleat", q, np.zeros(3), SU, SV, SN, x0, c,
                               "#e8d39a", "buy", explode=(-0.5 if sd == "L" else 0.5, 0, 0))
                    pc.meta = dict(panel=name, p2=p2, e=e, n=n, w=(w0 + t, w0 + t + c), v=(ca, cb), side=sd)
                    pieces.append(pc)
        if finger and tabs:
            for ta, tb in tab_intervals(a, b, P):
                geoms += [box(-t, ta, 0, tb), box(inner, ta, inner + t, tb)]
                wa = w0 - 2.0 if open_edge else w0 - fit
                wb = w0 + t + fit
                va, vb = ta - fit, tb + fit
                side_cuts.append(Polygon([tuple(p2 + va * e + wa * n), tuple(p2 + vb * e + wa * n),
                                          tuple(p2 + vb * e + wb * n), tuple(p2 + va * e + wb * n)]))
        if explode is None:
            explode = tuple(-N)
        pc = Piece(name, part, unary_union(geoms), O, U, Vv, N, w0, t, color,
                   explode=explode, note=note)
        pieces.append(pc)
        return pc

    def add_local(name, part, frame_from, shape, w0, thk=None, color=WOOD2, kind="cut",
                  explode=None, note=""):
        """Extra piece sharing the frame of another piece (no tabs)."""
        f = frame_from
        pc = Piece(name, part, shape, f.O.copy(), f.U.copy(), f.V.copy(), f.N.copy(), w0,
                   t if thk is None else thk, color, kind, explode=explode or (0, 0, 0), note=note)
        pieces.append(pc)
        return pc

    # ---- the seven panels around the profile ----
    notes = {
        "base": "Bottom. SBC tray screws through it from below.",
        "back": "Removable: screwed to the battens. DC jack, RJ45, fan grille.",
        "top": "Roof, from the screen face to the back. Covers the back panel's top edge.",
        "face": "Screen bezel with the display window and the 2 speaker cut-outs.",
        "deck_front": "Deck strip in front of the keyboard.",
        "deck_back": "Deck strip between keyboard and screen (cable notch).",
        "front": "Low front panel under the deck (plain: the jacks are on the sides).",
    }
    # keyboard well: the deck is two strips, the keyboard sits between the side walls
    clr = P["kb_clr"]
    Ld, e5 = L[iDECK], E[iDECK]
    n5 = rot90(e5)
    f0 = P["kb_front_margin"]
    f1 = f0 + P["kb_d"] + 2 * clr + P["kb_cable_gap"]
    pan = {}
    for i, nm in enumerate(NAMES):
        if nm == "deck":
            pan["deck_front"] = add_span("deck_front", "deck_front", VERT[i], E[i], Ld - f0, s1[i],
                                         color=WOOD2, note=notes["deck_front"])
            pan["deck_back"] = add_span("deck_back", "deck_back", VERT[i], E[i], s0[i], Ld - f1,
                                        color=WOOD2, note=notes["deck_back"])
            continue
        pan[nm] = add_span(nm, nm, VERT[i], E[i], s0[i], s1[i], cleat=(nm != "back"),
                           color=WOOD if nm != "face" else WOOD2, note=notes[nm])

    # ---- keyboard: cable notch + shelf underneath ----
    nx, nw, nd = P["kb_cable_notch"]
    if nw > 0 and nd > 0:
        db = pan["deck_back"]
        db.shape = db.shape.difference(box(inner / 2 + nx - nw / 2, Ld - f1 - nd, inner / 2 + nx + nw / 2, Ld - f1 + 1))
    sh_a, sh_b = f0 + clr + 8, f0 + clr + P["kb_d"] - 8
    add_span("kb_shelf", "kb_shelf", A5 + P["kb_sink"] * n5, e5, Ld - sh_b, Ld - sh_a,
             open_edge=False, color=WOOD3, explode=(0, 0, -0.4),
             note="Keyboard rests on it." + (" Sits in closed slots in the sides." if finger else ""))
    kb_p = A6 - (f0 + clr) * e5 + P["kb_sink"] * n5
    pieces.append(Piece("keyboard", "", box(0, 0, P["kb_w"], P["kb_d"]),
                        np.array([W / 2 - P["kb_w"] / 2, kb_p[0], kb_p[1]]), np.array([1.0, 0, 0]),
                        np.array([0, -e5[0], -e5[1]]), np.array([0, -n5[0], -n5[1]]), 0.0, P["kb_h"],
                        "#eeeeee", "component", explode=(0, -0.3, 1.0)))

    # ---- screen: window, pocket frames, retainer ----
    face = pan["face"]
    sc = (s0[iFACE] + L[iFACE]) / 2 - P["scr_offset"]
    uc = inner / 2
    win = rect_c(uc + P["act_dx"], sc - P["act_dy"], P["act_w"] + 2 * P["win_margin"],
                 P["act_h"] + 2 * P["win_margin"])
    # speakers left and right of the screen, surface mounted: dropped into a full cut-out from the
    # front, the flange rests on the face and the cone is open (no grille in front of it)
    spk_u = (uc - (P["scr_w"] / 2 + P["scr_clr"] + P["frame_side"])) / 2
    fl = P["spk_flange"]
    for k, cu in enumerate((spk_u, inner - spk_u)):
        win = win.union(circle(cu, sc, P["spk_cut_d"]))
        add_local(f"speaker_{'LR'[k]}", "", face, circle(cu, sc, P["spk_cut_d"] - 0.3), 0.0,
                  P["spk_depth"] - fl, CMP, "component", explode=tuple(-face.N * 0.8))
        add_local(f"speaker_{'LR'[k]}_flange", "", face, circle(cu, sc, P["spk_d"]), -fl, fl, CMP,
                  "component", explode=tuple(-face.N * 0.8))
    info.update(spk_room=2 * spk_u - P["spk_d"])
    face.shape = face.shape.difference(win)
    fb = P["frame_border"]
    fw, fh = P["scr_w"] + 2 * P["scr_clr"] + 2 * P["frame_side"], P["scr_h"] + 2 * fb
    frame_outer = rect_c(uc, sc, fw, fh)
    # retainer screws in the top and bottom borders (the side borders are too narrow)
    hole_pos = [(uc + sx * (fw / 2 - 14), sc + sy * (fh / 2 - fb / 2)) for sx in (-1, 1) for sy in (-1, 1)]
    pocket = rect_c(uc, sc, P["scr_w"] + 2 * P["scr_clr"], P["scr_h"] + 2 * P["scr_clr"])
    n_layers = math.ceil((P["scr_edge_thk"] + 0.3) / t)
    fr_shape = frame_outer.difference(pocket).difference(unary_union([circle(x, y, P["screw_pilot"]) for x, y in hole_pos]))
    for k in range(n_layers):
        add_local(f"screen_frame_{k+1}", "screen_frame", face, fr_shape, t * (1 + k),
                  explode=tuple(face.N * (0.5 + 0.3 * k)),
                  note=f"Glued behind the face, {n_layers} layers form the screen pocket.")
    ret_shape = frame_outer.difference(rect_c(uc, sc, P["scr_w"] - 2 * P["retainer_lip"],
                                              P["scr_h"] - 2 * P["retainer_lip"]))
    ret_shape = ret_shape.difference(unary_union([circle(x, y, P["screw_clear"]) for x, y in hole_pos]))
    add_local("screen_retainer", "screen_retainer", face, ret_shape, t * (1 + n_layers), color=WOOD3,
              explode=tuple(face.N * 1.6), note="Screwed onto the pocket frames, clamps the screen.")
    add_local("screen", "", face, rect_c(uc, sc, P["scr_w"], P["scr_h"]), t, P["scr_edge_thk"],
              "#333333", "component", explode=tuple(face.N * 1.0))
    bump = rect_c(uc, sc, P["scr_w"] - 2 * P["retainer_lip"] - 4, P["scr_h"] - 2 * P["retainer_lip"] - 4)
    add_local("screen_driver", "", face, bump, t + P["scr_edge_thk"], P["scr_thk"] - P["scr_edge_thk"],
              "#3a6b3a", "component", explode=tuple(face.N * 1.0))
    info.update(n_screen_layers=n_layers, screen_gap=n_layers * t - P["scr_edge_thk"])
    # dressing data for the Blender renders: (frame piece, local u, v, w)
    dress = info.setdefault("dress", {})
    dress["retainer_screws"] = dict(frame="face", w=t * (2 + n_layers), pts=hole_pos)
    dress["active"] = dict(frame="face", c=(uc + P["act_dx"], sc - P["act_dy"]), w=P["act_w"], h=P["act_h"])
    dress["kb_cable"] = dict(x=inner / 2 + nx + t)

    # ---- SBC tray on the base ----
    base = pan["base"]
    Xc = W / 2 + P["sbc_x_offset"]
    ucb = Xc - t
    yb1 = D - t - P["sbc_back_gap"]
    yb0 = yb1 - P["sbc_d"]
    bx0 = ucb - P["sbc_w"] / 2
    tm = P["tray_margin"]
    tray_r = box(bx0 - tm, yb0 - tm, bx0 + P["sbc_w"] + tm, yb1 + tm)
    tx0, ty0, tx1, ty1 = tray_r.bounds
    tray_holes = [(x, y) for x in (tx0 + tm / 2, tx1 - tm / 2) for y in (ty0 + tm / 2, ty1 - tm / 2)]
    tray_shape = tray_r.difference(unary_union(
        [circle(bx0 + hx, yb0 + hy, P["sbc_hole_d"]) for hx, hy in P["sbc_holes"]]
        + [circle(x, y, P["screw_pilot"]) for x, y in tray_holes]))
    add_local("sbc_tray", "sbc_tray", base, tray_shape, t, color=WOOD3, explode=(0, 0, 0.6),
              note="Swappable: re-cut for a new board. Screwed from under the base.")
    base.shape = base.shape.difference(unary_union([circle(x, y, P["screw_clear"]) for x, y in tray_holes]))
    # intake slots in the base, in front of the tray (kept inside the case walls)
    ns = P["intake_slots"]
    vents = [box(ucb + k * 10 - 2, ty0 - 50, ucb + k * 10 + 2, ty0 - 10) for k in np.arange(ns) - (ns - 1) / 2]
    vents = [v for v in vents if v.bounds[0] > 8 and v.bounds[2] < inner - 8]
    base.shape = base.shape.difference(unary_union(vents))
    pcb_z = 2 * t + P["standoff_h"]
    add_local("sbc", "", base, box(bx0, yb0, bx0 + P["sbc_w"], yb1), pcb_z, P["sbc_h"],
              "#2f7d32", "component", explode=(0, 0, 0.9))
    add_local("sbc_ports", "", base, box(bx0, yb1 - P["sbc_port_d"], bx0 + P["sbc_w"], yb1),
              pcb_z + P["sbc_h"], P["sbc_port_h"] - P["sbc_h"], "#888888", "component", explode=(0, 0, 0.9))
    hs_c = (ucb + P["hs_dx"], (yb0 + yb1) / 2 + P["hs_dy"])
    hs = rect_c(hs_c[0], hs_c[1], P["hs_w"], P["hs_d"])
    add_local("heatsink", "", base, hs, pcb_z + P["hs_z"], P["hs_h"], "#3b6fd1", "component",
              explode=(0, 0, 1.1))
    dress["board"] = dict(frame="base", x0=bx0, y0=yb0, y1=yb1, w=P["sbc_w"], z=pcb_z, tray_z=2 * t,
                          holes=[(bx0 + hx, yb0 + hy) for hx, hy in P["sbc_holes"]], hs_c=hs_c,
                          hs=(P["hs_w"], P["hs_d"], P["hs_h"]), hs_z=pcb_z + P["hs_z"],
                          port_d=P["sbc_port_d"], port_h=P["sbc_port_h"], pcb_h=P["sbc_h"],
                          standoff_h=P["standoff_h"])
    dress["tray_screws"] = dict(frame="base", w=0.0, pts=tray_holes)
    dress["feet"] = dict(frame="base", h=P["feet_h"],
                         pts=[(x, y) for x in (25 - t, inner - 25 + t) for y in (25, D - 25)])
    info.update(intake_area=len(vents) * 4 * 40, hs_top=pcb_z + P["hs_z"] + P["hs_h"],
                hs_port_gap=(yb1 - P["sbc_port_d"]) - (hs_c[1] + P["hs_d"] / 2))

    # ---- back panel: DC jack + RJ45 extension (back panel v = height z) ----
    back = pan["back"]
    fs = P["fan_size"]
    fxo = P["sbc_x_offset"] if P["fan_x_offset"] is None else P["fan_x_offset"]
    fu = inner / 2 + fxo
    fu = min(max(fu, 2 * t + 2 + fs / 2), inner - 2 * t - 2 - fs / 2)   # stay clear of the battens
    io_u = fu if P["back_io_u"] is None else P["back_io_u"]
    dcu, dcz = io_u + P["back_io_gap"] / 2, P["back_io_z"]
    back_holes = [circle(dcu, dcz, P["dc_jack_d"])]
    jacks = {"DC jack": ("back", back_holes[0])}      # for the "wood left around each jack" check
    add_local("dc_jack", "", back, circle(dcu, dcz, P["dc_body"][0]), t, P["dc_body"][1],
              CMP, "component", explode=(0, -0.5, 0))
    rw, rh = P["rj45_cut"]
    ru, rz = io_u - P["back_io_gap"] / 2, P["back_io_z"]
    rj_screws = [(ru + s * P["rj45_screws"] / 2, rz) for s in (-1, 1)]
    back_holes += [rect_c(ru, rz, rw, rh)] + [circle(x, y, P["screw_clear"]) for x, y in rj_screws]
    jacks["RJ45"] = ("back", unary_union(back_holes[1:]))
    add_local("rj45_ext", "", back, rect_c(ru, rz, P["rj45_body"][0], P["rj45_body"][1]), t, P["rj45_body"][2],
              CMP, "component", explode=(0, -0.5, 0))
    # battens: vertical strips glued to the side walls, back panel screws into them
    bw = P["batten_w"]
    bz0 = t + 0.5
    bz1 = s1[1] - 1.0
    top_strip = Polygon([tuple(VERT[iTOP] + s * E[iTOP] + w * rot90(E[iTOP])) for s, w in
                         ((s0[iTOP], 0), (s1[iTOP], 0), (s1[iTOP], t), (s0[iTOP], t))])
    while box(D - t - bw, bz0, D - t, bz1).intersection(top_strip).area > 0:
        bz1 -= 1.0
    bz1 -= 1.0
    batten = box(D - t - bw, bz0, D - t, bz1)
    side_O = np.array([0.0, 0, 0])
    SU, SV, SN = np.array([0.0, 1, 0]), np.array([0.0, 0, 1]), np.array([1.0, 0, 0])
    for side, w0s, ex in (("L", (t, 2 * t), (-0.3, 0.6, 0)), ("R", (W - 2 * t, W - 3 * t), (0.3, 0.6, 0))):
        for k, w0 in enumerate(w0s):
            pieces.append(Piece(f"batten_{side}{k+1}", "batten", batten, side_O, SU, SV, SN, w0, t, WOOD3,
                                explode=ex, note="2 layers glued to each side wall; back panel screws in."))
    bv = [bz0 + 0.2 * (bz1 - bz0), bz0 + 0.8 * (bz1 - bz0)]
    back_holes += [circle(u, v, P["screw_clear"]) for u in (t, inner - t) for v in bv]

    # ---- 80 mm exhaust fan, inside the back panel, above the board's plugs ----
    fp = P["fan_pitch"]
    fv = P["fan_z0"] + fs / 2
    grille = P["fan_grille"]
    if grille == "auto":
        grille = "holes" if finger else "open"
    r_in = fs / 2 - 3
    if grille == "holes":
        g, hd = P["grille_pitch"], P["grille_hole_d"]
        for j in range(-12, 13):
            for i in range(-12, 13):
                x, y = (i + 0.5 * (j % 2)) * g, j * g * math.sqrt(3) / 2
                if math.hypot(x, y) + hd / 2 <= r_in and math.hypot(x, y) > 12:
                    back_holes.append(circle(fu + x, fv + y, hd))
    else:
        back_holes.append(circle(fu, fv, fs - 4))
    fan_holes = [(fu + sx * fp / 2, fv + sy * fp / 2) for sx in (-1, 1) for sy in (-1, 1)]
    back_holes += [circle(x, y, P["fan_screw_d"]) for x, y in fan_holes]
    fan_shape = rect_c(fu, fv, fs, fs).difference(circle(fu, fv, fs - 4))
    add_local("fan", "", back, fan_shape, t, P["fan_thk"], "#222222", "component", explode=(0, -0.8, 0))
    add_local("fan_hub", "", back, circle(fu, fv, 30), t, P["fan_thk"], "#444444", "component",
              explode=(0, -0.8, 0))
    info.update(dc_uz=(dcu, dcz), rj45_uz=(ru, rz), fan_grille=grille, fan_c=(fu + t, fv), fan_bottom=fv - fs / 2)
    dress["io"] = dict(frame="back", plate_screws=rj_screws, plate_w=0.0,
                       dc=(dcu, dcz), dc_d=P["dc_jack_d"], btn=None, btn_d=P["power_btn_d"])
    dress["back_screws"] = dict(frame="back", w=-0.0, pts=[(u, v) for u in (t, inner - t) for v in bv])
    dress["fan"] = dict(frame="back", c=(fu, fv), size=fs, thk=P["fan_thk"], w=t, screws=fan_holes,
                        grille=grille)
    back_solid = back.shape
    back.shape = back.shape.difference(unary_union(back_holes))

    # ---- right side wall: dual USB (for the mouse, so its cable leaves on the side, not the front) ----
    # side frame: u = y (depth from the front), v = z; the right wall fills x = W - t .. W
    uw, uh = P["usb_cut"]
    uy, uz = P["usb_y"], P["usb_z"]
    usb_screws = [(uy + s * P["usb_screws"] / 2, uz) for s in (-1, 1)]
    side_R_holes = [rect_c(uy, uz, uw, uh)] + [circle(x, y, P["screw_clear"]) for x, y in usb_screws]
    jacks["dual USB"] = ("side_R", unary_union(side_R_holes))
    ub = P["usb_body"]
    pieces.append(Piece("usb_ext", "", rect_c(uy, uz, ub[0], ub[1]), side_O, SU, SV, SN, W - t - ub[2], ub[2],
                        CMP, "component", explode=(0.5, 0, 0)))
    dress["usb"] = dict(frame="usb_ext", c=(uy, uz), w_out=W, screws=usb_screws)

    # ---- left side wall: power button + headphone jack (the audio board sits right behind it) ----
    hp_z = P["t"] + P["audio_spacer"] + 1.6 + 2.75      # jack centre: base + spacer + perfboard + half jack
    by_ = P["hp_y"] + P["btn_dy"]
    bz_ = hp_z if P["btn_z"] is None else P["btn_z"]
    side_L_holes = [circle(by_, bz_, P["power_btn_d"])]
    jacks["power button"] = ("side_L", side_L_holes[0])
    pieces.append(Piece("power_button", "", rect_c(by_, bz_, 8, 8), side_O, SU, SV, SN, t, 12.0,
                        CMP, "component", explode=(-0.5, 0, 0)))
    dress["btn"] = dict(frame="power_button", c=(by_, bz_), w_out=0.0, out=-1, d=P["power_btn_d"])
    dress["usb"]["out"] = 1

    # ---- audio board on the base, against the left wall, right behind the headphone hole ----
    # base frame: u across (u = 0 at the inside of the left wall), v = depth y from the front,
    # w up (inside surface at w = t)
    aw, ad = P["audio_board"]
    sp = P["audio_spacer"]
    hy = P["hp_y"]
    ab = box(0, hy - 12, ad, hy - 12 + aw)
    ab_x0, ab_y0, ab_x1, ab_y1 = ab.bounds
    ab_holes = [(x, y) for x in (ab_x0 + 4, ab_x1 - 4) for y in (ab_y0 + 4, ab_y1 - 4)]
    ab_shape = ab.difference(unary_union([circle(x, y, P["screw_clear"]) for x, y in ab_holes]))
    add_local("audio_board", "", base, ab_shape, t + sp, 1.6, "#3d6e9e", "component", explode=(0, 0, 0.5))
    jz = t + sp + 1.6                      # top of the perfboard
    add_local("headphone_jack", "", base, box(0, hy - 3, 14, hy + 3), jz, 5.5, CMP, "component",
              explode=(0, 0, 0.5))
    assert abs(hp_z - (jz + 2.75)) < 1e-9  # jack centre height (MEASURE the FS352)
    side_L_holes.append(circle(hy, hp_z, P["hp_hole_d"]))
    jacks["headphones"] = ("side_L", side_L_holes[-1])
    add_local("amplifier", "", base, box(12, hy + 12, 12 + 16, hy + 12 + 23), jz, 4.0, "#2f7d32",
              "component", explode=(0, 0, 0.5))
    base_holes = [circle(x, y, P["screw_clear"]) for x, y in ab_holes]

    # ---- 12 -> 5 V converter and the USB hub, cable-tied to the base ----
    tw, tl = P["tie_slot"]

    def tie_slots(u0, u1, ys):
        return [rect_c(u, y, tw, tl) for u in (u0 - tw / 2 - 1.5, u1 + tw / 2 + 1.5) for y in ys]
    cw, cd, ch = P["conv"]
    cu0, cy1 = P["conv_u"], D - t - 20
    add_local("converter", "", base, box(cu0, cy1 - cd, cu0 + cw, cy1), t, ch, "#1d4f8f", "component",
              explode=(0, 0, 0.5))
    base_holes += tie_slots(cu0, cu0 + cw, (cy1 - cd + 12, cy1 - 12))
    hw_, hd_, hh_ = P["hub"]
    hu0, hy1 = P["hub_u"], D - t - 30
    add_local("usb_hub", "", base, box(hu0, hy1 - hd_, hu0 + hw_, hy1), t, hh_, "#dddddd", "component",
              explode=(0, 0, 0.5))
    base_holes += tie_slots(hu0, hu0 + hw_, (hy1 - hd_ + 14, hy1 - 14))
    base.shape = base.shape.difference(unary_union(base_holes))
    info.update(hp_z=hp_z, btn_yz=(by_, bz_))

    # ---- butt mode: shorten corner strips so they don't hit battens / each other ----
    if not finger:
        def strip(m, a, b):
            (wa, wb), p2, e, n = m["w"], m["p2"], m["e"], m["n"]
            return Polygon([tuple(p2 + v * e + w * n) for v, w in ((a, wa), (b, wa), (b, wb), (a, wb))])
        # obstacles: battens, the side USB extension + the speaker bodies behind the face
        # (as Y/Z sections through the strip)
        fixed = [pc for pc in pieces if pc.part == "batten" or pc.name.startswith("speaker_")
                 or pc.name in ("usb_ext", "power_button", "audio_board", "headphone_jack")]
        cl = sorted([pc for pc in pieces if pc.part == "cleat"], key=lambda pc: pc.meta["panel"] == "base")
        for pc in cl:
            m = pc.meta
            a, b = m["v"]
            blocked = []
            for o in fixed:
                if abs(o.N[0]) > 0.99:     # batten / strip: same Y/Z frame, check it's on the same side
                    if (o.w0 < W / 2) != (pc.w0 < W / 2):
                        continue
                    o_yz = o.shape
                else:   # e.g. a round speaker: union of slices across the strip's width
                    secs = [section(o, x) for x in np.linspace(pc.w0 + 0.2, pc.w0 + P["cleat"] - 0.2, 9)]
                    secs = [s for s in secs if s is not None and not s.is_empty]
                    if not secs:
                        continue
                    o_yz = unary_union(secs)
                hit = pc.shape.intersection(o_yz.buffer(1.0))
                if hit.area > 1e-6:
                    proj = [float((np.array(xy) - m["p2"]) @ m["e"]) for xy in hit.exterior.coords] \
                        if hit.geom_type == "Polygon" else \
                        [float((np.array(xy) - m["p2"]) @ m["e"]) for g in hit.geoms for xy in g.exterior.coords]
                    blocked.append((min(proj), max(proj)))
            free, cur = [], a
            for lo, hi in sorted(blocked):
                if lo > cur:
                    free.append((cur, lo))
                cur = max(cur, hi)
            if cur < b:
                free.append((cur, b))
            # keep every free stretch long enough to be worth gluing (e.g. above and below a speaker)
            free = [iv for iv in free if iv[1] - iv[0] >= 15]
            if not free:
                pieces.remove(pc)
                continue
            for k, (fa, fb) in enumerate(free):
                if k == 0:
                    seg = pc
                else:
                    seg = Piece(f"{pc.name}_{k+1}", pc.part, pc.shape, pc.O, pc.U, pc.V, pc.N, pc.w0, pc.thk,
                                pc.color, pc.kind, explode=pc.explode)
                    seg.meta = m
                    pieces.append(seg)
                seg.shape = strip(m, fa, fb)
                fixed.append(seg)
                if m["side"] == "L":
                    cleats.append((m["panel"], fb - fa))

    # ---- side panels ----
    side_shape = profile.difference(unary_union(side_cuts))
    side_L_shape = side_shape.difference(unary_union(side_L_holes))
    side_R_shape = side_shape.difference(unary_union(side_R_holes))
    # wood left between each jack's cut-out and the nearest edge, notch or other hole
    solid = {"back": back_solid, "side_L": side_shape, "side_R": side_shape}
    webs = {}
    for nm, (panel, g) in jacks.items():
        others = [o for n2, (p2, o) in jacks.items() if p2 == panel and n2 != nm]
        rest = solid[panel].difference(unary_union(others)) if others else solid[panel]
        webs[nm] = g.distance(rest.boundary)
    info.update(jack_webs=webs)
    for nm, x0, ex, shp, note in (
            ("side_L", 0.0, (-1, 0, 0), side_L_shape, "Left side profile, with the headphone and power button holes."),
            ("side_R", W - t, (1, 0, 0), side_R_shape,
             "Right side profile: same as the left one (mirrored), plus the dual USB cut-out.")):
        pieces.append(Piece(nm, nm, shp, np.array([x0, 0, 0]), SU, SV, SN, 0.0, t, WOOD, explode=ex, note=note))

    info.update(s0=s0, s1=s1, L=L, E=E, NAMES=NAMES, cleats=cleats)
    return pieces, info


# ----------------------------------------------------------------------------
# interference check: slice the model at many X positions
# ----------------------------------------------------------------------------
def section(pc, X):
    O = pc.O + pc.w0 * pc.N
    if abs(pc.N[0]) > 0.99:  # piece lies in a Y/Z plane (side, batten)
        lo, hi = sorted((O[0], O[0] + pc.thk * pc.N[0]))
        if not (lo < X < hi):
            return None
        return affinity.affine_transform(pc.shape, [pc.U[1], pc.V[1], pc.U[2], pc.V[2], O[1], O[2]])
    u = (X - O[0]) / pc.U[0]
    inter = pc.shape.intersection(LineString([(u, -1e5), (u, 1e5)]))
    if inter.is_empty:
        return None
    segs = getattr(inter, "geoms", [inter])
    polys = []
    for s in segs:
        if s.length < 1e-9:
            continue
        ys = [c[1] for c in s.coords]
        va, vb = min(ys), max(ys)
        Vyz, Nyz, Oyz = pc.V[1:], pc.N[1:], O[1:]
        quad = [Oyz + va * Vyz, Oyz + vb * Vyz, Oyz + vb * Vyz + pc.thk * Nyz, Oyz + va * Vyz + pc.thk * Nyz]
        polys.append(Polygon([tuple(q) for q in quad]))
    return unary_union(polys) if polys else None


def aabb(pc):
    minx, miny, maxx, maxy = pc.shape.bounds
    pts = [pc.to3d(u, v, w) for u in (minx, maxx) for v in (miny, maxy) for w in (0, pc.thk)]
    a = np.array(pts)
    return a.min(0), a.max(0)


def check(pieces, W, step=1.0):
    boxes = [aabb(p) for p in pieces]
    xs = np.arange(step / 4, W, step)
    cache = {}

    def sec(i, X):
        k = (i, X)
        if k not in cache:
            cache[k] = section(pieces[i], X)
        return cache[k]

    problems = []
    for i in range(len(pieces)):
        for j in range(i + 1, len(pieces)):
            (a0, a1), (b0, b1) = boxes[i], boxes[j]
            if np.any(a1 < b0 - 0.01) or np.any(b1 < a0 - 0.01):
                continue
            worst = (0, None)
            for X in xs:
                if X < max(a0[0], b0[0]) - 1 or X > min(a1[0], b1[0]) + 1:
                    continue
                si, sj = sec(i, X), sec(j, X)
                if si is None or sj is None:
                    continue
                ar = si.intersection(sj).area
                if ar > worst[0]:
                    worst = (ar, X)
            if worst[0] > 0.05:
                problems.append((pieces[i].name, pieces[j].name, worst[0], worst[1]))
    return problems


# ----------------------------------------------------------------------------
# exports
# ----------------------------------------------------------------------------
def rings(g):
    polys = getattr(g, "geoms", [g])
    for p in polys:
        yield list(p.exterior.coords)
        for r in p.interiors:
            yield list(r.coords)


def cut_parts(pieces, P):
    parts = {}
    for pc in pieces:
        if pc.kind != "cut":
            continue
        if pc.part in parts:
            ref = parts[pc.part]
            assert abs(ref["shape"].area - pc.shape.area) < 1e-3, f"part {pc.part} instances differ"
            ref["qty"] += 1
        else:
            g = pc.shape
            minx, miny, _, _ = g.bounds
            g = affinity.translate(g, -minx, -miny)
            parts[pc.part] = dict(shape=g, qty=1, note=pc.note)
    for d in parts.values():
        g = d["shape"]
        if P["kerf"] > 0:
            g = g.buffer(P["kerf"] / 2, join_style="mitre")
        d["cut"] = g.simplify(0.01)
    return parts


def pack(parts, P, step=3.0):
    """Bottom-left nesting on real outlines (small parts can land inside big cut-outs)."""
    from shapely.prepared import prep
    SW, SH, gap = P["sheet_w"], P["sheet_h"], P["sheet_gap"]
    items = []
    for name, d in parts.items():
        variants = []
        for ang in (0, 90):
            g = affinity.rotate(d["cut"], ang, origin=(0, 0))
            minx, miny, maxx, maxy = g.bounds
            g = affinity.translate(g, -minx, -miny)
            variants.append((g, maxx - minx, maxy - miny))
        if not any(w <= SW - 2 * gap and h <= SH - 2 * gap for _, w, h in variants):
            raise SystemExit(f"part {name} does not fit the {SW:.0f}x{SH:.0f} sheet")
        for k in range(d["qty"]):
            label = name if d["qty"] == 1 else f"{name} {k+1}/{d['qty']}"
            items.append((label, variants, d["cut"].area))
    items.sort(key=lambda it: -max(w * h for _, w, h in it[1]))

    def find(sheet, variants):
        occ = prep(sheet["occ"]) if sheet["occ"] is not None else None
        best = None
        for g, w, h in variants:
            if w > SW - 2 * gap or h > SH - 2 * gap:
                continue
            for y in np.arange(gap, SH - gap - h + 1e-6, step):
                if best and y + h >= best[0]:
                    break
                hit = None
                for x in np.arange(gap, SW - gap - w + 1e-6, step):
                    c = affinity.translate(g, x, y)
                    if occ is None or not occ.intersects(c):
                        hit = c
                        break
                if hit is not None:
                    key = (y + h, x)
                    if best is None or key < best[:2]:
                        best = (y + h, x, hit)
                    break
        return best

    sheets = []
    for label, variants, _ in items:
        for s in sheets:
            b = find(s, variants)
            if b:
                break
        else:
            s = dict(items=[], occ=None)
            sheets.append(s)
            b = find(s, variants)
        g = b[2]
        s["items"].append((label, g))
        grown = g.buffer(gap, join_style="mitre")
        s["occ"] = grown if s["occ"] is None else s["occ"].union(grown)
    return sheets


def write_svg(path, items, SW, SH, labels=True):
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{SW}mm" height="{SH}mm" viewBox="0 0 {SW} {SH}">',
           f'<g id="CUT" fill="none" stroke="#ff0000" stroke-width="0.1">']
    for label, g in items:
        for r in rings(g):
            d = "M " + " L ".join(f"{x:.3f},{SH - y:.3f}" for x, y in r[:-1]) + " Z"
            out.append(f'<path d="{d}"/>')
    out.append("</g>")
    if labels:
        out.append('<g id="LABEL" fill="#0000ff" font-family="sans-serif" font-size="6">')
        for label, g in items:
            p = g.representative_point() if not g.centroid.within(g) else g.centroid
            out.append(f'<text x="{p.x:.2f}" y="{SH - p.y:.2f}" text-anchor="middle">{label}</text>')
        out.append("</g>")
    out.append("</svg>")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(out))


def write_dxf(path, items, labels=True):
    import ezdxf
    doc = ezdxf.new("R2010", setup=True)
    doc.header["$INSUNITS"] = 4  # mm
    doc.layers.add("CUT", color=1)
    doc.layers.add("LABEL", color=5)
    msp = doc.modelspace()
    for label, g in items:
        for r in rings(g):
            msp.add_lwpolyline([(x, y) for x, y in r[:-1]], close=True, dxfattribs={"layer": "CUT"})
        if labels:
            p = g.representative_point() if not g.centroid.within(g) else g.centroid
            msp.add_text(label, height=5, dxfattribs={"layer": "LABEL"}).set_placement(
                (p.x, p.y), align=ezdxf.enums.TextEntityAlignment.MIDDLE_CENTER)
    doc.saveas(path)


def write_scad(path, pieces, info, P):
    W, D, H = P["W"], info["D"], info["H"]
    centre = np.array([W / 2, D / 2, H / 2])
    L = ["// GENERATED by enclosure.py -- edit the Python parameters, not this file.",
         "// Toggle these in the OpenSCAD Customizer (Window > Customizer).",
         "explode = 0;            // [0:5:150] explode distance (mm)",
         "show_components = true; // screen, keyboard, board (ghosts)",
         "show_left_side = true;  // hide to look inside",
         "show_right_side = true;",
         "show_top = true;        // roof + back slope",
         "",
         "module slab(M, w0, h, pts, paths) {",
         "  multmatrix(M) translate([0, 0, w0]) linear_extrude(height = h) polygon(points = pts, paths = paths);",
         "}", ""]
    for pc in pieces:
        pts, paths = [], []
        for r in rings(pc.shape):
            idx0 = len(pts)
            pts += [(round(x, 3), round(y, 3)) for x, y in r[:-1]]
            paths.append(list(range(idx0, len(pts))))
        M = [[pc.U[k], pc.V[k], pc.N[k], pc.O[k]] for k in range(3)] + [[0, 0, 0, 1]]
        Ms = "[" + ",".join("[" + ",".join(f"{x:.6f}" for x in row) + "]" for row in M) + "]"
        ex = np.array(pc.explode, dtype=float)
        cond = "true"
        if pc.kind == "component":
            cond = "show_components"
        elif pc.name == "side_L":
            cond = "show_left_side"
        elif pc.name == "side_R":
            cond = "show_right_side"
        elif pc.name == "top":
            cond = "show_top"
        alpha = 0.85 if pc.kind == "component" else 1.0
        L.append(f"// {pc.name}  ({pc.part or 'component'})")
        L.append(f'if ({cond}) color("{pc.color}", {alpha}) translate(explode * [{ex[0]:.3f},{ex[1]:.3f},{ex[2]:.3f}])')
        pts_s = "[" + ",".join(f"[{x},{y}]" for x, y in pts) + "]"
        L.append(f"  slab({Ms}, {pc.w0:.4f}, {pc.thk:.4f}, {pts_s}, {paths});")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(L) + "\n")


def screen_image():
    """assets/screen.png if you put one there, else a generated placeholder (1024 x 600)."""
    adir = os.path.join(HERE, "assets")
    own = os.path.join(adir, "screen.png")
    if os.path.exists(own):
        return own
    ph = os.path.join(adir, "screen_placeholder.png")
    if not os.path.exists(ph):
        from PIL import Image, ImageDraw, ImageFont
        os.makedirs(adir, exist_ok=True)
        Wd, Hd = 1024, 600
        img = Image.new("RGB", (Wd, Hd))
        d = ImageDraw.Draw(img)
        for y in range(Hd):
            k = y / Hd
            d.line([(0, y), (Wd, y)], fill=(int(20 + 30 * k), int(40 + 50 * k), int(90 + 70 * k)))
        for x in range(0, Wd, 64):
            d.line([(x, 0), (x, Hd)], fill=(60, 90, 150))
        for y in range(0, Hd, 64):
            d.line([(0, y), (Wd, y)], fill=(60, 90, 150))

        def font(sz):
            for f in ("segoeuib.ttf", "arialbd.ttf", "DejaVuSans-Bold.ttf"):
                try:
                    return ImageFont.truetype(f, sz)
                except OSError:
                    pass
            return ImageFont.load_default()
        d.text((Wd / 2, Hd / 2 - 40), "OK COMPUTER", font=font(110), fill=(255, 220, 120), anchor="mm")
        d.text((Wd / 2, Hd / 2 + 60), "put your screenshot in assets/screen.png  (1024 x 600)",
               font=font(28), fill=(220, 230, 255), anchor="mm")
        img.save(ph)
    return ph


def write_scene_json(path, pieces, info, P):
    """Everything the Blender script needs: every piece's outline + 3D frame, plus dressing data."""
    import json

    def py(x):
        if isinstance(x, np.ndarray):
            return [float(v) for v in x]
        if isinstance(x, (np.floating, np.integer)):
            return float(x)
        if isinstance(x, dict):
            return {k: py(v) for k, v in x.items()}
        if isinstance(x, (list, tuple)):
            return [py(v) for v in x]
        return x

    def piece_mesh(shape):
        """Outline rings + a constrained triangulation of the face (indices into the joined rings).
        Blender's own curve fill mis-fills panels whose holes come close to the edge."""
        rs = [[(round(x, 3), round(y, 3)) for x, y in r[:-1]] for r in rings(shape)]
        idx = {xy: i for i, xy in enumerate(xy for r in rs for xy in r)}
        tris = []
        for tri in getattr(shapely.constrained_delaunay_triangles(shape), "geoms", []):
            c = [(round(x, 3), round(y, 3)) for x, y in tri.exterior.coords[:3]]
            if all(xy in idx for xy in c):
                tris.append([idx[xy] for xy in c])
        return rs, tris

    meshes = [piece_mesh(pc.shape) for pc in pieces]
    out = dict(
        W=P["W"], D=info["D"], H=info["H"], t=P["t"], joints=P["joints"], screen_image=screen_image(),
        P={k: py(v) for k, v in P.items()},
        dress=py(info.get("dress", {})),
        pieces=[dict(name=pc.name, part=pc.part, kind=pc.kind, color=pc.color,
                     O=py(pc.O), U=py(pc.U), V=py(pc.V), N=py(pc.N), w0=float(pc.w0), thk=float(pc.thk),
                     explode=py(np.array(pc.explode, dtype=float)), bounds=list(pc.shape.bounds),
                     rings=m[0], tris=m[1])
                for pc, m in zip(pieces, meshes)],
    )
    with open(path, "w", encoding="utf-8") as f:
        json.dump(out, f)


def find_blender():
    exe = shutil.which("blender")
    if exe:
        return exe
    root = r"C:\Program Files\Blender Foundation"
    if os.path.isdir(root):
        for d in sorted(os.listdir(root), reverse=True):
            c = os.path.join(root, d, "blender.exe")
            if os.path.exists(c):
                return c
    return None


def render_blender(outdir, fast=False):
    exe = find_blender()
    if not exe:
        print("Blender not found, skipping HQ renders")
        return []
    cmd = [exe, "-b", "--factory-startup", "-P", os.path.join(HERE, "render_blender.py"), "--", outdir]
    if fast:
        cmd.append("--fast")
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0 or "HQ_DONE" not in r.stdout:
        print("Blender render failed:\n", r.stdout[-3000:], r.stderr[-2000:])
        return []
    return sorted(f for f in os.listdir(outdir) if f.startswith("hq_") and f.endswith(".png"))


def render_scad(scad, outdir):
    exe = find_openscad()
    if not exe:
        print("OpenSCAD not found, skipping renders")
        return []
    views = [
        ("front_3q", "70,0,-35", ""),
        ("back_3q", "65,0,145", ""),
        ("side_cutaway", "80,0,-80", "-D show_left_side=false"),
        ("exploded", "65,0,-40", "-D explode=60"),
        ("inside_top", "40,0,-30", "-D show_top=false -D show_left_side=false"),
    ]
    done = []
    for name, cam, extra in views:
        png = os.path.join(outdir, f"render_{name}.png")
        cmd = [exe, "-o", png, "--imgsize=1400,1050", f"--camera=0,0,0,{cam},0", "--viewall", "--autocenter",
               "--colorscheme=Tomorrow", "--projection=p", *extra.split(), scad]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode != 0:
            print("render failed:", name, r.stderr[-500:])
        else:
            done.append(png)
    return done


def preview_png(pieces, info, sheets, P, outdir):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Polygon as MPoly

    def draw(ax, g, **kw):
        for i, r in enumerate(rings(g)):
            ax.add_patch(MPoly(np.array(r), closed=True, **(kw if i == 0 else dict(kw, facecolor="white"))))

    # side sections
    fig, axes = plt.subplots(1, 2, figsize=(16, 8))
    for ax, X, title in ((axes[0], P["W"] / 2 + 0.3, "Section at centre (X = W/2)"),
                         (axes[1], P["t"] / 2, "Section through the left side wall")):
        for pc in pieces:
            s = section(pc, X)
            if s is None or s.is_empty:
                continue
            for g in getattr(s, "geoms", [s]):
                if isinstance(g, Polygon):
                    ax.add_patch(MPoly(np.array(g.exterior.coords), closed=True,
                                       facecolor=pc.color, edgecolor="k", lw=0.4,
                                       alpha=0.5 if pc.kind == "component" else 1))
                    for r in g.interiors:
                        ax.add_patch(MPoly(np.array(r.coords), closed=True, facecolor="white", edgecolor="k", lw=0.3))
        ax.set_xlim(-20, info["D"] + 20)
        ax.set_ylim(-20, info["H"] + 20)
        ax.set_aspect("equal")
        ax.grid(alpha=0.3)
        ax.set_title(title)
        ax.set_xlabel("Y depth (mm), front at 0")
        ax.set_ylabel("Z height (mm)")
    fig.tight_layout()
    fig.savefig(os.path.join(outdir, "section_views.png"), dpi=110)
    plt.close(fig)

    # sheets
    SW, SH = P["sheet_w"], P["sheet_h"]
    n = len(sheets)
    fig, axes = plt.subplots(n, 1, figsize=(12, 8 * n))
    axes = np.atleast_1d(axes)
    for k, (ax, s) in enumerate(zip(axes, sheets)):
        ax.add_patch(MPoly(np.array([(0, 0), (SW, 0), (SW, SH), (0, SH)]), closed=True,
                           facecolor="#f3e6d0", edgecolor="#999", lw=1))
        for label, g in s["items"]:
            draw(ax, g, facecolor=WOOD, edgecolor="#c00", lw=0.6)
            p = g.representative_point() if not g.centroid.within(g) else g.centroid
            ax.text(p.x, p.y, label, ha="center", va="center", fontsize=8, color="#003")
        ax.set_xlim(-10, SW + 10)
        ax.set_ylim(-10, SH + 10)
        ax.set_aspect("equal")
        ax.set_title(f"Sheet {k+1}  ({SW:.0f} x {SH:.0f} mm, t = {P['t']} mm)")
    fig.tight_layout()
    fig.savefig(os.path.join(outdir, "sheets_preview.png"), dpi=90)
    plt.close(fig)


def cooling_png(pieces, info, P, outdir):
    """Side section through the board and the fan, with the air path."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Polygon as MPoly, FancyArrowPatch
    X = info["fan_c"][0] + 0.3
    fig, ax = plt.subplots(figsize=(10, 9))
    hs = None
    for pc in pieces:
        s = section(pc, X)
        if s is None or s.is_empty:
            continue
        for g in getattr(s, "geoms", [s]):
            if isinstance(g, Polygon):
                ax.add_patch(MPoly(np.array(g.exterior.coords), closed=True, facecolor=pc.color, edgecolor="k",
                                   lw=0.4, alpha=0.6 if pc.kind == "component" else 1))
                if pc.name == "heatsink":
                    hs = g.bounds
    D, fz = info["D"], info["fan_c"][1]
    if hs:
        path = [((hs[0] - 50, -15), (hs[0] - 35, 2)), ((hs[0] - 25, 15), (hs[0] + 15, hs[3] - 8)),
                ((hs[0] + 30, hs[3] + 4), (D - P["t"] - P["fan_thk"] - 4, fz - 5)), ((D + 3, fz), (D + 35, fz))]
        for a, b in path:
            ax.add_patch(FancyArrowPatch(a, b, arrowstyle="-|>", mutation_scale=18, color="tab:red", lw=2))
    ax.set_xlim(D - 200, D + 45)
    ax.set_ylim(-20, info["H"] + 10)
    ax.set_aspect("equal")
    ax.grid(alpha=0.3)
    ax.set_xlabel("Y depth (mm)")
    ax.set_ylabel("Z height (mm)")
    ax.set_title(f"Section through board and fan (X = {X:.0f}). Red: air path (base slots -> heatsink -> fan)")
    fig.savefig(os.path.join(outdir, "section_cooling.png"), dpi=100, bbox_inches="tight")
    plt.close(fig)


def layout_png(pieces, info, P, outdir):
    """Top view of the base with every part on it, plus the back panel and both side walls seen from outside."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Polygon as MPoly, Rectangle
    byname = {pc.name: pc for pc in pieces}
    t, W, D = P["t"], P["W"], info["D"]
    fig, axes = plt.subplots(4, 1, figsize=(11, 20),
                             gridspec_kw=dict(height_ratios=[D, 130, 90, 90]))

    def draw_shape(ax, g, tf, **kw):
        for i, r in enumerate(rings(g)):
            pts = np.array([tf(x, y) for x, y in r])
            ax.add_patch(MPoly(pts, closed=True, **(kw if i == 0 else dict(kw, facecolor="white"))))

    # 1. base, top view (X across, Y depth, front at the bottom)
    ax = axes[0]
    draw_shape(ax, byname["base"].shape, lambda u, v: (u + t, v), facecolor=WOOD, edgecolor="k", lw=0.5)
    for nm in ("sbc_tray", "sbc", "heatsink", "converter", "usb_hub", "audio_board", "amplifier",
               "headphone_jack", "usb_ext", "power_button", "speaker_L", "speaker_R", "rj45_ext", "dc_jack", "fan"):
        if nm not in byname:
            continue
        a0, a1 = aabb(byname[nm])
        ax.add_patch(Rectangle((a0[0], a0[1]), a1[0] - a0[0], a1[1] - a0[1], facecolor=byname[nm].color,
                               alpha=0.55, edgecolor="k", lw=0.6))
        ax.text((a0[0] + a1[0]) / 2, (a0[1] + a1[1]) / 2, nm.replace("_", " "), ha="center", va="center",
                fontsize=7, rotation=90 if a1[1] - a0[1] > 2 * (a1[0] - a0[0]) else 0)
    ax.set_xlim(-10, W + 10)
    ax.set_ylim(-10, D + 10)
    ax.set_aspect("equal")
    ax.set_title("Base, seen from above (front at the bottom). Boxes: parts on the base and behind the panels")
    ax.grid(alpha=0.3)
    # 2. back panel seen from behind (mirrored so it reads as seen)
    ax = axes[1]
    draw_shape(ax, byname["back"].shape, lambda u, v: (W - (u + t), v), facecolor=WOOD, edgecolor="k", lw=0.5)
    for s, (u, z) in (("DC 12 V", info["dc_uz"]), ("RJ45", info["rj45_uz"])):
        ax.annotate(s, (W - (u + t), z), (W - (u + t), z - 18), ha="center", fontsize=8,
                    arrowprops=dict(arrowstyle="-", lw=0.5))
    ax.set_xlim(-10, W + 10)
    ax.set_ylim(-5, 125)
    ax.set_aspect("equal")
    ax.set_title("Back panel (lower part), seen from behind")
    ax.grid(alpha=0.3)
    # 3. left side wall seen from the left (front on the left), 4. right side seen from the right
    for ax, nm, tf, labels, title in (
            (axes[2], "side_L", lambda y, z: (y, z),
             [("headphones", P["hp_y"], info["hp_z"]), ("power", info["btn_yz"][0], info["btn_yz"][1])],
             "Left side wall (lower part), seen from the left (front of the case on the left)"),
            (axes[3], "side_R", lambda y, z: (D - y, z), [("dual USB", P["usb_y"], P["usb_z"])],
             "Right side wall (lower part), seen from the right (front of the case on the right)")):
        draw_shape(ax, byname[nm].shape, tf, facecolor=WOOD, edgecolor="k", lw=0.5)
        for s, y, z in labels:
            x0, _ = tf(y, z)
            ax.annotate(s, (x0, z), (x0, 52), ha="center", fontsize=8,
                        arrowprops=dict(arrowstyle="-", lw=0.5))
        ax.set_xlim(-10, D + 10)
        ax.set_ylim(-5, 85)
        ax.set_aspect("equal")
        ax.set_title(title)
        ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(os.path.join(outdir, "layout.png"), dpi=100)
    plt.close(fig)


def write_parts_list(path, parts, sheets, info, problems, P):
    t, W = P["t"], P["W"]
    L = [f"# Cut list - retro kid computer enclosure", "",
         f"Material: {t} mm plywood. Outside size: **{W:.0f} W x {info['D']:.0f} D x {info['H']:.0f} H mm**. "
         f"Sheets: {len(sheets)} x {P['sheet_w']:.0f} x {P['sheet_h']:.0f} mm.", "",
         "| Part | Qty | Size (mm) | Notes |", "|---|---|---|---|"]
    for name, d in parts.items():
        minx, miny, maxx, maxy = d["shape"].bounds
        L.append(f"| {name} | {d['qty']} | {maxx - minx:.1f} x {maxy - miny:.1f} | {d['note']} |")
    total = sum(d["qty"] for d in parts.values())
    L += ["", f"Total: {total} pieces. Joints: **{P['joints']}**.", ""]
    if P["joints"] == "butt":
        c = P["cleat"]
        L += [f"## Corner strips ({c:.0f} x {c:.0f} mm square, bought)", "",
              "Glue one strip on each side wall, in the inside corner of each panel, then glue the panel onto it.", "",
              "| For panel | Qty | Length (mm) |", "|---|---|---|"]
        for nm, ln in info["cleats"]:
            L.append(f"| {nm} | 2 | {ln:.0f} |")
        L.append(f"\nTotal strip length: {2 * sum(ln for _, ln in info['cleats']) / 1000:.2f} m.\n")
    L += ["## Side panel outline", "",
          "Corner points of the side profile (Y = depth from the front, Z = height), counter-clockwise, "
          "for marking out by hand:", "", "| Point | Y (mm) | Z (mm) |", "|---|---|---|"]
    for k, p in enumerate(info["profile"]):
        L.append(f"| A{k} | {p[0]:.1f} | {p[1]:.1f} |")
    L += ["",
          "## Hardware", "",
          f"- 4 x M3 screws + 4 x M3 brass standoffs ({P['standoff_h']:.0f} mm) for the board",
          "- 4 x short wood screws (3 x 10 mm) tray -> base, from below",
          "- 4 x wood screws (3 x 12 mm) screen retainer -> pocket frames",
          "- 4 x wood screws (3 x 16 mm) back panel -> battens (pre-drill the battens)",
          "- M3 screws + nuts: 2 for the RJ45 extension, 2 for the dual USB extension, "
          f"4 for the audio board (on {P['audio_spacer']:.0f} mm spacers, from under the base)",
          "- cable ties through the slot pairs in the base: 2 for the 5 V converter, 2 for the USB hub",
          "- the 2 speakers drop into their cut-outs in the face from the front; glue them with a bead of "
          "hot glue or silicone around the body, from behind",
          "- electronics and their panel holes: see ../../parts_connectivity.md",
          f"- 1 x {P['fan_size']:.0f} x {P['fan_size']:.0f} x {P['fan_thk']:.0f} mm 5 V fan (e.g. Noctua NF-A8 5V), "
          "mounted inside the back panel, blowing OUT; 4 fan screws through the back panel",
          "- XU4 heatsink 40 x 40 x 25 mm (Hardkernel 'tall blue', the XU4Q one) + thermal paste, "
          "replaces the stock fan heatsink",
          "- a small 2-pin connector on the fan lead, so the back panel can come off",
          "- wire fan guard (80 mm)" if info["fan_grille"] == "open" else "",
          f"- wood glue, 4 rubber feet at least {P['feet_h']:.0f} mm tall (the air comes in under the base), "
          "thin foam tape to take up slack around the screen",
          "",
          "## Cooling", "",
          f"- Air path: {info['intake_area']:.0f} mm2 of intake slots in the base in front of the board -> up through "
          f"the heatsink fins -> out through the {P['fan_size']:.0f} mm fan in the back panel.",
          f"- Fan centre {info['fan_c'][1]:.0f} mm above the bottom of the back panel, frame bottom at "
          f"{info['fan_bottom']:.0f} mm (above the board's plugs). Heatsink top at {info['hs_top']:.0f} mm.",
          f"- Grille: {'hex pattern of ' + str(P['grille_hole_d']) + ' mm holes' if info['fan_grille'] == 'holes' else 'one round hole (hole saw) + wire guard'}.",
          "- No other vents up high on purpose: an opening next to the fan would let it pull air in "
          "from there instead of across the board.",
          "",
          "## Fit check (automatic 3D interference test)", ""]
    if problems:
        for a, b, ar, X in problems:
            L.append(f"- **OVERLAP** {a} vs {b}: {ar:.1f} mm2 at X = {X:.1f}")
    else:
        L.append("- No overlapping pieces or components found.")
    L.append(f"- Screen pocket depth {info['n_screen_layers'] * t:.1f} mm for a {P['scr_edge_thk']:.1f} mm screen edge "
             f"(slack {info['screen_gap']:.1f} mm: shim with foam tape).")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(x for x in L if x is not None) + "\n")


def main():
    do_render = "--no-render" not in sys.argv
    for a in sys.argv[1:]:
        if a.startswith("--joints="):
            P["joints"] = a.split("=", 1)[1]
    finalize(P)
    OUT = os.path.join(HERE, "out", P["joints"])
    os.makedirs(OUT, exist_ok=True)
    pdir = os.path.join(OUT, "parts")
    if os.path.isdir(pdir):
        shutil.rmtree(pdir)
    os.makedirs(pdir)
    for f in os.listdir(OUT):
        if f.startswith("sheet_"):
            os.remove(os.path.join(OUT, f))

    pieces, info = build(P)
    problems = check(pieces, P["W"])
    parts = cut_parts(pieces, P)
    sheets = pack(parts, P)

    for name, d in parts.items():
        write_dxf(os.path.join(pdir, f"{name}.dxf"), [(name, d["cut"])], labels=False)
        write_svg(os.path.join(pdir, f"{name}.svg"), [(name, d["cut"])],
                  d["cut"].bounds[2] + 1, d["cut"].bounds[3] + 1, labels=False)
    for k, s in enumerate(sheets):
        write_svg(os.path.join(OUT, f"sheet_{k+1}.svg"), s["items"], P["sheet_w"], P["sheet_h"])
        write_dxf(os.path.join(OUT, f"sheet_{k+1}.dxf"), s["items"])
    write_parts_list(os.path.join(OUT, "parts_list.md"), parts, sheets, info, problems, P)
    scad = os.path.join(OUT, "assembly.scad")
    write_scad(scad, pieces, info, P)
    preview_png(pieces, info, sheets, P, OUT)
    cooling_png(pieces, info, P, OUT)
    layout_png(pieces, info, P, OUT)
    renders = render_scad(scad, OUT) if do_render else []
    write_scene_json(os.path.join(OUT, "scene.json"), pieces, info, P)
    hq = render_blender(OUT, fast="--fast" in sys.argv) if "--blender" in sys.argv else []

    print(f"Size: {P['W']:.0f} W x {info['D']:.0f} D x {info['H']:.0f} H mm")
    print(f"{sum(d['qty'] for d in parts.values())} pieces, {len(parts)} unique, {len(sheets)} sheet(s)")
    for name, d in parts.items():
        b = d["shape"].bounds
        print(f"  {name:16s} x{d['qty']}  {b[2]-b[0]:6.1f} x {b[3]-b[1]:6.1f}")
    thin = {k: v for k, v in info["jack_webs"].items() if v < P["min_web"]}
    print("Wood around the jacks:", ", ".join(f"{k} {v:.1f} mm" for k, v in info["jack_webs"].items()))
    for k, v in thin.items():
        print(f"  THIN: only {v:.1f} mm of wood next to the {k} hole (min_web = {P['min_web']} mm)")
    print("Interference:", "none" if not problems else "")
    for a, b, ar, X in problems:
        print(f"  OVERLAP {a} vs {b}: {ar:.2f} mm2 at X={X:.1f}")
    print("Renders:", len(renders))
    if "--blender" in sys.argv:
        print("HQ renders:", ", ".join(hq) if hq else "none")


if __name__ == "__main__":
    main()
