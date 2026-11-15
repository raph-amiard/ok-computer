"""
High-quality concept renders. Runs INSIDE Blender (no shapely needed):

    blender -b --factory-startup -P render_blender.py -- out/finger [--fast]

(or simply `python enclosure.py --blender`). Reads out/<mode>/scene.json written by
enclosure.py, rebuilds every wood piece from its exact outline, swaps the component
boxes (keyboard, screen, board, fan, speakers, panel jacks) for dressed models, and renders a few views.
Writes out/<mode>/hq_*.png and out/<mode>/okcomputer.blend.

1 Blender unit = 1 m (the scene coordinates are mm * 0.001).
"""
import json
import math
import os
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUTDIR = os.path.abspath(argv[0] if argv else os.path.join(os.path.dirname(__file__), "out", "finger"))
FAST = "--fast" in argv
S = 0.001

with open(os.path.join(OUTDIR, "scene.json"), encoding="utf-8") as f:
    SC = json.load(f)
P, DR, T = SC["P"], SC["dress"], SC["t"]
FINGER = SC["joints"] == "finger"
PIECES = {p["name"]: p for p in SC["pieces"]}

for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)
scene = bpy.context.scene
coll = scene.collection


# ----------------------------------------------------------------------------
# materials
# ----------------------------------------------------------------------------
def hexrgb(h, a=1.0):
    h = h.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(((x / 12.92) if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4) for x in c) + (a,)


def lerp(a, b, k):
    return tuple(x + (y - x) * k for x, y in zip(a, b))


def new_mat(name):
    m = bpy.data.materials.new(name)
    try:
        m.use_nodes = True
    except Exception:
        pass
    nt = m.node_tree
    bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
    out = next((n for n in nt.nodes if n.type == "OUTPUT_MATERIAL"), None)
    if out is None:
        out = nt.nodes.new("ShaderNodeOutputMaterial")
    if bsdf is None:
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        nt.links.new(bsdf.outputs[0], out.inputs["Surface"])
    return m, nt, bsdf


def setin(node, name, val):
    if name in node.inputs:
        node.inputs[name].default_value = val


def principled(name, color, rough=0.5, metal=0.0, coat=0.0, emit=None, strength=0.0):
    m, nt, b = new_mat(name)
    setin(b, "Base Color", hexrgb(color) if isinstance(color, str) else color)
    setin(b, "Roughness", rough)
    setin(b, "Metallic", metal)
    setin(b, "Coat Weight", coat)
    if emit:
        setin(b, "Emission Color", hexrgb(emit))
        setin(b, "Emission Strength", strength)
    return m


BIRCH = [hexrgb("#ead3a8"), hexrgb("#e0c494"), hexrgb("#d2b07c")]
_wood = {}


def wood_face(tint):
    if tint in _wood:
        return _wood[tint]
    m, nt, b = new_mat(f"ply_face_{tint}")
    N, L = nt.nodes, nt.links
    tc = N.new("ShaderNodeTexCoord")
    oi = N.new("ShaderNodeObjectInfo")
    sc = N.new("ShaderNodeVectorMath"); sc.operation = "SCALE"; sc.inputs["Scale"].default_value = 1000.0
    L.new(tc.outputs["Object"], sc.inputs[0])
    rnd = N.new("ShaderNodeMath"); rnd.operation = "MULTIPLY"; rnd.inputs[1].default_value = 997.0
    L.new(oi.outputs["Random"], rnd.inputs[0])
    add = N.new("ShaderNodeVectorMath"); add.operation = "ADD"
    L.new(sc.outputs["Vector"], add.inputs[0]); L.new(rnd.outputs[0], add.inputs[1])
    wave = N.new("ShaderNodeTexWave")
    wave.wave_type = "BANDS"; wave.bands_direction = "Y"
    setin(wave, "Scale", 0.05); setin(wave, "Distortion", 7.0); setin(wave, "Detail", 4.0)
    setin(wave, "Detail Scale", 0.25); setin(wave, "Detail Roughness", 0.6)
    stretch = N.new("ShaderNodeVectorMath"); stretch.operation = "MULTIPLY"
    stretch.inputs[1].default_value = (0.08, 1.0, 1.0)   # long grain along the panel's u axis
    L.new(add.outputs["Vector"], stretch.inputs[0])
    L.new(stretch.outputs["Vector"], wave.inputs["Vector"])
    noise = N.new("ShaderNodeTexNoise"); setin(noise, "Scale", 0.012); setin(noise, "Detail", 2.0)
    L.new(add.outputs["Vector"], noise.inputs["Vector"])
    mix = N.new("ShaderNodeMath"); mix.operation = "MULTIPLY_ADD"
    L.new(wave.outputs["Fac"], mix.inputs[0]); mix.inputs[1].default_value = 0.6
    L.new(noise.outputs["Fac"], mix.inputs[2])
    ramp = N.new("ShaderNodeValToRGB")
    tcol = hexrgb(tint)
    cols = [lerp(c, tcol, 0.3) for c in BIRCH]
    ramp.color_ramp.elements[0].position = 0.35; ramp.color_ramp.elements[0].color = cols[0]
    ramp.color_ramp.elements[1].position = 1.0; ramp.color_ramp.elements[1].color = cols[2]
    e = ramp.color_ramp.elements.new(0.7); e.color = cols[1]
    mix.inputs[1].default_value = 0.45
    L.new(mix.outputs[0], ramp.inputs["Fac"])
    L.new(ramp.outputs["Color"], b.inputs["Base Color"])
    bump = N.new("ShaderNodeBump"); setin(bump, "Strength", 0.015); setin(bump, "Distance", 0.0002)
    L.new(wave.outputs["Fac"], bump.inputs["Height"]); L.new(bump.outputs["Normal"], b.inputs["Normal"])
    setin(b, "Roughness", 0.55); setin(b, "Coat Weight", 0.12); setin(b, "Coat Roughness", 0.35)
    _wood[tint] = m
    return m


