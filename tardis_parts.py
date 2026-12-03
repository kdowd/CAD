#!/usr/bin/env python3
"""TARDIS - printable police-box display model (manifold3d + trimesh).

Axes: X = width, Y = depth (front is -Y), Z = up. Units: mm.
A ~1:14 scale box: stepped plinth, four corner posts, two doors, side and
back panels, sign box, stepped roof, lantern and clear lens.

Run:  pip install manifold3d trimesh numpy
      python3 tardis_parts.py

Writes stl_asm/, stl_print/ and, if three.min.js is beside this file,
tardis_parts.html (a self-contained viewer with the geometry inlined).
"""
import base64
import io
import itertools
import json
import os

import numpy as np
import trimesh
from manifold3d import CrossSection as CS
from manifold3d import JoinType as JT
from manifold3d import Manifold as M

HERE = os.path.dirname(os.path.abspath(__file__))

# ------------------------------------------------------------------ parameters
BODY = 96.0                       # body envelope across the corner posts
POST = 10.0                       # corner post section
WALL_T = 4.0                      # wall / door / back thickness
WALL_FACE = 46.5                  # outer face of panels (posts stand 1.5 proud)
Z0 = 10.0                         # body sits on the plinth
BODY_TOP = 152.0
SIGN_Z1 = 165.0
ROOF_Z1 = 187.0
SEG = 32
WIN_W_DOOR, WIN_W_SIDE = 27.0, 42.0
WIN_Z0, WIN_Z1 = 118.0, 144.0
WIN_MUL = 1.8                     # window mullion width
PLINTH1 = 108.0                   # footprint
PLINTH2 = 102.0                   # top step
BASE_RECESS = 96.6                # locating recess for posts + walls
SIGN_W = 100.0
SIGN_RECESS_D = 1.6
PLATE_T = 1.4
ROOF = [                          # (half-size, z0, z1) stepped pyramid
    (53.0, 165.0, 168.0),
    (50.0, 168.0, 171.0),
    (48.0, 171.0, 175.0),
    (43.0, 175.0, 179.0),
    (38.0, 179.0, 183.0),
    (32.0, 183.0, 187.0),
]

# display colours
BLUE = 0x2a68b4                   # painted police-box blue
BLUE_DK = 0x1a4679                # plinth, posts, lantern cage
BLUE_MD = 0x24599a
BLACK = 0x0d0e12                  # sign plates
LENS = 0xffe0a0                   # lantern lens
GLASS = 0xcfe6c4                  # window glazing (clear acrylic)
LED = 0xffd27a

# ------------------------------------------------------------------ helpers


def box(x0, y0, z0, x1, y1, z1):
    return M.cube([x1 - x0, y1 - y0, z1 - z0]).translate([x0, y0, z0])


def cbox(cx, cy, w, d, z0, z1):
    return box(cx - w / 2, cy - d / 2, z0, cx + w / 2, cy + d / 2, z1)


def cyl(x, y, z0, z1, r, seg=SEG):
    return M.cylinder(z1 - z0, r, r, seg).translate([x, y, z0])


def face_cut(m, axis, sign, u0, u1, z0, z1, depth=1.5, through=False):
    """Cut a pocket in a wall. axis 'x' means the wall faces +/-Y."""
    if through:
        a, b = sorted([sign * (WALL_FACE - WALL_T - 0.2), sign * (WALL_FACE + 0.2)])
    else:
        a, b = sorted([sign * (WALL_FACE + 0.02), sign * (WALL_FACE - depth)])
    if axis == 'x':
        return m - box(u0, a, z0, u1, b, z1)
    return m - box(a, u0, z0, b, u1, z1)


# ------------------------------------------------------------------ parts


def base():
    b = M.batch_hull([box(-PLINTH1 / 2, -PLINTH1 / 2, 0, PLINTH1 / 2, PLINTH1 / 2, 0.01),
                      box(-PLINTH2 / 2 - 1, -PLINTH2 / 2 - 1, 6.0, PLINTH2 / 2 + 1, PLINTH2 / 2 + 1, 6.01)])
    b += cbox(0, 0, PLINTH2, PLINTH2, 6, 10)
    b -= cbox(0, 0, BASE_RECESS, BASE_RECESS, 8.5, 10.1)   # locating recess
    return b


def post():
    # outer corner at (+48,+48), chamfered; two 1.5 mm rebates on the inner faces
    pts = np.array([[38, 38], [48, 38], [48, 45], [45, 48], [38, 48]], float)
    p = M.extrude(CS([pts]), BODY_TOP - 8.5).translate([0, 0, 8.5])
    p -= box(38, 42.3, 8.4, 39.6, 46.7, BODY_TOP)
    p -= box(42.3, 38, 8.4, 46.7, 39.6, BODY_TOP)
    return p


