#!/usr/bin/env python3
"""Orange Wedge handheld - parametric printable parts (manifold3d + trimesh).
Axes: X = width, Y = depth (0 = player edge, 150 = back), Z = up. Units: mm.
Run:  pip install manifold3d trimesh numpy  &&  python wedge.py
"""
import numpy as np, trimesh, os, functools, itertools
from manifold3d import Manifold as M, CrossSection as CS, JoinType as JT

# ------------------------------------------------------------------ parameters
GAP = 15.0                       # TFT glass face -> lens underside. >=15. Raise for stronger magnification
wall, fl, ceilT, fpT, fpRec, tol = 2.8, 2.4, 2.4, 1.6, 0.8, 0.25
tftPCB = (35.0, 56.0, 1.6)       # ST7735 1.8" module PCB (active area 29 x 36)
tftT, tftZ0 = 4.5, 10.2          # module thickness (PCB bottom -> glass top), PCB bottom height
espW, espL = 28.0, 50.0          # ESP32-S3-N16R8 board
lensW, lensD, lensT = 85.6, 54.0, 0.5   # credit-card Fresnel
buzD, buzH = 12.0, 9.0           # 12 mm passive buzzer (assumed 9 mm tall; reduce if it is a thin disc)
lipo = (34.0, 50.0, 6.5)         # LiPo cell, 603450-ish
swL, swW, swH = 12.8, 5.8, 6.5   # micro switch body (D2F style)
B = 12.0                         # split height between bottom and top shell
SEG = 32
LIPY = 111.0                     # battery centre y (clear of rear screw post)

tftFace = tftZ0 + tftT
lensBot = tftFace + GAP
lensZ = lensBot + lensT          # underside of top-shell ceiling
ZT = lensZ + ceilT               # top of orange top shell
ZF = ZT - fpRec + fpT            # top of faceplate
WIN = (0.0, 99.0)                # lens / screen centre (x, y)
BOSS = [(-50, 141), (50, 141), (-70, 28), (70, 28), (0, 12)]
FIRE, START = (-26.0, 38.0), (-26.0, 19.0)
STK = (34.0, 30.0); PZ = 14.0    # stick axis position and pivot height
SWP = lensZ - 1.6 - 5.0          # micro-switch plunger top (cap stem length 5)

# ------------------------------------------------------------------ helpers
U = lambda *a: functools.reduce(lambda x, y: x + y, a)
def box(x0, y0, z0, x1, y1, z1): return M.cube([x1-x0, y1-y0, z1-z0]).translate([x0, y0, z0])
def cbox(cx, cy, w, d, z0, z1): return box(cx-w/2, cy-d/2, z0, cx+w/2, cy+d/2, z1)
def cyl(x, y, z0, z1, r, seg=SEG): return M.cylinder(z1-z0, r, r, seg).translate([x, y, z0])
def cyly(x, y0, y1, z, r, seg=24): return M.cylinder(y1-y0, r, r, seg).rotate([-90, 0, 0]).translate([x, y0, z])
def rrect(cx, cy, w, d, r): return CS.square([w-2*r, d-2*r], True).offset(r, JT.Round, 2, 24).translate([cx, cy])
def ext(cs, z0, z1): return M.extrude(cs, z1-z0).translate([0, 0, z0])
def rext(cx, cy, w, d, r, z0, z1): return ext(rrect(cx, cy, w, d, r), z0, z1)

P = np.array([[-60, 150], [60, 150], [60, 72], [78, 52], [78, 0], [-78, 0], [-78, 52], [-60, 72]], float)[::-1].copy()
OUT = CS([P]).offset(6, JT.Miter, 4, 24).offset(-6, JT.Round, 2, 24).offset(-4, JT.Miter, 4, 24).offset(4, JT.Round, 2, 24)
def inset(d): return OUT.offset(-d, JT.Miter, 4, 24)

def rbody(cs, z0, z1, rf=3.0, n=5, top=True):
    parts = []
    if top:
        parts.append(ext(cs, z0, z1-rf))
        for k in range(n):
            ins = rf*(1-np.cos((k+.5)/n*np.pi/2))
            parts.append(ext(cs.offset(-ins, JT.Miter, 4, 24), z1-rf+k*rf/n, z1-rf+(k+1)*rf/n+.01))
    else:
        parts.append(ext(cs, z0+rf, z1))
        for k in range(n):
            ins = rf*(1-np.cos((k+.5)/n*np.pi/2))
            parts.append(ext(cs.offset(-ins, JT.Miter, 4, 24), z0+rf-(k+1)*rf/n-.01, z0+rf-k*rf/n))
    return U(*parts)