def ply_edge(name, plies, light, dark, char=0.0):
    """Plywood edge: alternating veneer layers along the local thickness (object Z)."""
    m, nt, b = new_mat(name)
    N, L = nt.nodes, nt.links
    tc = N.new("ShaderNodeTexCoord")
    sep = N.new("ShaderNodeSeparateXYZ"); L.new(tc.outputs["Object"], sep.inputs[0])
    mul = N.new("ShaderNodeMath"); mul.operation = "MULTIPLY"; mul.inputs[1].default_value = 1000.0 * plies / T
    L.new(sep.outputs["Z"], mul.inputs[0])
    fr = N.new("ShaderNodeMath"); fr.operation = "FRACT"; L.new(mul.outputs[0], fr.inputs[0])
    ramp = N.new("ShaderNodeValToRGB"); ramp.color_ramp.interpolation = "CONSTANT"
    ramp.color_ramp.elements[0].position = 0.0; ramp.color_ramp.elements[0].color = hexrgb(light)
    ramp.color_ramp.elements[1].position = 0.5; ramp.color_ramp.elements[1].color = hexrgb(dark)
    e = ramp.color_ramp.elements.new(0.93); e.color = hexrgb("#2a1a10" if char else "#8a6a40")
    L.new(fr.outputs[0], ramp.inputs["Fac"])
    L.new(ramp.outputs["Color"], b.inputs["Base Color"])
    setin(b, "Roughness", 0.8)
    return m


PLIES = 5
EDGE = ply_edge("ply_edge", PLIES, "#5b3a22", "#47301d", char=1) if FINGER else \
    ply_edge("ply_edge", PLIES, "#e6cc9c", "#cfae78")
PINE = principled("pine", "#e8cf98", 0.6)
M = dict(
    case=principled("kb_case", "#2b2d31", 0.45),
    switch=principled("kb_switch", "#1a1a1c", 0.5),
    cap_a=principled("cap_alpha", "#ebe4d2", 0.38),
    cap_m=principled("cap_mod", "#7e828a", 0.4),
    cap_x=principled("cap_accent", "#e0612d", 0.38),
    leg_d=principled("legend_dark", "#2e2e30", 0.5),
    leg_l=principled("legend_light", "#f4f4f2", 0.5),
    black=principled("black_plastic", "#141416", 0.4),
    fan=principled("fan_plastic", "#1d1e21", 0.55),
    rubber=principled("rubber", "#111111", 0.85),
    metal=principled("metal", "#c9ccd1", 0.25, 1.0),
    steel_dark=principled("steel_dark", "#55585e", 0.35, 1.0),
    brass=principled("brass", "#c9a24a", 0.3, 1.0),
    pcb=principled("pcb", "#1c5f2c", 0.4, coat=0.3),
    chip=principled("chip", "#202022", 0.35),
    usb3=principled("usb3_blue", "#1f5bd6", 0.4),
    heatsink=principled("heatsink", "#2a5fd0", 0.32, 0.85),
    bezel=principled("screen_bezel", "#0b0b0c", 0.08, coat=1.0),
    driver=principled("screen_back", "#3a3d40", 0.5, 0.6),
    label=principled("fan_label", "#b9a37a", 0.6),
    led_g=principled("led_green", "#20ff60", 0.3, emit="#20ff60", strength=6),
    led_y=principled("led_amber", "#ffb020", 0.3, emit="#ffb020", strength=6),
    gold=principled("gold", "#d8b04a", 0.25, 1.0),
    cone=principled("spk_cone", "#2a2a2c", 0.85),           # matte treated-paper cone
    surround=principled("spk_surround", "#171718", 0.7),    # rubber roll surround
    dustcap=principled("spk_dustcap", "#0e0e10", 0.3, coat=0.4),
    spk_frame=principled("spk_frame", "#1b1c1f", 0.35, 0.8),  # black-painted steel basket
    magnet=principled("spk_magnet", "#8d9096", 0.3, 1.0),
    wire_r=principled("wire_red", "#b3221c", 0.45),
    wire_k=principled("wire_black", "#151515", 0.45),
    btn_red=principled("button_red", "#c8261e", 0.35),
)
_cmat = {}


def comp_mat(color):
    """Plain components (audio board, converter, hub...) keep their own colour."""
    if color not in _cmat:
        _cmat[color] = principled(f"comp_{color}", color, 0.45)
    return _cmat[color]


def screen_mat():
    m, nt, b = new_mat("screen_image")
    N, L = nt.nodes, nt.links
    tex = N.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(SC["screen_image"])
    tex.extension = "EXTEND"
    L.new(tex.outputs["Color"], b.inputs["Emission Color"])
    setin(b, "Emission Strength", 1.1)
    setin(b, "Base Color", (0.0, 0.0, 0.0, 1))
    setin(b, "Roughness", 0.12)
    setin(b, "Specular IOR Level", 0.15)
    return m


M["screen"] = screen_mat()


# ----------------------------------------------------------------------------
# groups (one empty per piece, so the exploded view can move dressing with it)
# ----------------------------------------------------------------------------
GROUPS = {}


def group(name):
    if name not in GROUPS:
        e = bpy.data.objects.new(f"G_{name}", None)
        coll.objects.link(e)
        GROUPS[name] = e
    return GROUPS[name]


def frame(pname):
    """Local (u, v, w) mm -> world (m) matrix of a piece's frame."""
    p = PIECES[pname]
    U, V, Nn, O = (Vector(p[k]) for k in ("U", "V", "N", "O"))
    m = Matrix.Identity(4)
    for r in range(3):
        m[r][0], m[r][1], m[r][2], m[r][3] = U[r], V[r], Nn[r], O[r] * S
    return m


def link(obj, grp):
    coll.objects.link(obj)
    obj.parent = group(grp)
    return obj


# ----------------------------------------------------------------------------
# wood (and any flat piece): extrude the exact outline
# ----------------------------------------------------------------------------
def slab(p, face_mat, edge_mat, grp=None, name=None):
    if p.get("tris"):
        me = slab_mesh(p)
    else:
        me = slab_curve(p)
    me.materials.append(face_mat)
    me.materials.append(edge_mat)
    for poly in me.polygons:
        poly.material_index = 0 if abs(poly.normal.z) > 0.9 else 1
    ob = bpy.data.objects.new(name or p["name"], me)
    ob.matrix_world = frame(p["name"])
    link(ob, grp or p["name"])
    return ob


def slab_mesh(p):
    """Extrude the outline using the triangulation exported by enclosure.py."""
    bm = bmesh.new()
    z0, z1 = p["w0"] * S, (p["w0"] + p["thk"]) * S
    flat = [xy for r in p["rings"] for xy in r]
    lo = [bm.verts.new((x * S, y * S, z0)) for x, y in flat]
    hi = [bm.verts.new((x * S, y * S, z1)) for x, y in flat]
    for a, b, c in p["tris"]:
        (ax, ay), (bx, by), (cx, cy) = flat[a], flat[b], flat[c]
        if (bx - ax) * (cy - ay) - (by - ay) * (cx - ax) < 0:
            b, c = c, b
        bm.faces.new((hi[a], hi[b], hi[c]))
        bm.faces.new((lo[a], lo[c], lo[b]))
    k = 0
    for r in p["rings"]:
        n = len(r)
        for i in range(n):
            a, b = k + i, k + (i + 1) % n
            try:
                bm.faces.new((lo[a], lo[b], hi[b], hi[a]))
            except ValueError:
                pass
        k += n
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(f"me_{p['name']}")
    bm.to_mesh(me)
    bm.free()
    return me