def wall(axis, sign, width, win_w, panels, cu=0.0):
    if axis == 'x':
        y0, y1 = sorted([sign * WALL_FACE, sign * (WALL_FACE - WALL_T)])
        m = box(-width / 2, y0, 8.5, width / 2, y1, BODY_TOP)
    else:
        x0, x1 = sorted([sign * WALL_FACE, sign * (WALL_FACE - WALL_T)])
        m = box(x0, -width / 2, 8.5, x1, width / 2, BODY_TOP)

    for z0, z1 in panels:                                   # recessed panels
        m = face_cut(m, axis, sign, -width / 2 + 4, width / 2 - 4, z0, z1, 2.0)

    if win_w:                                               # 3 x 2 window
        pw = (win_w - 2 * WIN_MUL) / 3
        ph = (WIN_Z1 - WIN_Z0 - WIN_MUL) / 2
        for i in range(3):
            u0 = -win_w / 2 + i * (pw + WIN_MUL)
            for j in range(2):
                z0 = WIN_Z0 + j * (ph + WIN_MUL)
                m = face_cut(m, axis, sign, u0, u0 + pw, z0, z0 + ph, through=True)

    if cu:
        m = m.translate([cu, 0, 0] if axis == 'x' else [0, cu, 0])
    return m


def door(sign_x):
    return wall('x', -1, 39.0, WIN_W_DOOR, [(26, 70), (76, 112)], cu=sign_x * 20.0)


def side(sign_x):
    return wall('y', sign_x, 79.0, WIN_W_SIDE, [(26, 70), (76, 112)])


def back():
    return wall('x', 1, 79.0, 0, [(24, 60), (66, 102), (108, 144)])


def sign_box():
    b = cbox(0, 0, SIGN_W, SIGN_W, BODY_TOP, SIGN_Z1)
    b -= cbox(0, 0, 88, 88, BODY_TOP, 162)                  # hollow, 3 mm top
    z0, z1 = 154.5, 163.5
    b -= box(-42, -50.02, z0, 42, -48.4, z1)                # front sign recess
    b -= box(-42, 48.4, z0, 42, 50.02, z1)                  # back
    b -= box(-50.02, -42, z0, -48.4, 42, z1)                # left
    b -= box(48.4, -42, z0, 50.02, 42, z1)                  # right
    return b


def sign_plate(axis, sign):
    """83.8 x 8.6 x 1.4 mm black plate with a 0.4 mm label recess."""
    inset = 0.1
    w, h = 83.8, 8.6
    zc = 159.0
    if axis == 'y':
        y0, y1 = sorted([sign * 49.9, sign * 48.5])
        m = box(-w / 2, y0, zc - h / 2, w / 2, y1, zc + h / 2)
        m -= box(-w / 2 + 1.5, min(sign * 49.9, sign * 49.5), zc - h / 2 + 1.5,
                 w / 2 - 1.5, max(sign * 49.9, sign * 49.5), zc + h / 2 - 1.5)
    else:
        x0, x1 = sorted([sign * 49.9, sign * 48.5])
        m = box(x0, -w / 2, zc - h / 2, x1, w / 2, zc + h / 2)
        m -= box(min(sign * 49.9, sign * 49.5), -w / 2 + 1.5, zc - h / 2 + 1.5,
                 max(sign * 49.9, sign * 49.5), w / 2 - 1.5, zc + h / 2 - 1.5)
    return m


def roof():
    r = None
    for half, z0, z1 in ROOF:
        step = cbox(0, 0, half * 2, half * 2, z0, z1 + (0.01 if z1 < ROOF_Z1 else 0.0))
        r = step if r is None else r + step
    r -= cyl(0, 0, 176.9, ROOF_Z1 + 0.1, 6.2)               # LED pocket
    return r


def lantern_base():
    b = cbox(0, 0, 32, 32, ROOF_Z1, 191)
    b -= cyl(0, 0, ROOF_Z1 - 0.1, 191.1, 5.3)               # LED passes through
    return b


def lantern_lens():
    return cyl(0, 0, 191, 200.5, 8.2, 48) - cyl(0, 0, 190.9, 200.6, 6.2, 48)


def lantern_cage():
    body = cyl(0, 0, 191, 200.5, 9.5, 48) - cyl(0, 0, 190.9, 200.6, 8.3, 48)
    top = cyl(0, 0, 200.5, 202.5, 11.0, 48)
    cap = M.cylinder(4.5, 11.0, 3.0, 48).translate([0, 0, 202.5])
    fin = cyl(0, 0, 207, 208.6, 1.6, 16) + M.sphere(2.2, 20).translate([0, 0, 208.6])
    c = body + top + cap + fin
    slot = box(7.5, -1.3, 192.0, 12.5, 1.3, 200.0)
    for k in range(8):
        c -= slot.rotate([0, 0, k * 45])
    return c