LIP0, LIP1, LH = 0.9, 1.8, 1.6
def ring(a, b): return inset(a) - inset(b)

# ------------------------------------------------------------------ bottom shell
def bottom():
    b = rbody(OUT, 0, B, 3, 5, top=False) - ext(inset(wall), fl, B+1)
    b += ext(ring(LIP0, LIP1), B, B+LH)                                   # tongue
    for x, y in BOSS:
        b += cyl(x, y, fl-.01, B, 4.2)                                    # screw posts
    for x, y in BOSS:
        b -= cyl(x, y, -1, B+1, 1.75) + cyl(x, y, -1, 1.6, 3.3)           # M3 clearance + head recess
    for x, y in [(-68, 11), (68, 11), (-30, 141), (30, 141)]:
        b -= cyl(x, y, -1, 1.0, 4.2)                                      # rubber foot pockets
    b -= box(-5.2, 146, 4.6, 5.2, 152, 9.0)                               # USB-C
    b -= box(-34.6, 146, 4.5, -25.4, 152, 9.5)                            # power slide switch
    # ESP32 board (hooks), centre (0,121), USB end to the back
    for sx in (-1, 1):
        for yy in (100, 142):
            wallx = sorted([sx*(espW/2+.3), sx*(espW/2+2.5)])
            b += box(wallx[0], yy-3, fl-.01, wallx[1], yy+3, 6.6)
            ledge = sorted([sx*(espW/2-1.1), sx*(espW/2+.3)])
            b += box(ledge[0], yy-3, fl-.01, ledge[1], yy+3, 3.6)
            hook = sorted([sx*(espW/2-.8), sx*(espW/2+.3)])
            b += box(hook[0], yy-3, 5.4, hook[1], yy+3, 6.6)
    # TFT module corner posts + end stops, centre WIN
    wx, wy = tftPCB[0]/2, tftPCB[1]/2
    for sx in (-1, 1):
        for sy in (-1, 1):
            o = sorted([sx*(wx+.2), sx*(wx+3.2)]); l = sorted([sx*(wx-1.0), sx*(wx+.2)])
            b += box(o[0], WIN[1]+sy*22-4, fl-.01, o[1], WIN[1]+sy*22+4, tftZ0+tftPCB[2]+.2)
            b += box(l[0], WIN[1]+sy*22-4, fl-.01, l[1], WIN[1]+sy*22+4, tftZ0)
        for sy in (-1, 1):
            e = sorted([WIN[1]+sy*(wy+.2), WIN[1]+sy*(wy+2.2)])
            xs_ = sorted([sx*14.6, sx*17.4]); b += box(xs_[0], e[0], fl-.01, xs_[1], e[1], tftZ0+tftPCB[2]+.2)
    # LiPo cradle (x centre 39.5, y centre 121)
    bw, bd = lipo[0]+.6, lipo[1]+.6
    for sx in (-1, 1):
        for sy in (-1, 1):
            b += cbox(39.5+sx*(bw/2+1.5), LIPY+sy*(bd/2-4), 3, 8, fl-.01, fl+4.5)
    # push-button switch pedestals (vertical micro switches)
    for cx, cy in (FIRE, START):
        top = SWP-0.8
        b += cbox(cx, cy, 18, 9.8, fl-.01, top)
        b -= cbox(cx, cy, swL+.3, swW+.3, top-swH, top+1)
    # stick cradle: two pivot posts (pin along Y) + two side switch blocks (plungers toward the lever cam)
    x0, y0 = STK
    for s in (-1, 1):
        y = sorted([y0+s*4.4, y0+s*7.4])
        b += box(x0-4, y[0], fl-.01, x0+4, y[1], PZ+4.5)
    b -= cyly(x0, y0-9, y0+9, PZ, 1.1)
    for s in (-1, 1):
        xs = sorted([x0+s*6, x0+s*15.5]); xp = sorted([x0+s*5.9, x0+s*12.7])
        b += box(xs[0], y0-8, fl-.01, xs[1], y0+8, 13.0)
        b -= box(xp[0], y0-swL/2-.2, PZ-9.4, xp[1], y0+swL/2+.2, 14.0)
    return b