def slab_curve(p):
    cu = bpy.data.curves.new(f"cu_{p['name']}", "CURVE")
    cu.dimensions = "2D"
    cu.fill_mode = "BOTH"
    cu.extrude = p["thk"] * S / 2
    for r in p["rings"]:
        sp = cu.splines.new("POLY")
        sp.points.add(len(r) - 1)
        for i, (x, y) in enumerate(r):
            sp.points[i].co = (x * S, y * S, 0.0, 1.0)
        sp.use_cyclic_u = True
    tmp = bpy.data.objects.new("tmp", cu)
    coll.objects.link(tmp)
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(tmp.evaluated_get(dg))
    bpy.data.objects.remove(tmp, do_unlink=True)
    bpy.data.curves.remove(cu)
    dz = (p["w0"] + p["thk"] / 2) * S
    me.transform(Matrix.Translation((0, 0, dz)))
    return me


# ----------------------------------------------------------------------------
# small mesh builder for the dressed components (coordinates in local mm)
# ----------------------------------------------------------------------------
class Mesh:
    def __init__(self):
        self.bm = bmesh.new()
        self.mats = []

    def _mi(self, mat):
        if mat not in self.mats:
            self.mats.append(mat)
        return self.mats.index(mat)

    def _tag(self, verts, mat):
        mi = self._mi(mat)
        for f in {f for v in verts for f in v.link_faces}:
            f.material_index = mi

    def box(self, x0, y0, z0, x1, y1, z1, mat, top_inset=0.0, top_inset_y=None, xf=None):
        """Box (optionally tapered: top shrunk by top_inset in x / top_inset_y in y)."""
        iy = top_inset if top_inset_y is None else top_inset_y
        iyf, iyb = (iy, iy) if not isinstance(iy, tuple) else iy
        pts = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
               (x0 + top_inset, y0 + iyf, z1), (x1 - top_inset, y0 + iyf, z1),
               (x1 - top_inset, y1 - iyb, z1), (x0 + top_inset, y1 - iyb, z1)]
        vs = []
        for p in pts:
            v = Vector(p) * S
            if xf is not None:
                v = xf @ v
            vs.append(self.bm.verts.new(v))
        for a, b, c, d in ((0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)):
            self.bm.faces.new((vs[a], vs[b], vs[c], vs[d]))
        self._tag(vs, mat)
        return vs

    def cyl(self, cx, cy, z0, z1, r, mat, segs=24, r2=None, xf=None):
        m = Matrix.Translation(Vector((cx, cy, (z0 + z1) / 2)) * S)
        if xf is not None:
            m = xf @ m
        res = bmesh.ops.create_cone(self.bm, cap_ends=True, cap_tris=False, segments=segs,
                                    radius1=r * S, radius2=(r if r2 is None else r2) * S,
                                    depth=abs(z1 - z0) * S, matrix=m)
        self._tag(res["verts"], mat)

    def lathe(self, cx, cy, prof, mat, segs=48, xf=None):
        """Surface of revolution around the local z axis through (cx, cy): prof = [(r, z), ...].
        A point with r = 0 closes the surface (no hole)."""
        base = Matrix.Translation(Vector((cx, cy, 0)) * S)
        if xf is not None:
            base = xf @ base
        rings = []
        for r, z in prof:
            if r <= 1e-6:
                rings.append([self.bm.verts.new(base @ (Vector((0, 0, z)) * S))])
                continue
            rings.append([self.bm.verts.new(base @ (Vector((r * math.cos(2 * math.pi * i / segs),
                                                             r * math.sin(2 * math.pi * i / segs), z)) * S))
                          for i in range(segs)])
        mi = self._mi(mat)
        for a, b in zip(rings, rings[1:]):
            for i in range(segs):
                j = (i + 1) % segs
                if len(a) == 1:
                    vs = (a[0], b[i], b[j])
                elif len(b) == 1:
                    vs = (a[i], a[j], b[0])
                else:
                    vs = (a[i], a[j], b[j], b[i])
                self.bm.faces.new(vs).material_index = mi

    def quad_uv(self, x0, y0, x1, y1, z, mat, flip=True):
        """Single quad facing -z (towards the viewer of the face frame), UV = image."""
        uv = self.bm.loops.layers.uv.verify()
        c = [(x0, y0), (x0, y1), (x1, y1), (x1, y0)] if flip else [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
        vs = [self.bm.verts.new(Vector((x, y, z)) * S) for x, y in c]
        f = self.bm.faces.new(vs)
        f.material_index = self._mi(mat)
        for lp in f.loops:
            x, y = lp.vert.co.x / S, lp.vert.co.y / S
            lp[uv].uv = ((x - x0) / (x1 - x0), 1.0 - (y - y0) / (y1 - y0))

    def done(self, name, mtx, grp, bevel=0.0, smooth=False):
        me = bpy.data.meshes.new(name)
        bmesh.ops.recalc_face_normals(self.bm, faces=self.bm.faces)
        self.bm.to_mesh(me)
        self.bm.free()
        for m in self.mats:
            me.materials.append(m)
        if smooth:
            for p in me.polygons:
                p.use_smooth = True
        ob = bpy.data.objects.new(name, me)
        ob.matrix_world = mtx
        link(ob, grp)
        if bevel > 0:
            md = ob.modifiers.new("bevel", "BEVEL")
            md.width = bevel * S
            md.segments = 2
            md.limit_method = "ANGLE"
            md.harden_normals = False
        return ob


def text(body, size, mtx_local, mat, grp, frame_m):
    cu = bpy.data.curves.new("txt", "FONT")
    cu.body = body
    cu.size = size * S
    cu.align_x = "CENTER"
    cu.align_y = "CENTER"
    cu.space_line = 0.95
    if FONT:
        cu.font = FONT
    cu.materials.append(mat)
    ob = bpy.data.objects.new("legend", cu)
    ob.matrix_world = frame_m @ mtx_local
    link(ob, grp)
    return ob


FONT = None
for fp in (r"C:\Windows\Fonts\segoeui.ttf", r"C:\Windows\Fonts\arial.ttf",
           "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",       # Debian / Ubuntu
           "/usr/share/fonts/TTF/DejaVuSans.ttf",                   # Arch
           "/usr/share/fonts/dejavu-sans-fonts/DejaVuSans.ttf"):    # Fedora
    if os.path.exists(fp):
        FONT = bpy.data.fonts.load(fp)
        break


# ----------------------------------------------------------------------------
# keyboard: 65 % AZERTY (close to the Keyz Hydrogen footprint, 316 x 104)
# ----------------------------------------------------------------------------
ROWS = [
    [("Esc", 1, "x"), ("1\n&", 1), ("2\né", 1), ("3\n\"", 1), ("4\n'", 1), ("5\n(", 1), ("6\n-", 1),
     ("7\nè", 1), ("8\n_", 1), ("9\nç", 1), ("0\nà", 1), ("°\n)", 1), ("+\n=", 1), ("←", 2, "m"),
     ("Suppr", 1, "m")],
    [("Tab", 1.5, "m"), ("A", 1), ("Z", 1), ("E", 1), ("R", 1), ("T", 1), ("Y", 1), ("U", 1), ("I", 1),
     ("O", 1), ("P", 1), ("¨\n^", 1), ("£\n$", 1), ("Entrée", 1.5, "enter"), ("Pg↑", 1, "m")],
    [("Verr\nMaj", 1.75, "m"), ("Q", 1), ("S", 1), ("D", 1), ("F", 1), ("G", 1), ("H", 1), ("J", 1),
     ("K", 1), ("L", 1), ("M", 1), ("%\nù", 1), ("µ\n*", 1), ("", 1.25, "enter2"), ("Pg↓", 1, "m")],
    [("⇧", 1.25, "m"), (">\n<", 1), ("W", 1), ("X", 1), ("C", 1), ("V", 1), ("B", 1), ("N", 1),
     ("?\n,", 1), (".\n;", 1), ("/\n:", 1), ("§\n!", 1), ("⇧", 1.75, "m"), ("↑", 1, "m"), ("Fin", 1, "m")],
    [("Ctrl", 1.25, "m"), ("Win", 1.25, "m"), ("Alt", 1.25, "m"), ("", 6.25, "a"), ("Alt Gr", 1, "m"),
     ("Fn", 1, "m"), ("Ctrl", 1, "m"), ("←", 1, "m"), ("↓", 1, "m"), ("→", 1, "m")],
]
ROW_H = [9.2, 8.6, 8.2, 8.6, 9.0]   # keycap heights, number row .. space row


def keyboard():
    p = PIECES["keyboard"]
    F = frame("keyboard")
    kw, kd, kh = P["kb_w"], P["kb_d"], P["kb_h"]
    u = 19.05
    case_h = kh - P["kb_keys_h"]           # the keyboard's own case; only the keys rise above it
    gap = 1.5                              # switch housing visible under the caps
    row_h = [h * (P["kb_keys_h"] - gap) / max(ROW_H) for h in ROW_H]
    x0 = (kw - 16 * u) / 2
    y0 = (kd - 5 * u) / 2
    m = Mesh()
    m.box(0, 0, 0, kw, kd, case_h, M["case"])
    m.done("kb_case", F, "keyboard", bevel=2.5)
    caps, sw = Mesh(), Mesh()
    zc = case_h + gap
    for r, row in enumerate(ROWS):
        x = x0
        yc0 = y0 + (4 - r) * u
        for k in row:
            label, wu = k[0], k[1]
            cls = k[2] if len(k) > 2 else "a"
            w = wu * u
            ch = row_h[r]
            mat = {"a": M["cap_a"], "m": M["cap_m"], "x": M["cap_x"], "enter": M["cap_x"], "enter2": M["cap_x"]}[cls]
            bx0, bx1, by0, by1 = x + 0.5, x + w - 0.5, yc0 + 0.5, yc0 + u - 0.5
            if cls == "enter":
                ch = row_h[1]
                by0 -= 1.0          # joins the lower half of the ISO enter
            if cls == "enter2":
                ch = row_h[1]
                by1 += 1.0
            caps.box(bx0, by0, zc, bx1, by1, zc + ch, mat, top_inset=2.4,
                     top_inset_y=(1.2 if cls == "enter2" else 3.0, 1.2 if cls == "enter" else 1.6))
            sw.box(x + w / 2 - 7, yc0 + u / 2 - 7, case_h - 1, x + w / 2 + 7, yc0 + u / 2 + 7, zc + 0.5, M["switch"])
            if label:
                lm = M["leg_d"] if cls == "a" else M["leg_l"]
                multi = "\n" in label
                sz = 4.8 if multi else (7.0 if len(label) == 1 else 3.8)
                if label in ("←", "→", "↑", "↓", "⇧"):
                    sz = 7.0
                lx, ly = x + w / 2, yc0 + u / 2 + 0.6
                if multi or len(label) == 1 and cls == "a":
                    lx = x + w / 2 - 1.2
                text(label, sz, Matrix.Translation(Vector((lx, ly, zc + ch + 0.03)) * S), lm, "keyboard", F)
            x += w
    caps.done("kb_caps", F, "keyboard", bevel=0.8)
    sw.done("kb_switches", F, "keyboard")
    # cable: from the back of the keyboard, under the back deck strip, to the board's USB 2 port
    cx = DR["kb_cable"]["x"] - p["O"][0]
    a = F @ (Vector((cx, kd + 1, case_h * 0.5)) * S)
    a2 = F @ (Vector((cx, kd + 14, case_h * 0.3)) * S)
    bd = DR["board"]
    Fb = frame("base")
    e = Fb @ (Vector((bd["x0"] + bd["w"] + 8, bd["y0"] + 10, bd["z"] + 4)) * S)
    e1 = Fb @ (Vector((bd["x0"] + bd["w"] + 25, bd["y0"] + 10, bd["z"] + 4)) * S)
    mid = Vector(((a2.x + e1.x) / 2, (a2.y + e1.y) / 2, e1.z + 0.02))
    cable([a, a2, mid, e1, e], 1.9, "keyboard")
    usb = Mesh()   # plug
    usb.box(bd["x0"] + bd["w"] - 2, bd["y0"] + 4, bd["z"] + 1.6, bd["x0"] + bd["w"] + 10, bd["y0"] + 16,
            bd["z"] + 9, M["black"])
    usb.done("kb_usb_plug", Fb, "sbc", bevel=0.8)


def cable(pts, r, grp, mat=None):
    cu = bpy.data.curves.new("cable", "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = r * S
    cu.bevel_resolution = 3
    sp = cu.splines.new("NURBS")
    sp.points.add(len(pts) - 1)
    for i, q in enumerate(pts):
        sp.points[i].co = (q.x, q.y, q.z, 1.0)
    sp.order_u = 3
    sp.use_endpoint_u = True
    sp.resolution_u = 24
    cu.materials.append(mat or M["black"])
    ob = bpy.data.objects.new("cable", cu)
    link(ob, grp)
    return ob


# ----------------------------------------------------------------------------
# screen: glossy panel + image on the active area
# ----------------------------------------------------------------------------
def screen():
    p = PIECES["screen"]
    F = frame("face")
    x0, y0, x1, y1 = p["bounds"]
    w0, et = p["w0"], p["thk"]
    m = Mesh()
    m.box(x0, y0, w0 + 1.2, x1, y1, w0 + et, M["driver"])
    m.box(x0 + 0.3, y0 + 0.3, w0, x1 - 0.3, y1 - 0.3, w0 + 1.2, M["bezel"])
    a = DR["active"]
    (cu_, cv_), aw, ah = a["c"], a["w"], a["h"]
    m.quad_uv(cu_ - aw / 2, cv_ - ah / 2, cu_ + aw / 2, cv_ + ah / 2, w0 - 0.03, M["screen"])
    m.done("screen", F, "screen")
    dr = PIECES["screen_driver"]
    slab(dr, M["driver"], M["driver"], grp="screen", name="screen_driver")
    pcb = Mesh()
    bx0, by0, bx1, by1 = dr["bounds"]
    zb = dr["w0"] + dr["thk"]
    cxm, cym = (bx0 + bx1) / 2, (by0 + by1) / 2
    pcb.box(cxm - 60, cym - 35, zb, cxm + 60, cym + 35, zb + 1.6, M["pcb"])
    pcb.box(cxm - 15, cym - 15, zb + 1.6, cxm + 15, cym + 15, zb + 3, M["chip"])
    pcb.done("screen_pcb", F, "screen")


# ----------------------------------------------------------------------------
# Odroid XU4: PCB, rear ports, tall blue heatsink, standoffs
# ----------------------------------------------------------------------------
def board():
    bd = DR["board"]
    F = frame("base")
    x0, y0, y1, w, z = bd["x0"], bd["y0"], bd["y1"], bd["w"], bd["z"]
    tz = z + 1.6
    m = Mesh()
    m.box(x0, y0, z, x0 + w, y1, tz, M["pcb"])
    # chips, eMMC module, GPIO header
    m.box(x0 + 6, y0 + 4, tz, x0 + 24, y0 + 22, tz + 1.2, M["chip"])
    m.box(x0 + 7, y0 + 5, tz + 1.2, x0 + 23, y0 + 21, tz + 2.0, M["pcb"])
    m.box(x0 + 60, y0 + 22, tz, x0 + 72, y0 + 32, tz + 1.0, M["chip"])
    m.box(x0 + 15, y0 + 1.5, tz, x0 + 15 + 38, y0 + 6.5, tz + 8.5, M["black"])
    for i in range(15):
        for j in range(2):
            px, py = x0 + 16.3 + i * 2.54, y0 + 2.8 + j * 2.54
            m.box(px - 0.32, py - 0.32, tz + 8.5, px + 0.32, py + 0.32, tz + 11.5, M["gold"])
    # rear ports, along the back edge (approximate positions)
    fy = y1 + 1.5
    # DC jack
    m.box(x0 + 3, y1 - 13, tz, x0 + 12, fy, tz + 11, M["black"])
    m.box(x0 + 5, fy, tz + 3, x0 + 10, fy + 0.05, tz + 8, M["steel_dark"])
    # HDMI
    m.box(x0 + 17, y1 - 11, tz, x0 + 32, fy, tz + 6, M["metal"])
    m.box(x0 + 18.2, fy, tz + 1.2, x0 + 30.8, fy + 0.05, tz + 4.8, M["black"])
    # RJ45 + LEDs
    m.box(x0 + 37, y1 - 21, tz, x0 + 53, fy, tz + 13.5, M["metal"])
    m.box(x0 + 39, fy, tz + 1.5, x0 + 51, fy + 0.05, tz + 9.5, M["black"])
    m.box(x0 + 38, fy, tz + 10.5, x0 + 41, fy + 0.08, tz + 12.5, M["led_g"])
    m.box(x0 + 49, fy, tz + 10.5, x0 + 52, fy + 0.08, tz + 12.5, M["led_y"])
    # USB 3.0 double stack
    m.box(x0 + 60, y1 - 17.5, tz, x0 + 75, fy, tz + 16, M["metal"])
    for zz in (tz + 1.5, tz + 9.0):
        m.box(x0 + 61.5, fy, zz, x0 + 73.5, fy + 0.05, zz + 5.5, M["black"])
        m.box(x0 + 62.5, fy, zz + 3.0, x0 + 72.5, fy + 0.1, zz + 4.6, M["usb3"])
    # USB 2.0 on the right edge (keyboard plugs in here)
    m.box(x0 + w - 13, y0 + 4, tz, x0 + w + 1, y0 + 17, tz + 7, M["metal"])
    # standoffs + screws
    for hx, hy in bd["holes"]:
        m.cyl(hx, hy, bd["tray_z"], z, 2.75, M["brass"], segs=6)
        m.cyl(hx, hy, tz, tz + 2.0, 2.8, M["metal"], segs=20)
    # heatsink: base + vertical fins running front-back (air rises and flows to the fan)
    hx, hy = bd["hs_c"]
    hw, hd, hh = bd["hs"]
    hz = bd["hs_z"]
    m.box(hx - hw / 2, hy - hd / 2, hz, hx + hw / 2, hy + hd / 2, hz + 3.0, M["heatsink"])
    nf = 11
    for i in range(nf):
        fx = hx - hw / 2 + 0.6 + i * (hw - 1.2 - 1.2) / (nf - 1)
        m.box(fx, hy - hd / 2, hz + 3.0, fx + 1.2, hy + hd / 2, hz + hh, M["heatsink"])
    m.done("odroid_xu4", F, "sbc", bevel=0.3)
    # tray screws (under the base) + rubber feet
    s = Mesh()
    for tx, ty in DR["tray_screws"]["pts"]:
        s.cyl(tx, ty, -1.8, 0.0, 3.0, M["metal"], segs=20)
    for fx, fy2 in DR["feet"]["pts"]:
        s.cyl(fx, fy2, -DR["feet"]["h"], 0.0, 9.0, M["rubber"], segs=32, r2=10.0)
    s.done("feet_screws", F, "base", bevel=0.6)


# ----------------------------------------------------------------------------
# back panel: 80 mm fan behind the grille, screws, RJ45 screws, DC jack + cord
# ----------------------------------------------------------------------------
def fan_and_back():
    fd = DR["fan"]
    F = frame("back")
    (fu, fv), fs, ft, fw = fd["c"], fd["size"], fd["thk"], fd["w"]
    slab(PIECES["fan"], M["fan"], M["fan"], grp="fan", name="fan_frame")
    m = Mesh()
    # hub, spokes (on the outlet side, facing the grille), 7 blades
    m.cyl(fu, fv, fw + 1.0, fw + ft - 1.0, 15.0, M["fan"], segs=40)
    m.cyl(fu, fv, fw - 0.05, fw + 1.0, 13.0, M["label"], segs=40)
    for k in range(4):
        a = math.radians(45 + 90 * k)
        xf = Matrix.Translation(Vector((fu, fv, 0)) * S) @ Matrix.Rotation(a, 4, "Z")
        m.box(14, -1.2, fw + 0.5, fs / 2 * 1.35, 1.2, fw + 3.0, M["fan"], xf=xf)
    for k in range(7):
        a = 2 * math.pi * k / 7
        xf = (Matrix.Translation(Vector((fu, fv, fw + ft / 2)) * S) @ Matrix.Rotation(a, 4, "Z")
              @ Matrix.Rotation(math.radians(32), 4, "X"))
        m.box(14.5, -8.5, -0.7, fs / 2 - 2.5, 8.5, 0.7, M["fan"], xf=xf)
    # fan screws (heads outside the back panel) + back panel screws
    for x, y in fd["screws"]:
        m.cyl(x, y, -2.4, 0.0, 3.6, M["steel_dark"], segs=24, r2=3.0)
    for x, y in DR["back_screws"]["pts"]:
        m.cyl(x, y, -2.2, 0.0, 3.4, M["metal"], segs=24, r2=2.8)
    io = DR["io"]
    m.done("fan_and_screws", F, "fan", bevel=0.2)
    # RJ45 extension: black flange outside the panel, socket opening, 2 screws
    if "rj45_ext" in PIECES and io["plate_screws"]:
        (ax, ay), (bx, by) = io["plate_screws"][0], io["plate_screws"][-1]
        cx, cy = (ax + bx) / 2, (ay + by) / 2
        hw, hh = abs(bx - ax) / 2 + 5.0, P["rj45_cut"][1] / 2 + 3.5
        rj = Mesh()
        rj.box(cx - hw, cy - hh, -2.0, cx + hw, cy + hh, 0.0, M["black"], top_inset=-0.6)
        rj.box(cx - 6.4, cy - 5.6, -2.05, cx + 6.4, cy + 5.0, -0.5, M["chip"])
        rj.box(cx - 3.0, cy + 5.0, -2.05, cx + 3.0, cy + 6.8, -0.5, M["chip"])    # latch notch
        for k in range(8):
            px = cx - 4.45 + k * 1.27
            rj.box(px - 0.3, cy - 5.6, -1.2, px + 0.3, cy - 4.4, -0.55, M["gold"])
        for x, y in io["plate_screws"]:
            rj.cyl(x, y, -3.4, -2.0, 3.0, M["metal"], segs=24, r2=2.5)
        rj.done("rj45_socket", F, "rj45_ext", bevel=0.25)
    # panel-mount DC jack (+ plugged-in power cord)
    if io["dc"]:
        j = Mesh()
        x, y = io["dc"]
        r = io["dc_d"] / 2
        j.cyl(x, y, -2.5, 0.0, r + 2.5, M["steel_dark"], segs=6)
        j.cyl(x, y, 0.0, T + 14, r - 0.4, M["black"], segs=24)
        j.cyl(x, y, -24, -2.6, 5.0, M["black"], segs=32, r2=4.2)
        j.cyl(x, y, -34, -24, 3.2, M["black"], segs=24, r2=2.4)
        j.done("dc_jack", F, "back", bevel=0.4)
        a = F @ (Vector((x, y, -33)) * S)
        b = F @ (Vector((x, y, -60)) * S)
        c = Vector((b.x, b.y + 0.02, -DR["feet"]["h"] * S + 0.003))
        d = Vector((b.x - 0.05, b.y + 0.14, -DR["feet"]["h"] * S + 0.003))
        e = Vector((b.x - 0.12, b.y + 1.2, -DR["feet"]["h"] * S + 0.003))   # runs off out of frame
        cable([a, b, c, d, e], 1.9, "back")
    if io["btn"]:
        bt = Mesh()
        x, y = io["btn"]
        bt.cyl(x, y, -3.0, 0.0, io["btn_d"] / 2 + 2, M["metal"], segs=32)
        bt.cyl(x, y, -4.0, -3.0, io["btn_d"] / 2 - 1, M["black"], segs=32)
        bt.done("power_button", F, "back", bevel=0.3)


# ----------------------------------------------------------------------------
# speakers: Dayton CE32A-8, surface mounted in the face (local w < 0 = outside)
# ----------------------------------------------------------------------------
def speakers():
    amp = PIECES.get("amplifier")
    for side in "LR":
        nm = f"speaker_{side}"
        if nm not in PIECES:
            continue
        p = PIECES[nm]
        F = frame(nm)
        x0, y0, x1, y1 = p["bounds"]
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        R = P["spk_d"] / 2
        fl = P["spk_flange"]
        rc = P["spk_cut_d"] / 2 - 0.15        # basket body, inside the cut-out
        depth = p["thk"]                      # behind the face's outer surface
        m = Mesh()
        # front: steel rim
        m.lathe(cx, cy, [(R - 2.6, -0.35), (R - 2.2, -fl), (R - 0.4, -fl), (R, -fl + 0.4), (R, 0.0)],
                M["spk_frame"], segs=64)
        # fat half-roll rubber surround (as on the CE32A), then a concave cone dish all the way to the
        # centre: no dust cap
        sr, sc_ = R - 2.6, 9.6
        rr, mid = (sr - sc_) / 2, (sr + sc_) / 2
        m.lathe(cx, cy, [(mid + rr * math.cos(math.pi * i / 14), -0.35 - rr * 1.25 * math.sin(math.pi * i / 14))
                         for i in range(15)], M["surround"], segs=72)
        m.lathe(cx, cy, [(sc_ * (1 - i / 12), -0.35 + 3.9 * (1 - (1 - i / 12) ** 1.6)) for i in range(13)],
                M["cone"], segs=72)
        # behind: basket, magnet, back plate
        m.lathe(cx, cy, [(R, 0.0), (rc, 0.0), (rc, 3.5), (rc - 1.5, 5.0), (10.2, 6.2), (9.4, 6.2)],
                M["spk_frame"], segs=64)
        m.cyl(cx, cy, 6.2, depth - 1.2, 9.0, M["magnet"], segs=48)
        m.cyl(cx, cy, depth - 1.2, depth, 9.0, M["spk_frame"], segs=48, r2=8.4)
        # solder tabs on the basket (+ red, - black)
        for k, a in enumerate((-0.35, 0.35)):
            xf = Matrix.Translation(Vector((cx, cy, 0)) * S) @ Matrix.Rotation(a + math.pi / 2, 4, "Z")
            m.box(9.6, -1.2, 4.6, 12.6, 1.2, 5.0, M["metal"], xf=xf)
        m.done(nm + "_model", F, nm, bevel=0.1, smooth=True)
        # wires from the tabs down to the amplifier on the audio board
        if amp is None:
            continue
        # route: straight back from the tabs, down behind the face to the base, then forward along
        # the base (under the keyboard shelf) to the amplifier's pads
        Fa = frame("amplifier")
        Fb = frame("base")
        Fbi = Fb.inverted()
        ax0, ay0, ax1, ay1 = amp["bounds"]
        az = amp["w0"] + amp["thk"]
        for k, (a, mat) in enumerate(((-0.35, M["wire_r"]), (0.35, M["wire_k"]))):
            ang = a + math.pi / 2
            tx, ty = cx + 12.0 * math.cos(ang), cy + 12.0 * math.sin(ang)
            pa = F @ (Vector((tx, ty, 5.2)) * S)
            pb = F @ (Vector((tx, ty, 20.0)) * S)
            lb = (Fbi @ pb) / S                         # in the base frame (mm)
            xw = lb.x + (6 if side == "L" else -6) + k * 2.0
            q1 = Fb @ (Vector((xw, lb.y + 6, T + 30)) * S)
            q2 = Fb @ (Vector((xw, lb.y - 4, T + 3)) * S)
            ex = ax0 + 4 + k * 3 + (0 if side == "L" else 9)
            pe = Fa @ (Vector((ex, ay1 - 2, az + 0.6)) * S)
            pd = Fa @ (Vector((ex, ay1 + 12, az + 3)) * S)
            q3 = Fb @ (Vector((xw, (Fbi @ pd).y / S + 15, T + 3)) * S)
            cable([pa, pb, q1, q2, q3, pd, pe], 0.65, nm, mat)


# ----------------------------------------------------------------------------
# side panel jacks: dual stacked USB extension (right), power button (left)
# ----------------------------------------------------------------------------
def side_jacks():
    def zf(d):
        """local w of a point d mm OUTSIDE the panel's outer surface (d < 0 = inside)"""
        return lambda k: d["w_out"] + d["out"] * k
    if "usb" in DR:
        d = DR["usb"]
        F = frame(d["frame"])
        z = zf(d)
        cx, cy = d["c"]
        hs = P["usb_screws"] / 2
        m = Mesh()
        m.box(cx - hs - 4.5, cy - P["usb_cut"][1] / 2 - 2.5, z(2.0), cx + hs + 4.5, cy + P["usb_cut"][1] / 2 + 2.5,
              z(0.0), M["black"])
        for dy in (-4.2, 4.2):           # 2 stacked USB-A sockets, tongue at the bottom of each
            m.box(cx - 6.6, cy + dy - 2.9, z(2.05), cx + 6.6, cy + dy + 2.9, z(0.3), M["metal"])
            m.box(cx - 6.0, cy + dy - 2.35, z(2.1), cx + 6.0, cy + dy + 2.35, z(0.4), M["chip"])
            m.box(cx - 5.4, cy + dy - 2.2, z(1.6), cx + 5.4, cy + dy - 0.3, z(0.45), M["usb3"])
        for x, y in d["screws"]:
            # domed head: narrower on the outside (cyl's r is at the lower local w, r2 at the upper)
            ro, ri = 2.5, 3.0
            m.cyl(x, y, z(3.4), z(2.0), ri if d["out"] > 0 else ro, M["metal"], segs=24,
                  r2=ro if d["out"] > 0 else ri)
        m.done("usb_panel", F, "usb_ext", bevel=0.2)
    if "btn" in DR:
        d = DR["btn"]
        F = frame(d["frame"])
        z = zf(d)
        cx, cy = d["c"]
        r = d["d"] / 2
        m = Mesh()
        m.cyl(cx, cy, z(1.8), z(0.0), r + 2.8, M["metal"], segs=6)               # hex nut
        m.cyl(cx, cy, z(2.8), z(1.8), r + 0.9, M["metal"], segs=40)             # bushing
        m.lathe(cx, cy, [(3.5, z(2.8)), (3.5, z(4.6)), (3.1, z(5.3)), (2.0, z(5.6)), (0.0, z(5.7))],
                M["btn_red"], segs=40)
        m.cyl(cx, cy, z(-T), z(-T - 9.0), r + 1.5, M["black"], segs=32)        # body + terminals inside
        m.done("power_button_model", F, "power_button", bevel=0.15, smooth=True)


def retainer_screws():
    rs = DR["retainer_screws"]
    m = Mesh()
    for x, y in rs["pts"]:
        m.cyl(x, y, rs["w"], rs["w"] + 2.2, 3.4, M["metal"], segs=20, r2=2.8)
    m.done("retainer_screws", frame("face"), "screen_retainer")


# ----------------------------------------------------------------------------
# build the scene
# ----------------------------------------------------------------------------
DRESSED = {"keyboard", "screen", "screen_driver", "sbc", "sbc_ports", "heatsink", "fan", "fan_hub",
           "speaker_L", "speaker_R", "speaker_L_flange", "speaker_R_flange", "power_button"}
for p in SC["pieces"]:
    if p["name"] in DRESSED:
        continue
    if p["kind"] == "buy":
        slab(p, PINE, PINE)
    elif p["kind"] == "component":
        mt = M["black"] if p["color"] == "#555555" else comp_mat(p["color"])
        slab(p, mt, mt)
    else:
        slab(p, wood_face(p["color"]), EDGE)
keyboard()
screen()
board()
fan_and_back()
speakers()
side_jacks()
retainer_screws()

# ----------------------------------------------------------------------------
# stage: cyclorama + 3 area lights on a rig that turns with the camera
# ----------------------------------------------------------------------------
W, D, H = SC["W"] * S, SC["D"] * S, SC["H"] * S
floor_z = -P["feet_h"] * S
CENTER = Vector((W / 2, D / 2, H / 2))
rig = bpy.data.objects.new("rig", None)
coll.objects.link(rig)
rig.location = (W / 2, D / 2, floor_z)

bm = bmesh.new()
prof = [(y, 0.0) for y in (-3.0, -1.0, 0.0, 0.3)]
R = 0.45
for i in range(1, 13):
    a = math.pi / 2 * i / 12
    prof.append((0.3 + R * math.sin(a), R * (1 - math.cos(a))))
prof.append((0.3 + R, 2.5))
rows = [[bm.verts.new((x, y, z)) for (y, z) in prof] for x in (-3.0, 3.0)]
for i in range(len(prof) - 1):
    bm.faces.new((rows[0][i], rows[1][i], rows[1][i + 1], rows[0][i + 1]))
me = bpy.data.meshes.new("cyclorama")
bm.to_mesh(me)
bm.free()
for p in me.polygons:
    p.use_smooth = True
me.materials.append(principled("backdrop", "#d9dadc", 0.9))
cyc = bpy.data.objects.new("cyclorama", me)
coll.objects.link(cyc)
cyc.parent = rig


def area(name, loc, size, power, color=(1, 1, 1)):
    ld = bpy.data.lights.new(name, "AREA")
    ld.size = size
    ld.energy = power
    ld.color = color
    lo = bpy.data.objects.new(name, ld)
    coll.objects.link(lo)
    lo.parent = rig
    lo.location = loc
    d = Vector((0, 0, H / 2)) - Vector(loc)
    lo.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    return lo


area("key", (-0.75, -0.9, 0.95), 0.9, 85, (1.0, 0.96, 0.9))
area("fill", (0.95, -0.6, 0.45), 1.2, 30, (0.9, 0.95, 1.0))
area("rim", (0.3, 0.9, 0.9), 0.6, 55)

world = bpy.data.worlds.new("world")
scene.world = world
try:
    world.use_nodes = True
except Exception:
    pass
bg = next((n for n in world.node_tree.nodes if n.type == "BACKGROUND"), None)
if bg is None:
    bg = world.node_tree.nodes.new("ShaderNodeBackground")
    wo = next((n for n in world.node_tree.nodes if n.type == "OUTPUT_WORLD"), None) or \
        world.node_tree.nodes.new("ShaderNodeOutputWorld")
    world.node_tree.links.new(bg.outputs[0], wo.inputs["Surface"])
bg.inputs["Color"].default_value = (0.8, 0.82, 0.85, 1)
bg.inputs["Strength"].default_value = 0.2

cam_d = bpy.data.cameras.new("cam")
cam = bpy.data.objects.new("cam", cam_d)
coll.objects.link(cam)
scene.camera = cam

# ----------------------------------------------------------------------------
# render settings
# ----------------------------------------------------------------------------
r = scene.render
r.resolution_x, r.resolution_y = (1200, 900) if FAST else (1600, 1200)
r.resolution_percentage = 100
r.image_settings.file_format = "PNG"
if FAST:
    for eng in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT"):
        try:
            r.engine = eng
            break
        except TypeError:
            pass
else:
    r.engine = "CYCLES"
    cy = scene.cycles
    cy.samples = 160
    cy.use_adaptive_sampling = True
    cy.use_denoising = True
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        for dev_type in ("OPTIX", "CUDA"):
            try:
                prefs.compute_device_type = dev_type
                prefs.get_devices()
                if any(d.type == dev_type for d in prefs.devices):
                    for d in prefs.devices:
                        d.use = d.type == dev_type
                    cy.device = "GPU"
                    print("Cycles device:", dev_type)
                    break
            except TypeError:
                continue
    except Exception as ex:
        print("GPU setup failed, using CPU:", ex)
try:
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
except TypeError:
    pass


# ----------------------------------------------------------------------------
# views
# ----------------------------------------------------------------------------
def kb_center():
    p = PIECES["keyboard"]
    return frame("keyboard") @ (Vector((P["kb_w"] / 2, P["kb_d"] / 2, P["kb_h"] * 0.6)) * S)


def back_target():
    fd = DR["fan"]
    return frame("back") @ (Vector(((SC["W"] - 2 * T) / 2, fd["c"][1] - 5, 0)) * S)


def spk_center():
    p = PIECES["speaker_L"]
    x0, y0, x1, y1 = p["bounds"]
    return frame("speaker_L") @ (Vector(((x0 + x1) / 2 + 30, (y0 + y1) / 2, 0)) * S)


VIEWS = [
    # name, azimuth (0 = from the front, + = from the right), elevation, target, distance, lens, hide, explode
    ("hero_front", -32, 16, None, 1.0, 55, (), 0),
    ("hero_back", 205, 16, back_target, 0.95, 55, (), 0),
    ("side_cutaway", -90, 8, None, 1.0, 55, ("side_L",), 0),
    ("exploded", -38, 24, None, 1.45, 50, (), 60),
    ("top_keyboard", -12, 52, kb_center, 0.42, 60, (), 0),
    ("speaker_closeup", -28, 30, spk_center, 0.2, 70, (), 0),
]


def set_hidden(names, hidden):
    for nm in names:
        g = GROUPS.get(nm)
        if g:
            for o in g.children_recursive:
                o.hide_render = hidden
                o.hide_viewport = hidden


def explode(amount):
    for p in SC["pieces"]:
        g = GROUPS.get(p["name"])
        if g:
            g.location = Vector(p["explode"]) * amount * S


radius = 0.5 * math.sqrt(W * W + D * D + H * H)
done = []
for name, az, el, tgt, dist, lens, hide, ex in VIEWS:
    explode(ex)
    set_hidden(hide, True)
    target = tgt() if tgt else CENTER.copy()
    cam_d.lens = lens
    fov = 2 * math.atan(18.0 / lens)
    dd = dist * radius / math.sin(fov / 2) * 1.08
    a, e = math.radians(az), math.radians(el)
    dirv = Vector((math.cos(e) * math.sin(a), -math.cos(e) * math.cos(a), math.sin(e)))
    cam.location = target + dirv * dd
    cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
    cam_d.dof.use_dof = name in ("hero_back", "top_keyboard", "speaker_closeup")
    cam_d.dof.focus_distance = dd
    cam_d.dof.aperture_fstop = 4.0
    rig.rotation_euler = (0, 0, a)
    rig.location.z = floor_z - (ex + 15) * S if ex else floor_z   # exploded base drops below the floor
    out = os.path.join(OUTDIR, f"hq_{name}.png")
    r.filepath = out
    bpy.ops.render.render(write_still=True)
    done.append(out)
    print("rendered", out)
    set_hidden(hide, False)
explode(0)

# leave the .blend on the hero view
rig.rotation_euler = (0, 0, math.radians(-32))
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUTDIR, "okcomputer.blend"))
print("HQ_DONE", len(done))