def glazing(axis, sign, cu, width):
    if axis == 'x':
        y0, y1 = sorted([sign * 42.4, sign * 41.4])
        return box(cu - width / 2, y0, WIN_Z0 - 2, cu + width / 2, y1, WIN_Z1 + 2)
    x0, x1 = sorted([sign * 42.4, sign * 41.4])
    return box(x0, -width / 2, WIN_Z0 - 2, x1, width / 2, WIN_Z1 + 2)


def led():
    l = cyl(0, 0, 186.6, 196.5, 5.0, 32) + cyl(0, 0, 186.0, 187.0, 6.0, 32)
    return l


# ------------------------------------------------------------------ assembly

PARTS = {
    'base': base, 'corner_post': post, 'door_left': lambda: door(-1),
    'door_right': lambda: door(1), 'wall_left': lambda: side(-1),
    'wall_right': lambda: side(1), 'wall_back': back, 'sign_box': sign_box,
    'sign_plate': lambda: sign_plate('y', 1), 'roof': roof,
    'lantern_base': lantern_base, 'lantern_lens': lantern_lens,
    'lantern_cage': lantern_cage,
}


def instances():
    """(key, label, colour, opacity, group, explode vector, mesh)"""
    E = []
    E.append(('base', 'Base plinth', BLUE_DK, 1, 'Printed', (0, 0, 0), base()))
    p = post()
    for i, (sx, sy, k) in enumerate([(1, 1, 0), (-1, 1, 1), (-1, -1, 2), (1, -1, 3)]):
        E.append((f'post_{i}', 'Corner posts', BLUE_DK, 1, 'Printed',
                  (sx * 18, sy * 18, 6), p.rotate([0, 0, k * 90])))
    E.append(('door_left', 'Doors', BLUE, 1, 'Printed', (0, -42, 2), door(-1)))
    E.append(('door_right', 'Doors', BLUE, 1, 'Printed', (0, -42, 2), door(1)))
    E.append(('wall_left', 'Side walls', BLUE, 1, 'Printed', (-42, 0, 2), side(-1)))
    E.append(('wall_right', 'Side walls', BLUE, 1, 'Printed', (42, 0, 2), side(1)))
    E.append(('wall_back', 'Back wall', BLUE, 1, 'Printed', (0, 42, 2), back()))
    E.append(('sign_box', 'Sign box', BLUE_MD, 1, 'Printed', (0, 0, 50), sign_box()))
    for axis, sign, pv in [('y', -1, (0, -12, 50)), ('y', 1, (0, 12, 50)),
                           ('x', -1, (-12, 0, 50)), ('x', 1, (12, 0, 50))]:
        E.append((f'plate_{axis}{sign}', 'Sign plates', BLACK, 1, 'Printed', pv,
                  sign_plate(axis, sign)))
    E.append(('roof', 'Roof', BLUE, 1, 'Printed', (0, 0, 72), roof()))
    E.append(('lantern_base', 'Lantern base', BLUE_DK, 1, 'Printed', (0, 0, 84), lantern_base()))
    E.append(('lantern_lens', 'Lantern lens', LENS, 0.55, 'Printed', (0, 0, 94), lantern_lens()))
    E.append(('lantern_cage', 'Lantern cage', BLUE_DK, 1, 'Printed', (0, 0, 108), lantern_cage()))
    E.append(('glazing_dl', 'Window glazing', GLASS, 0.4, 'Hardware', (0, -32, 2),
              glazing('x', -1, -20, 31)))
    E.append(('glazing_dr', 'Window glazing', GLASS, 0.4, 'Hardware', (0, -32, 2),
              glazing('x', -1, 20, 31)))
    E.append(('glazing_l', 'Window glazing', GLASS, 0.4, 'Hardware', (-32, 0, 2),
              glazing('y', -1, 0, 46)))
    E.append(('glazing_r', 'Window glazing', GLASS, 0.4, 'Hardware', (32, 0, 2),
              glazing('y', 1, 0, 46)))
    E.append(('led', 'Lantern LED', LED, 1, 'Hardware', (0, 0, 94), led()))
    return E


def to_tm(m):
    me = m.to_mesh()
    return trimesh.Trimesh(vertices=me.vert_properties[:, :3], faces=me.tri_verts, process=False)


def lay_flat(m, axis, sign):
    """Rotate so the outward face points to +Z, then sit on the bed."""
    m = m.rotate([90 * sign, 0, 0]) if axis == 'y' else m.rotate([0, -90 * sign, 0])
    return m.translate([0, 0, -m.bounding_box()[2]])