# ------------------------------------------------------------------ top shell
def top():
    t = rbody(OUT, B, ZT, 3, 5, top=True) - ext(inset(wall), B-.01, ZT-ceilT)
    t -= ext(ring(LIP0-tol, LIP1+tol), B-.01, B+LH+.3)                    # groove
    ribs = {(-50, 141): (-50, 147.5), (50, 141): (50, 147.5), (-70, 28): (-75.5, 28), (70, 28): (75.5, 28), (0, 12): (0, 2.5)}
    for (x, y) in BOSS:
        t += cyl(x, y, B, lensZ+.01, 4.2)
        rx, ry = ribs[(x, y)]
        t += box(min(x, rx)-1.5 if x == rx else min(x, rx), min(y, ry)-1.5 if y == ry else min(y, ry),
                 B, max(x, rx)+1.5 if x == rx else max(x, rx), max(y, ry)+1.5 if y == ry else max(y, ry), lensZ+.01)
    for (x, y) in BOSS:
        t -= cyl(x, y, B-.1, B+6, 2.1)                                    # M3 heat-set insert
    for sx in (-1, 1):
        for sy in (-1, 1):
            t += cyl(sx*51.5, WIN[1]+sy*31, lensZ-6, lensZ+.01, 2.0)      # tube locating lugs
    z0 = lensZ-buzH-1.8
    cup = cyl(0, 139, z0, lensZ+.01, 8.2) - cyl(0, 139, z0+1.0, lensZ+1, buzD/2+.2) - cyl(0, 139, z0-.1, z0+1.1, 4.5)
    t += cup
    t -= cbox(WIN[0], WIN[1], 88, 58, lensZ-1, ZT+1)                      # lens window
    t -= rext(0, 76, 100.4, 136.4, 7, ZT-fpRec, ZT+1)                     # faceplate pocket
    t -= rext(*FIRE, 34.6, 20.6, 7.3, lensZ-1, ZT+1) + rext(*START, 34.6, 15.6, 6, lensZ-1, ZT+1)
    t -= rext(*STK, 12.8, 6.4, 3.2, lensZ-1, ZT+1)
    for i in range(5): t -= cbox(-8+4*i, 139, 1.8, 5, lensZ-1, ZT+1)      # speaker slots
    for sx in (-1, 1): t -= cbox(sx*69, 32, 14.4, 38.4, ZT-1.2, ZT+1)     # grip pockets
    return t

# ------------------------------------------------------------------ faceplate, lens parts
def faceplate():
    f = rext(0, 76, 100, 136, 7, ZT-fpRec, ZF)
    f -= cbox(WIN[0], WIN[1], 82, 50, 0, ZF+1)
    f -= rext(*FIRE, 34.6, 20.6, 7.3, 0, ZF+1) + rext(*START, 34.6, 15.6, 6, 0, ZF+1)
    f -= rext(*STK, 12.8, 6.4, 3.2, 0, ZF+1)
    for i in range(5): f -= cbox(-8+4*i, 139, 1.8, 5, 0, ZF+1)
    f -= cbox(0, 60, 84, 12, ZF-.6, ZF+1)                                 # label recess
    return f

def retainer():
    r = rext(WIN[0], WIN[1], 87.6, 57.6, 3, lensZ, ZT-fpRec)
    return r - cbox(WIN[0], WIN[1], 83, 50.6, 0, ZT)

def tube():
    z0, z1 = tftFace+0.3, lensZ
    cx, cy = WIN
    slab = lambda w, d, a, b_: cbox(cx, cy, w, d, a, b_)
    outer = M.batch_hull([slab(36, 44, z0, z0+.01), slab(87, 56, z1-2, z1-1.99)])
    inner = M.batch_hull([slab(30.6, 38, z0-.01, z0), slab(84, 52, z1-.5, z1+.01)])
    t = outer + rext(cx, cy, 96, 62, 5, z1-2, z1)
    return t - inner - cbox(cx, cy, 86.2, 54.8, z1-.5, z1+.01)

def cap(c, w, d, r):
    s = rext(c[0], c[1], w, d, r, lensZ-1.6, ZF+5.5) + rext(c[0], c[1], w+6, d-4, 3, lensZ-1.6, lensZ)
    return s + cyl(c[0], c[1], SWP, lensZ-1.6+.01, 3.0)

def lever():
    x0, y0 = STK
    knobSeat = ZT+2.4
    Ls = knobSeat+7-PZ
    l = cyly(x0, y0-4, y0+4, PZ, 4.0) + cyl(x0, y0, PZ, PZ+Ls, 2.5) + cbox(x0, y0, 10, 6, PZ-9, PZ-2)
    return l - cyly(x0, y0-6, y0+6, PZ, 1.1)