def printed(name, m):
    if name == 'base':
        pass
    elif name == 'corner_post':
        m = m.rotate([0, 90, 0])
    elif name in ('door_left', 'door_right', 'wall_left', 'wall_right', 'wall_back'):
        # lay the panel on its inner face: axis is the wall's normal
        if name in ('door_left', 'door_right'):
            axis, sign = 'y', -1
        elif name == 'wall_back':
            axis, sign = 'y', 1
        elif name == 'wall_left':
            axis, sign = 'x', -1
        else:
            axis, sign = 'x', 1
        m = lay_flat(m, axis, sign)
    elif name == 'sign_box':
        m = m.rotate([180, 0, 0])
    elif name == 'sign_plate':
        m = lay_flat(m, 'y', 1)
    return m.translate([0, 0, -m.bounding_box()[2]])


TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>TARDIS: printable parts</title>
<style>
:root{
  --bg:#0e1016; --panel:#161922; --panel-2:#1d212c; --border:#272c38;
  --text:#e7e9ef; --muted:#969db0; --accent:#3ecf8e; --blue:#7cc4ff;
  --warn:#ffc457; --danger:#ff7b7b;
  --radius:12px; --measure:780px;
}
*{box-sizing:border-box}
html,body{margin:0;background:var(--bg);color:var(--text);
  font:16px/1.65 ui-sans-serif,system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;
  -webkit-font-smoothing:antialiased}
body{padding:0 20px 72px}
.wrap{max-width:var(--measure);margin:0 auto}
.hero{position:relative;padding:60px 0 26px;
  background:radial-gradient(58% 240px at 50% -40px, rgba(124,196,255,.08), transparent 72%)}
.kicker{display:inline-flex;align-items:center;gap:8px;padding:5px 12px;border:1px solid var(--border);
  border-radius:999px;color:var(--muted);font-size:12px;font-weight:700;letter-spacing:.12em;text-transform:uppercase}
.kicker .dot{width:6px;height:6px;border-radius:50%;background:var(--accent)}
h1{font-size:clamp(38px,7vw,60px);line-height:1.0;letter-spacing:-1.8px;font-weight:800;margin:24px 0 16px}
h1 .ac{color:var(--accent)}
.lede{font-size:17px;line-height:1.65;color:var(--muted);max-width:64ch;margin:0}
code{font:13px/1.5 ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;color:var(--blue);
  background:var(--panel-2);border:1px solid var(--border);padding:1px 5px;border-radius:6px}
.pills{display:flex;flex-wrap:wrap;gap:8px;margin:26px 0 6px}
.pill{border:1px solid var(--border);border-radius:999px;padding:4px 11px;font-size:12px;font-weight:600;
  color:var(--muted);background:var(--panel)}
section{padding-top:52px}
.sec-label{font-size:12px;font-weight:700;letter-spacing:.14em;text-transform:uppercase;color:var(--muted);margin-bottom:10px}
h2{font-size:27px;letter-spacing:-.7px;font-weight:750;margin:0 0 10px}
p.body{color:var(--muted);font-size:15px;max-width:68ch;margin:0 0 20px}
.viewer{position:relative;border:1px solid var(--border);border-radius:16px;background:var(--panel);
  overflow:hidden;height:min(56vh,520px);min-height:340px}
#c{width:100%;height:100%;display:block;touch-action:none;cursor:grab;outline:none}
.hint{position:absolute;left:14px;bottom:12px;font-size:12px;color:var(--muted);
  border:1px solid var(--border);background:#0e1016cc;padding:4px 9px;border-radius:999px;pointer-events:none}
.err{position:absolute;inset:0;display:flex;align-items:center;justify-content:center;padding:24px;
  text-align:center;color:var(--muted);font-size:14px}
.controls{display:flex;flex-wrap:wrap;align-items:center;gap:12px 18px;margin:14px 0 4px}
.range{display:flex;align-items:center;gap:10px;font-size:14px;color:var(--muted)}
.range output{font:12px/1 ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;color:var(--text);min-width:34px}
input[type=range]{width:min(230px,46vw);accent-color:var(--accent);margin:0}
.presets{display:flex;gap:8px;flex-wrap:wrap;margin-left:auto}
button{font:inherit;font-size:13px;font-weight:500;padding:7px 12px;border:1px solid var(--border);
  background:var(--panel);color:var(--text);border-radius:9px;cursor:pointer;
  transition:border-color .15s,color .15s,background .15s}
button:hover{border-color:#3a4152;background:var(--panel-2)}
button.on{border-color:var(--accent);color:var(--accent)}
.parts-title{font-size:12px;font-weight:700;letter-spacing:.14em;text-transform:uppercase;color:var(--muted);margin:28px 0 10px}
.parts{display:grid;grid-template-columns:repeat(auto-fill,minmax(168px,1fr));gap:6px 16px}
.parts label{display:flex;align-items:center;gap:8px;font-size:14px;min-height:26px;cursor:pointer}
.sw{width:11px;height:11px;border-radius:3px;border:1px solid var(--border);flex:0 0 auto}
input[type=checkbox]{accent-color:var(--accent);margin:0;flex:0 0 auto}
.steps{margin:22px 0 0}
.step{display:flex;gap:16px;margin:26px 0}
.step .num{flex:0 0 34px;height:34px;border-radius:50%;background:var(--accent);color:#06231a;
  display:flex;align-items:center;justify-content:center;font-weight:800;font-size:14px}
.step h3{margin:1px 0 6px;font-size:16px;letter-spacing:-.2px;font-weight:650}
.step p{margin:0;color:var(--muted);font-size:15px;max-width:66ch}
.note,.warn{border-radius:12px;padding:16px 18px;margin:20px 0;font-size:15px;line-height:1.62;color:var(--muted)}
.note{background:#131c26;border:1px solid #24405a}
.note strong{color:var(--blue)}
.warn{background:#241d0f;border:1px solid #4a3a1a}
.warn strong{color:var(--warn)}
.notes{margin:8px 0 22px;padding:0;list-style:none}
.notes li{position:relative;padding:0 0 0 20px;margin:0 0 12px;color:var(--muted);font-size:15px}
.notes li:before{content:"";position:absolute;left:0;top:9px;width:7px;height:7px;border-radius:50%;background:var(--accent)}
.notes strong{color:var(--text);font-weight:600}
.code{position:relative;background:var(--panel);border:1px solid var(--border);border-radius:12px;margin:18px 0;overflow:hidden}
.code pre{margin:0;padding:16px 96px 16px 18px;overflow:auto;
  font:13px/1.7 ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;color:var(--text)}
.code code{background:none;border:0;padding:0;font:inherit;color:inherit}
.copy{position:absolute;top:10px;right:10px;font-size:12px;padding:4px 9px;border-radius:8px;background:var(--panel-2)}
.foot{margin-top:56px;padding-top:18px;border-top:1px solid var(--border);display:flex;
  justify-content:space-between;gap:10px;flex-wrap:wrap;color:var(--muted);font-size:13px}
@media (max-width:640px){
  body{padding:0 16px 56px}
  .hero{padding-top:40px}
  .presets{margin-left:0}
  .viewer{min-height:300px;height:48vh}
}
</style>
</head>
<body>
<div class="wrap">
  <header class="hero">
    <div class="kicker"><span class="dot"></span>Printable kit · police box</div>
    <h1><span class="ac">TARDIS</span><br>printable parts</h1>
    <p class="lede">A glue-up display model of the blue police box, built from <code>tardis.jpeg</code>.
      @@NPRINT@@ printed pieces in @@NSHAPES@@ shapes — plinth, four corner posts, doors and walls,
      sign box, stepped roof and lantern — plus @@NHW@@ hardware ghosts.</p>
    <div class="pills">@@PILLS@@</div>
  </header>

  <section>
    <div class="sec-label">01 · Assembly viewer</div>
    <h2>Explode the build</h2>
    <p class="body">Drag to orbit, scroll to zoom. The explode slider moves each part along its own
      vector so the rebates, glazing and lantern stack are visible. The tick boxes hide printed parts
      and reference hardware.</p>
    <div class="viewer" id="v">
      <canvas id="c" aria-label="Interactive 3D assembly of the TARDIS printable parts"></canvas>
      <div class="hint">Drag to orbit · Scroll to zoom</div>
    </div>
    <div class="controls">
      <label class="range">Explode
        <input id="ex" type="range" min="0" max="1" step="0.01" value="0">
        <output id="exv">0%</output>
      </label>
      <div class="presets">
        <button type="button" data-v="0.62,1.08">3/4</button>
        <button type="button" data-v="0,0.12">Top</button>
        <button type="button" data-v="0,1.45">Front</button>
        <button type="button" data-v="1.5708,1.45">Side</button>
        <button type="button" id="au">Auto-rotate</button>
      </div>
    </div>
    <div id="parts"></div>
  </section>

  <section>
    <div class="sec-label">02 · How it goes together</div>
    <h2>From the plinth up</h2>
    <div class="steps">
      <div class="step"><div class="num">1</div><div>
        <h3>Plinth, posts, walls</h3>
        <p>The 102 mm top step carries a 1.5 mm deep locating recess. The four posts and the wall
          bottoms drop into it; the 1 mm door gap is the only break in the front face.</p></div></div>
      <div class="step"><div class="num">2</div><div>
        <h3>Rebates hold the box square</h3>
        <p>Each post has two 1.5 × 4.2 mm rebates. The 4 mm wall ends slide in 1.5 mm with 0.1 mm
          either side. Dry-fit all four panels before glue; the sign box squares the top.</p></div></div>
      <div class="step"><div class="num">3</div><div>
        <h3>Sign box, roof and lantern</h3>
        <p>The sign box caps the body at 152 mm, the stepped roof sits on it, then the lantern base,
          clear lens and slotted cage. The LED drops through the roof pocket into the lens.</p></div></div>
    </div>
    <div class="note"><strong>Glazing.</strong> The window glazing is 1 mm clear acrylic or PET,
      cut to 31 × 30 mm for the doors and 46 × 30 mm for the sides. It sits 0.1 mm inside the wall's
      inner face, behind the 1.8 mm mullions.</div>
    <div class="warn"><strong>Sign plates.</strong> The four black plates are blank by design:
      83.8 × 8.6 mm inserts with a 0.4 mm recess for a printed “POLICE PUBLIC CALL BOX” decal.
      At this scale a decal or paint reads better than modelled lettering.</div>
  </section>

  <section>
    <div class="sec-label">03 · Print notes</div>
    <h2>Printing and finishing</h2>
    <p class="body">Every printed piece is a separate solid with 0.1 mm clearances; nothing is
      pre-supported. Suggested 0.2 mm layers, three perimeters, 10–15% infill.</p>
    <ul class="notes">
      <li><strong>Walls and doors</strong> print inner-face down, so the panel recesses and window
        mullions face up. The posts lie on one face; the sign box prints top-down; the lantern cage
        stands on its open end.</li>
      <li><strong>The roof</strong> is the heaviest solid at @@ROOFVOL@@ cm³. It prints as modelled:
        the steps need no supports, and the only bridge is the 12 mm LED pocket.</li>
      <li><strong>The lens</strong> prints best in clear or natural PLA at 0.12 mm layers; eight cage
        slots reveal it from every direction.</li>
    </ul>
    <div class="code">
      <pre><code>pip install manifold3d trimesh numpy
python3 tardis_parts.py</code></pre>
      <button class="copy" type="button">Copy</button>
    </div>
    <p class="body">The script rebuilds <code>stl_asm/</code>, <code>stl_print/</code> and this page:
      manifold3d booleans, trimesh export, three.js r128 inlined. The kit is @@VOL@@ cm³ of solid
      geometry before infill.</p>
  </section>

  <footer class="foot">
    <span>TARDIS printable parts · units mm</span>
    <span>@@NPRINT@@ printed pieces · @@TRIS@@ triangles</span>
  </footer>
</div>
@@THREESCRIPT@@
<script>
(function(){
  document.querySelectorAll('.copy').forEach(function(b){
    b.addEventListener('click', async function(){
      var code = b.closest('.code').querySelector('code').textContent;
      try { await navigator.clipboard.writeText(code); b.textContent = 'Copied'; }
      catch (e) { b.textContent = 'Press Ctrl+C'; }
      setTimeout(function(){ b.textContent = 'Copy'; }, 1600);
    });
  });

  const D = @@DATA@@;
  const T = THREE;
  const cv = document.getElementById('c');
  const au = document.getElementById('au');
  let R;
  try { R = new T.WebGLRenderer({ canvas: cv, antialias: true, alpha: true }); }
  catch (err) {
    document.getElementById('v').insertAdjacentHTML('beforeend',
      '<p class="err">This browser could not start WebGL, so the 3D view is unavailable. ' +
      'The part list and dimensions still apply.</p>');
    return;
  }
  R.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  R.outputEncoding = T.sRGBEncoding;
  R.shadowMap.enabled = true;
  R.shadowMap.type = T.PCFSoftShadowMap;
  R.toneMapping = T.ACESFilmicToneMapping;
  R.toneMappingExposure = 1.06;

  const S = new T.Scene();
  const cam = new T.PerspectiveCamera(30, 1, 5, 6000);
  S.add(new T.HemisphereLight(0xdbe7ff, 0x141a26, 0.7));
  const key = new T.DirectionalLight(0xfff3e0, 1.32); key.position.set(220, 360, 260); S.add(key);
  key.castShadow = true;
  key.shadow.mapSize.set(2048, 2048);
  key.shadow.camera.left = -230; key.shadow.camera.right = 230;
  key.shadow.camera.top = 300; key.shadow.camera.bottom = -300;
  key.shadow.camera.near = 50; key.shadow.camera.far = 1200;
  key.shadow.bias = -0.0004; key.shadow.normalBias = 0.35;
  const fill = new T.DirectionalLight(0x9dc0ff, 0.6); fill.position.set(-280, 120, -220); S.add(fill);
  const rim = new T.DirectionalLight(0x9fd8ff, 0.45); rim.position.set(0, 80, -340); S.add(rim);
  const front = new T.DirectionalLight(0xbcd4ff, 0.35); front.position.set(0, 140, 420); S.add(front);
  const G = new T.Group(); G.rotation.x = -Math.PI / 2; G.position.y = -105; S.add(G);

  function stl(b64){
    const s = atob(b64), u = new Uint8Array(s.length);
    for (let i = 0; i < s.length; i++) u[i] = s.charCodeAt(i);
    const dv = new DataView(u.buffer), n = dv.getUint32(80, true), p = new Float32Array(n * 9);
    let o = 84;
    for (let i = 0; i < n; i++) {
      o += 12;
      for (let k = 0; k < 9; k++) { p[i * 9 + k] = dv.getFloat32(o, true); o += 4; }
      o += 2;
    }
    const g = new T.BufferGeometry();
    g.setAttribute('position', new T.BufferAttribute(p, 3));
    g.computeVertexNormals();
    return g;
  }

  function material(d){
    const m = new T.MeshStandardMaterial({
      color: new T.Color(d.c).convertSRGBToLinear(),
      roughness: d.o < 1 ? 0.22 : 0.48,
      metalness: 0.06,
      transparent: d.o < 1,
      opacity: d.o,
      depthWrite: d.o >= 1,
      side: T.DoubleSide
    });
    if (d.n === 'lantern_lens') {
      m.emissive = new T.Color(0xffb45c).convertSRGBToLinear();
      m.emissiveIntensity = 0.22;
    }
    if (d.n === 'led') {
      m.emissive = new T.Color(0xffc26a).convertSRGBToLinear();
      m.emissiveIntensity = 1.6;
    }
    return m;
  }

  const M = [];
  D.forEach(function(d){
    const m = new T.Mesh(stl(d.b), material(d));
    m.castShadow = d.o >= 1;
    m.receiveShadow = true;
    m.position.set(d.p[0], d.p[1], d.p[2]);
    G.add(m);
    M.push([m, d]);
    if (d.n === 'led') {
      const pl = new T.PointLight(0xffc27a, 0.7, 90, 2);
      pl.position.set(0, 0, 192.5);
      m.add(pl);
    }
  });

  const parts = document.getElementById('parts');
  ['Printed', 'Hardware'].forEach(function(g){
    const h = document.createElement('h3');
    h.className = 'parts-title';
    h.textContent = g === 'Printed' ? 'Printed parts' : 'Reference hardware (not printed)';
    parts.appendChild(h);
    const grid = document.createElement('div');
    grid.className = 'parts';
    const seen = new Set();
    D.forEach(function(d){
      if (d.g !== g || seen.has(d.l)) return;
      seen.add(d.l);
      const meshes = M.filter(function(x){ return x[1].l === d.l; }).map(function(x){ return x[0]; });
      const lab = document.createElement('label');
      const cb = document.createElement('input');
      cb.type = 'checkbox'; cb.checked = true;
      cb.addEventListener('change', function(){ meshes.forEach(function(m){ m.visible = cb.checked; }); });
      const sw = document.createElement('span');
      sw.className = 'sw';
      sw.style.background = '#' + d.c.toString(16).padStart(6, '0');
      lab.append(cb, sw, document.createTextNode(d.l));
      grid.appendChild(lab);
    });
    parts.appendChild(grid);
  });

  const ex = document.getElementById('ex'), exv = document.getElementById('exv');
  ex.addEventListener('input', function(){ exv.textContent = Math.round(ex.value * 100) + '%'; });

  let th = 0.62, ph = 1.08, tth = th, tph = ph, auto = false, drag = null, zoom = 1, pw = 0, pH = 0;

  au.addEventListener('click', function(){
    auto = !auto;
    au.classList.toggle('on', auto);
  });

  document.querySelectorAll('[data-v]').forEach(function(b){
    b.addEventListener('click', function(){
      const v = b.dataset.v.split(',').map(Number);
      auto = false; au.classList.remove('on');
      tth += ((v[0] - tth + Math.PI) % (2 * Math.PI) + 2 * Math.PI) % (2 * Math.PI) - Math.PI;
      tph = v[1];
    });
  });

  cv.addEventListener('pointerdown', function(e){
    drag = [e.clientX, e.clientY];
    auto = false; au.classList.remove('on');
    cv.setPointerCapture(e.pointerId);
    cv.style.cursor = 'grabbing';
  });
  cv.addEventListener('pointermove', function(e){
    if (!drag) return;
    tth -= (e.clientX - drag[0]) * 0.008;
    tph = Math.min(1.72, Math.max(0.12, tph - (e.clientY - drag[1]) * 0.006));
    drag = [e.clientX, e.clientY];
  });
  function endDrag(){ drag = null; cv.style.cursor = 'grab'; }
  cv.addEventListener('pointerup', endDrag);
  cv.addEventListener('pointercancel', endDrag);
  cv.addEventListener('wheel', function(e){
    e.preventDefault();
    zoom = Math.min(1.8, Math.max(0.6, zoom * (1 + e.deltaY * 0.0012)));
  }, { passive: false });
  cv.addEventListener('dblclick', function(){ tth = 0.62; tph = 1.08; zoom = 1; });

  function frame(){
    requestAnimationFrame(frame);
    const w = cv.clientWidth, h = cv.clientHeight;
    if (!w || !h) return;
    if (w !== pw || h !== pH) {
      R.setSize(w, h, false);
      cam.aspect = w / h;
      cam.updateProjectionMatrix();
      pw = w; pH = h;
    }
    const k = +ex.value;
    for (let i = 0; i < M.length; i++) {
      const p = M[i][1].p;
      M[i][0].position.set(p[0] * k, p[1] * k, p[2] * k);
    }
    if (auto) tth += 0.0035;
    th += (tth - th) * 0.1;
    ph += (tph - ph) * 0.1;
    const rad = (500 + 195 * k) * zoom;
    const ty = 55 * k;
    cam.position.set(rad * Math.sin(ph) * Math.sin(th), ty + rad * Math.cos(ph), rad * Math.sin(ph) * Math.cos(th));
    cam.lookAt(0, ty, 0);
    R.render(S, cam);
  }
  frame();
})();
</script>
</body>
</html>
"""


def html(E, H, vol):
    data = []
    for key, label, color, opacity, group, p, mesh in E:
        buf = io.BytesIO()
        to_tm(mesh).export(buf, file_type='stl')
        data.append({
            'n': key, 'l': label, 'c': color, 'o': opacity, 'g': group,
            'p': list(p), 'b': base64.b64encode(buf.getvalue()).decode('ascii'),
        })
    three_path = os.path.join(HERE, 'three.min.js')
    if os.path.exists(three_path):
        with open(three_path, encoding='utf-8') as fh:
            three = '<script>\n' + fh.read() + '\n</script>'
    else:
        three = ('<script src="https://cdnjs.cloudflare.com/ajax/libs/three.js/r128/'
                 'three.min.js"></script>')

    printed = [v for v in E if v[4] == 'Printed']
    nprint, nshapes, nhw = len(printed), len(PARTS), len(E) - len(printed)
    tris = sum(v[-1].num_tri() for v in E)
    roofvol = PARTS['roof']().volume() / 1000
    pills = ''.join('<span class="pill">%s</span>' % s for s in [
        '%.0f mm tall' % H, '%.0f × %.0f mm' % (PLINTH1, PLINTH1),
        '%d printed pieces' % nprint, '≈1:%.1f scale' % (3050.0 / H),
    ])

    page = TEMPLATE
    page = page.replace('@@NPRINT@@', str(nprint))
    page = page.replace('@@NSHAPES@@', str(nshapes))
    page = page.replace('@@NHW@@', str(nhw))
    page = page.replace('@@PILLS@@', pills)
    page = page.replace('@@TRIS@@', '{:,}'.format(tris))
    page = page.replace('@@ROOFVOL@@', '%.0f' % roofvol)
    page = page.replace('@@VOL@@', '%.0f' % vol)
    page = page.replace('@@DATA@@', json.dumps(data, separators=(',', ':')))
    page = page.replace('@@THREESCRIPT@@', three)

    path = os.path.join(HERE, 'tardis_parts.html')
    with open(path, 'w', encoding='utf-8') as fh:
        fh.write(page)
    print(f'wrote {path} ({os.path.getsize(path) / 1024:.0f} KB)')


if __name__ == '__main__':
    H = max(v[-1].bounding_box()[5] for v in instances())
    print(f'TARDIS  height {H:.1f} mm  footprint {PLINTH1:.0f} x {PLINTH1:.0f} mm')

    os.makedirs(os.path.join(HERE, 'stl_asm'), exist_ok=True)
    os.makedirs(os.path.join(HERE, 'stl_print'), exist_ok=True)
    built = {n: f() for n, f in PARTS.items()}
    for n, m in built.items():
        to_tm(m).export(os.path.join(HERE, 'stl_asm', f'{n}.stl'))
        to_tm(printed(n, m)).export(os.path.join(HERE, 'stl_print', f'{n}.stl'))
        bb = m.bounding_box()
        print(f'{n:14s} tris {m.num_tri():6d} vol {m.volume() / 1000:7.2f} cm3  '
              f'bbox {bb[3] - bb[0]:.0f} x {bb[4] - bb[1]:.0f} x {bb[5] - bb[2]:.0f}')
    for i, v in enumerate(instances()):
        if v[4] == 'Hardware':
            to_tm(v[-1]).export(os.path.join(HERE, 'stl_asm', f'hw_{v[0]}.stl'))

    E = instances()
    print('--- clearance check: part vs part / hardware (overlap volume mm3) ---')
    bad = 0
    for a, b in itertools.combinations(E, 2):
        v = (a[-1] ^ b[-1]).volume()
        if v > 0.5:
            bad += 1
            print(f'  {a[0]} x {b[0]}: {v:.1f}')
    print('  none' if not bad else f'  {bad} overlaps')

    vol = sum(v[-1].volume() for v in E if v[4] == 'Printed') / 1000
    print(f'printed volume {vol:.1f} cm3 (solid)')
    print(f'triangles {sum(v[-1].num_tri() for v in E)}')

    html(E, H, vol)