def knob():
    x0, y0 = STK; z0 = ZT+2.4
    dome = M.sphere(6, 40).translate([x0, y0, z0+4.6]) ^ cbox(x0, y0, 30, 30, z0, z0+20)
    k = cyl(x0, y0, z0, z0+1.6, 9) + dome
    return k - cyl(x0, y0, z0-.1, z0+8.5, 2.55)

def grip(sx):
    g = cbox(sx*69, 32, 14, 38, ZT-1.2, ZT)
    return g + U(*[cbox(sx*69, 32-15+i*5, 14, 2.4, ZT, ZT+1.2) for i in range(7)])

# ------------------------------------------------------------------ reference hardware (viewer / clearance only)
def hw():
    cx, cy = WIN
    d = {}
    d['TFT module'] = cbox(cx, cy, tftPCB[0], tftPCB[1], tftZ0, tftFace)
    d['ESP32-S3'] = cbox(0, 121, espW, espL, 3.6, 5.2) + cbox(0, 121, 24, 34, 5.2, 8.7)
    d['Fresnel lens'] = cbox(cx, cy, lensW, lensD, lensBot, lensZ)
    d['LiPo'] = cbox(39.5, LIPY, lipo[0], lipo[1], fl, fl+lipo[2])
    d['Buzzer'] = cyl(0, 139, lensZ-buzH, lensZ, buzD/2)
    sw = [cbox(c[0], c[1], swL, swW, SWP-.8-swH, SWP-.8) for c in (FIRE, START)]
    x0, y0 = STK
    sw += [cbox(x0+s*(6+swH/2+.1), y0, swH, swL, PZ-8.9, PZ-3.1) for s in (-1, 1)]
    d['Micro switches'] = U(*sw)
    return d

PARTS = {'bottom_shell': bottom, 'top_shell': top, 'faceplate': faceplate, 'lens_retainer': retainer,
         'optical_tube': tube, 'cap_fire': lambda: cap(FIRE, 34, 20, 7), 'cap_start': lambda: cap(START, 34, 15, 6),
         'stick_lever': lever, 'stick_knob': knob, 'grip_pad_L': lambda: grip(-1), 'grip_pad_R': lambda: grip(1)}

def to_tm(m):
    me = m.to_mesh(); return trimesh.Trimesh(vertices=me.vert_properties[:, :3], faces=me.tri_verts, process=False)

def printed(name, m):
    """orientation for printing"""
    if name in ('top_shell', 'faceplate', 'cap_fire', 'cap_start'):      # visible face on the bed
        m = m.rotate([180, 0, 0]).translate([0, 150, 0])
    elif name == 'optical_tube':                                          # flange on the bed, no overhangs
        m = m.rotate([180, 0, 0]).translate([0, 2*WIN[1], 0])
    elif name == 'stick_lever':                                           # lying down: layers run along the shaft
        m = m.rotate([0, 90, 0])
    return m.translate([0, 0, -m.bounding_box()[2]])

if __name__ == '__main__':
    os.makedirs('stl_asm', exist_ok=True); os.makedirs('stl_print', exist_ok=True)
    built = {n: f() for n, f in PARTS.items()}
    print(f'GAP {GAP}  lensZ {lensZ:.2f}  ZT {ZT:.2f}  overall height {ZF:.2f}')
    for n, m in built.items():
        to_tm(m).export(f'stl_asm/{n}.stl'); to_tm(printed(n, m)).export(f'stl_print/{n}.stl')
        bb = m.bounding_box(); print(f'{n:14s} tris {m.num_tri():7d} vol {m.volume()/1000:7.2f} cm3  bbox {bb[3]-bb[0]:.0f}x{bb[4]-bb[1]:.0f}x{bb[5]-bb[2]:.0f}')
    for n, m in hw().items(): to_tm(m).export(f'stl_asm/hw_{n.replace(" ", "_")}.stl')
    print('--- clearance check: printed part vs printed part / hardware (overlap volume mm3) ---')
    ref = dict(built); ref.update({'hw:'+k: v for k, v in hw().items()})
    for a, b in itertools.combinations(ref, 2):
        if a.startswith('hw:') and b.startswith('hw:'): continue
        v = (ref[a] ^ ref[b]).volume()
        if v > 0.5: print(f'  {a} x {b}: {v:.1f}')
