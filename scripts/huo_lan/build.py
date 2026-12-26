"""Huo Lan, an original sabre fighter, and her three-cut combination. Built from code on the solver of the lamp-rounder.

    blender -b --factory-startup -P scripts/huo_lan/build.py -- OUT.glb [REPORT.json]

The body, face and ears are the CC0 bases in scripts/data (see its README). Clothes and sabre: dress.py. Eyes, hair and motion: here.
AI-assisted, human_reviewed: false.
"""
import importlib.util
import json
import math
from pathlib import Path
import sys

import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

HERE = Path(__file__).resolve().parent


def load(name, path):
    """Both characters have a dress.py and a build.py, so these are loaded by their place."""
    spec = importlib.util.spec_from_file_location(name, path)
    sys.modules[name] = module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


base = load('lamp_rounder_build', HERE.parent / 'lamp_rounder/build.py')
wear = load('huo_lan_dress', HERE / 'dress.py')
base.dress = wear

V, rot, half = Vector, base.rot, base.half
FPS = base.FPS = 60
TURN = -2 * math.pi
CAPE, BLADE = wear.CAPE, wear.BLADE

for n in ('Staff', 'Lantern'):
    del base.BONES[n]
base.BONES['Staff'] = ('Root', (-.5, 0, 1.0), (-.5, 0, 1.2))   # the sabre: the solver holds whatever is called Staff
for i in range(3):
    base.BONES[f'Cape{i + 1}'] = ('Chest' if i == 0 else f'Cape{i}', tuple(CAPE[i]), tuple(CAPE[i + 1]))
base.HEAD.clear(); base.TAIL.clear()
base.HEAD.update({n: V(b[1]) for n, b in base.BONES.items()})
base.TAIL.update({n: V(b[2]) for n, b in base.BONES.items()})
HEAD, TAIL = base.HEAD, base.TAIL

# ---------- motion ----------
# hp, lp0: right and left hand from the middle of the shoulders, in the frame of the chest.
# by, bp: heading and height of the blade (0, 0 is straight ahead); be: roll of the edge (0 cuts down, -pi/2 to the right).

READY = dict(pel=(0, .02, -.10), pr=(.05, -.35, 0), ch=(.10, -.45, 0), hd=(.03, -.06, 0),
             hp=(-.25, -.30, -.27), by=.15, bp=.65, be=0, lhp=(.23, -.27, -.24), lw=0, gL=-.12, curl=1.0,
             fL=(0, -.22, 0), fLr=(0, .05, 0), fR=(-.05, .22, 0), fRr=(0, -.7, 0))
SPUN = dict(by=TURN, fLr=(0, TURN + .05, 0))


def k(t, prev=None, **c):
    return t, {**(prev or {}), **c}


COMBO = [
    k(0, READY),
    # 1. a step and a falling diagonal cut. Hips go first, the hand last.
    k(.20, pel=(-.03, .08, -.15), pr=(0, -.72, 0), ch=(-.03, -.88, .05), hd=(.03, -.12, 0), hp=(-.27, -.06, .20), by=-.15, bp=2.0, be=.3,
      lhp=(.18, -.38, -.10), fL=(0, -.22, 0), fR=(-.05, .22, 0), fRr=(.15, -.7, 0)),
    k(.34, pel=(-.03, .09, -.165), pr=(0, -.74, 0), ch=(-.06, -.98, .07), hd=(.03, -.12, 0), hp=(-.26, .0, .25), by=-.20, bp=2.35, be=.3,
      lhp=(.16, -.42, -.06), fR=(-.05, .20, .01), fRr=(.45, -.7, 0)),
    k(.43, pel=(0, -.10, -.14), pr=(.08, -.25, 0), ch=(.05, -.62, 0), hp=(-.22, -.20, .20), by=-.15, bp=1.65, be=.4,
      fR=(-.03, -.20, .085), fRr=(.10, -.4, 0), lhp=(.22, -.30, -.12)),
    k(.51, pel=(.02, -.31, -.18), pr=(.12, .10, 0), ch=(.22, .10, -.05), hd=(.06, .0, 0), hp=(-.13, -.45, -.04), by=.0, bp=.15, be=.65, thru=('by', 'bp', 'hp'),
      lhp=(.29, -.10, -.26), fL=(0, -.22, 0), fLr=(.10, .1, 0), fR=(-.02, -.56, 0), fRr=(0, -.1, 0)),
    k(.58, pel=(.03, -.38, -.205), pr=(.12, .38, 0), ch=(.30, .58, .06), hd=(.08, .02, 0), hp=(.05, -.36, -.25), by=1.02, bp=-.42, be=.9,
      lhp=(.30, .04, -.28)),
    k(.70, pel=(.03, -.39, -.20), pr=(.11, .43, 0), ch=(.27, .72, .07), hd=(.07, .05, 0), hp=(.10, -.31, -.28), by=1.45, bp=-.45, be=.8,
      lhp=(.29, .05, -.27), fL=(0, -.22, 0), fLr=(.38, .25, 0), fR=(-.02, -.56, 0), fRr=(0, -.1, 0)),
    # 2. the left foot crosses, she turns once to the right and the blade trails out of the turn
    k(.86, pel=(.0, -.43, -.17), pr=(.07, .15, 0), ch=(.16, .55, .02), hd=(.05, -.25, 0), hp=(.13, -.30, -.16), by=1.75, bp=-.10, be=-.9,
      lhp=(.24, -.16, -.20), fL=(-.03, -.52, .09), fLr=(.15, -.5, 0), fR=(-.02, -.56, 0), fRr=(.12, -.25, 0)),
    k(.98, pel=(.03, -.60, -.14), pr=(.05, -1.45, 0), ch=(.09, -.95, 0), hd=(.03, -1.9, 0), hp=(.05, -.32, -.10), by=.60, bp=.0, be=-1.5,
      lhp=(.18, -.26, -.10), fL=(-.03, -.93, 0), fLr=(.10, -2.0, 0), fR=(-.02, -.56, 0), fRr=(.55, -1.3, 0)),
    k(1.08, pel=(.05, -.72, -.14), pr=(.05, -3.55, 0), ch=(.08, -2.95, 0), hd=(.03, -4.5, 0), hp=(-.05, -.38, -.08), by=-1.6, bp=.03, be=-1.57,
      lhp=(.15, -.24, -.10), fL=(-.03, -.94, 0), fLr=(.16, -3.9, 0), fR=(.15, -.62, .10), fRr=(.35, -3.4, 0)),
    k(1.17, pel=(.02, -.75, -.17), pr=(.07, -5.55, 0), ch=(.10, -5.10, 0), hd=(.04, -6.15, 0), hp=(-.17, -.45, -.08), by=-4.55, bp=.03, be=-1.57,
      lhp=(.20, -.20, -.12), fL=(-.04, -.95, 0), fLr=(.10, -5.6, 0), fR=(.02, -.50, .06), fRr=(.25, -5.9, 0)),
    k(1.24, pel=(-.01, -.76, -.20), pr=(.09, -6.45, 0), ch=(.13, -6.35, 0), hd=(.05, -6.28, 0), hp=(-.26, -.42, -.10), by=-6.35, bp=.02, be=-1.57, thru=('by', 'bp', 'hp'),
      lw=0, lhp=(.27, -.10, -.16), fL=(-.04, -.95, 0), fLr=(0, -6.2, 0), fR=(-.05, -.46, 0), fRr=(0, -6.95, 0)),
    k(1.33, pel=(-.03, -.75, -.21), pr=(.08, -6.80, 0), ch=(.12, -7.00, 0), hd=(.05, -6.36, 0), hp=(-.33, -.30, -.12), by=-7.75, bp=.05, be=-1.5,
      lhp=(.30, -.02, -.18)),
    k(1.50, pel=(-.03, -.74, -.20), pr=(.07, -6.86, 0), ch=(.10, -7.10, 0), hd=(.05, -6.38, 0), hp=(-.33, -.27, -.13), by=-8.0, bp=.08, be=-1.2,
      lw=0, lhp=(.26, -.34, -.08), fL=(-.04, -.95, 0), fLr=(0, -6.2, 0), fR=(-.05, -.46, 0), fRr=(0, -6.95, 0)),
    k(1.66, lw=.10, lhp=(.20, -.48, .10)),   # round the front of the body, not through it
    # 3. both hands, a long breath, and everything goes down
    k(1.82, pel=(-.02, -.67, -.11), pr=(-.03, -6.55, 0), ch=(-.12, -6.60, 0), hd=(-.02, -6.30, 0), hp=(-.05, -.29, .29), by=-6.45, bp=2.05, be=0,
      lhp=(-.02, -.31, .20), lw=.60, fL=(-.04, -.95, 0), fLr=(-.12, -6.22, 0)),
    k(2.06, pel=(-.02, -.63, -.15), pr=(-.05, -6.58, 0), ch=(-.21, -6.62, 0), hd=(.03, -6.30, 0), hp=(-.05, -.21, .33), by=-6.36, bp=2.50, be=0, lw=1,
      fL=(-.04, -.95, 0), fLr=(-.14, -6.22, 0), fR=(-.05, -.46, 0), fRr=(0, -6.95, 0)),
    k(2.15, pel=(-.01, -.80, -.10), pr=(.10, -6.40, 0), ch=(.02, -6.45, 0), hd=(.08, -6.28, 0), hp=(-.04, -.24, .33), by=-6.30, bp=2.05, be=0,
      fL=(-.04, -1.10, .10), fLr=(-.1, -6.25, 0), fRr=(.35, -6.9, 0)),
    k(2.23, pel=(0, -1.00, -.23), pr=(.24, -6.30, 0), ch=(.40, -6.28, 0), hd=(.18, -6.28, 0), hp=(-.04, -.44, .0), by=TURN, bp=.35, be=0, thru=('by', 'bp', 'hp'),
      fL=(-.04, -1.30, 0), fLr=(0, -6.25, 0), fR=(-.05, -.46, 0), fRr=(.60, -6.8, 0)),
    k(2.28, pel=(0, -1.04, -.30), pr=(.26, -6.28, 0), ch=(.56, -6.25, 0), hd=(.20, -6.28, 0), hp=(-.03, -.40, -.22), by=TURN, bp=-.30, be=0),
    k(2.36, pel=(0, -1.045, -.325), pr=(.26, -6.28, 0), ch=(.60, -6.25, 0), hd=(.18, -6.28, 0), hp=(-.04, -.37, -.25), by=TURN, bp=-.36, be=0),
    k(2.62, pel=(0, -1.03, -.31), pr=(.25, -6.28, 0), ch=(.55, -6.26, 0), hd=(.12, -6.28, 0), hp=(-.04, -.375, -.24), by=TURN, bp=-.33, be=0, lw=1,
      lhp=(.0, -.40, -.36), fL=(-.04, -1.30, 0), fLr=(0, -6.25, 0), fR=(-.05, -.46, 0), fRr=(.62, -6.8, 0)),
    # she stands up, flicks the blade and lays it on her shoulder
    k(3.00, pel=(0, -1.04, -.12), pr=(.06, -6.50, 0), ch=(.10, -6.60, 0), hd=(.03, -6.28, 0), hp=(-.28, -.33, -.24), by=-6.90, bp=-.20, be=-.5, lw=0,
      lhp=(.24, -.18, -.28), fR=(-.05, -.80, .07), fRr=(.35, -6.7, 0)),
    k(3.18, pel=(0, -1.07, -.05), pr=(.03, -6.52, 0), ch=(.06, -6.72, 0), hd=(.02, -6.28, 0), hp=(-.31, -.31, -.31), by=-7.25, bp=-.42, be=-.8,
      lhp=(.24, -.10, -.36), fR=(-.03, -1.03, 0), fRr=(0, -6.6, 0)),
    k(3.36, pel=(0, -1.08, -.03), ch=(.04, -6.70, 0), hp=(-.31, -.30, -.30), by=-7.20, bp=-.38, be=-.7),
    k(3.78, pel=(-.01, -1.11, -.02), pr=(0, -6.40, 0), ch=(-.03, -6.42, 0), hd=(-.02, -6.24, .03), hp=(-.21, -.27, -.09), by=-6.36, bp=2.18, be=0,
      lhp=(.23, -.02, -.42), fL=(-.03, -1.24, .02), fLr=(.1, -6.15, 0)),
    k(4.30, pel=(-.012, -1.11, -.02), pr=(0, -6.40, 0), ch=(-.02, -6.42, 0), hd=(-.02, -6.20, .04), hp=(-.21, -.265, -.095), by=-6.36, bp=2.24, be=0,
      lhp=(.225, -.03, -.43), lw=0, curl=.8, fL=(-.02, -1.19, 0), fLr=(0, -6.08, 0), fR=(-.03, -1.03, 0), fRr=(0, -6.6, 0)),
]
EVENTS = dict(hit1=.51, hit2=1.24, hit3=2.23, recovery=2.62)
CH = dict(READY)


# Three single cuts for a skill bar. Each lands at .20, ends in READY and stays in place: the game moves her, not the clip.
STANCE = dict(fL=(0, -.22, 0), fLr=(0, .05, 0), fR=(-.05, .22, 0), fRr=(.10, -.7, 0))
STEP = dict(fL=(0, -.40, 0), fLr=(0, .10, 0), fR=(-.05, .22, 0), fRr=(.45, -.45, 0))
BACK = [k(.56, fL=(0, -.31, .045), fLr=(.05, .08, 0)), k(.80, READY)]
CUT_LEVEL = [
    k(0, {**READY, **STANCE}, pel=(-.02, .06, -.13), pr=(0, -.60, 0), ch=(.04, -1.02, .02), hd=(.03, -.10, 0), hp=(-.36, -.12, -.03), by=-1.85, bp=.12, be=1.45, lhp=(.16, -.40, -.10)),
    k(.09, pel=(-.03, .07, -.14), pr=(0, -.66, 0), ch=(.04, -1.14, .02), hp=(-.36, -.08, -.02), by=-2.15, bp=.12, be=1.50, fL=(0, -.31, .05), fLr=(-.10, .05, 0)),
    k(.20, pel=(.01, -.12, -.17), pr=(.07, -.05, 0), ch=(.12, -.10, 0), hd=(.05, 0, 0), hp=(-.13, -.46, -.08), by=.0, bp=.05, be=1.57, thru=('by', 'bp', 'hp'), lhp=(.28, -.12, -.20), **STEP),
    k(.27, pel=(.02, -.15, -.18), pr=(.08, .28, 0), ch=(.14, .52, 0), hp=(.07, -.38, -.10), by=1.20, bp=.02, be=1.55, lhp=(.30, .02, -.24)),
    k(.38, pel=(.02, -.15, -.175), pr=(.07, .36, 0), ch=(.12, .70, 0), hp=(.12, -.32, -.12), by=1.62, bp=.0, be=1.35, lhp=(.29, .05, -.25), **STEP), *BACK]
CUT_SLANT = [
    k(0, {**READY, **STANCE}, pel=(-.03, .07, -.14), pr=(0, -.60, 0), ch=(-.04, -.86, .06), hd=(.03, -.12, 0), hp=(-.27, -.03, .22), by=-.18, bp=2.10, be=.3, lhp=(.17, -.40, -.08)),
    k(.09, pel=(-.03, .08, -.15), pr=(0, -.66, 0), ch=(-.06, -.96, .07), hp=(-.26, .0, .25), by=-.20, bp=2.32, be=.3, fL=(0, -.31, .05), fLr=(-.10, .05, 0)),
    k(.20, pel=(.02, -.13, -.18), pr=(.11, .0, 0), ch=(.22, .05, -.05), hd=(.06, .0, 0), hp=(-.13, -.45, -.04), by=.0, bp=.15, be=.65, thru=('by', 'bp', 'hp'), lhp=(.29, -.10, -.26), **STEP),
    k(.27, pel=(.03, -.17, -.20), pr=(.11, .30, 0), ch=(.28, .50, .06), hd=(.08, .02, 0), hp=(.05, -.36, -.25), by=1.00, bp=-.42, be=.9, lhp=(.30, .04, -.28)),
    k(.38, pel=(.03, -.17, -.195), pr=(.10, .36, 0), ch=(.25, .64, .07), hp=(.10, -.31, -.28), by=1.40, bp=-.45, be=.8, lhp=(.29, .05, -.27), **STEP), *BACK]
CUT_DOWN = [
    k(0, {**READY, **STANCE}, pel=(-.02, .06, -.11), pr=(-.03, -.28, 0), ch=(-.12, -.32, 0), hd=(.02, -.04, 0), hp=(-.05, -.25, .31), by=-.10, bp=2.15, be=0, lhp=(-.02, -.31, .20), lw=1),
    k(.09, pel=(-.02, .08, -.12), pr=(-.05, -.30, 0), ch=(-.20, -.34, 0), hp=(-.05, -.21, .33), by=-.08, bp=2.48, be=0, fL=(0, -.31, .06), fLr=(-.12, .05, 0)),
    k(.20, pel=(0, -.14, -.20), pr=(.20, -.05, 0), ch=(.34, .0, 0), hd=(.14, 0, 0), hp=(-.04, -.44, .0), by=0, bp=.35, be=0, thru=('by', 'bp', 'hp'), **STEP),
    k(.26, pel=(0, -.17, -.25), pr=(.22, 0, 0), ch=(.48, .02, 0), hd=(.17, 0, 0), hp=(-.03, -.40, -.22), by=0, bp=-.30, be=0),
    k(.40, pel=(0, -.17, -.255), pr=(.22, 0, 0), ch=(.50, .02, 0), hp=(-.04, -.375, -.245), by=0, bp=-.34, be=0, lw=1, **STEP), k(.52, lw=.2, lhp=(.16, -.36, -.30)), *BACK]


def channels(at):
    """Body-relative channels -> what the solver of the base expects."""
    def f(t):
        q = at(t)
        P, C = rot(*q['pr']), rot(*q['ch'])
        chest = HEAD['Pelvis'] + V(q['pel']) + P @ V((0, 0, .11)) + half(P, C) @ V((0, 0, .17))
        mid = chest + C @ V((0, 0, .185))
        yaw = Matrix.Rotation(q['by'][0], 3, 'Z')
        e = q['bp'][0]
        d = yaw @ V((0, -math.cos(e), math.sin(e)))
        edge = Matrix.Rotation(q['be'][0], 3, d) @ (yaw @ V((0, -math.sin(e), -math.cos(e))))
        out = {c: (v if isinstance(v, tuple) else (v,)) for c, v in base.DEFAULT.items()}
        out.update({c: q[c] for c in ('pel', 'pr', 'ch', 'hd', 'fL', 'fLr', 'fR', 'fRr', 'curl', 'lw', 'gL')})
        out.update(sp=tuple(mid + C @ V(q['hp'])), sd=tuple(d), ref=tuple(edge), gR=(0,), lh=tuple(mid + C @ V(q['lhp'])))
        # a foot turns on its ball, so a planted foot does not skid when she spins
        ball = V((0, base.SOLE[0], 0))
        for c in ('fL', 'fR'):
            out[c] = tuple(V(q[c]) + ball - Matrix.Rotation(q[c + 'r'][1], 3, 'Z') @ ball)
        return out
    return f


def cape_run(at, T, loop=False):
    """Three hanging links behind the back: gravity, drag, and the back of the body as a wall."""
    sub, g = 6, V((0, 0, -15.0))   # a heavy wool cape reads better a little heavier than life
    n = round(T * FPS)
    dt = 1 / (FPS * sub)
    L = [(CAPE[i + 1] - CAPE[i]).length for i in range(3)]
    pts = vel = None
    frames = []
    before = max(3, math.ceil(2 / T)) * n if loop else 60   # a loop is run in until it repeats
    for i in range(-before * sub, n * sub + 1):
        pose = base.solve(at(i / (FPS * sub) % T if loop else max(i, 0) / (FPS * sub)), False)[0]
        ch, C = pose['Chest']
        top = ch + C @ (CAPE[0] - HEAD['Chest'])
        if pts is None:
            pts = [ch + C @ (p - HEAD['Chest']) for p in CAPE]
            vel = [V() for _ in pts]
        old = [p.copy() for p in pts]
        pts[0] = top
        for j in range(1, 4):
            vel[j] += g * dt
            vel[j] *= math.exp(-6.0 * dt)
            pts[j] = pts[j] + vel[j] * dt
        for _ in range(8):
            for j in range(1, 4):
                way = (pts[j] - pts[j - 1]).normalized()
                if j > 1:                                          # heavy cloth rolls over, it does not fold into a hook
                    last = (pts[j - 1] - pts[j - 2]).normalized()
                    bend = last.angle(way)
                    if bend > .6:
                        way = last.slerp(way, .6 / bend)
                way.z = min(way.z, .15)
                pts[j] = pts[j - 1] + way.normalized() * L[j - 1]
                loc = C.transposed() @ (pts[j] - ch) + HEAD['Chest']
                wall = (.145, .165, .175)[j - 1]
                side = .10 + .02 * j
                if loc.y < wall or abs(loc.x) > side or loc.z > 1.46:
                    loc.y = max(loc.y, wall)
                    loc.x = max(-side, min(side, loc.x))
                    loc.z = min(loc.z, 1.46)
                    pts[j] = ch + C @ (loc - HEAD['Chest'])
        for j in range(1, 4):
            vel[j] = (pts[j] - old[j]) / dt
            if vel[j].length > 5:
                vel[j] *= 5 / vel[j].length
        if i >= 0 and i % sub == 0:
            frames.append([p.copy() for p in pts])
    if loop:
        frames[-1] = frames[0]
    return frames


# ---------- the body ----------

MATS = {
    'skin': ('F0C3A4', .6, 0), 'hair': ('A9AFB8', .5, 0), 'hairin': ('8F95A0', .7, 0), 'hairlt': ('BCC2CA', .5, 0), 'cord': ('8C3B2E', .9, 0), 'bead': ('C99A45', .5, .2),
    'white': ('F4F1EC', .4, 0), 'iris': ('D9861C', .3, 0), 'irisin': ('FFD062', .3, 0), 'irisdk': ('6E3410', .3, 0), 'shine': ('FFFFFF', .3, 0), 'scleradk': ('B4B2BE', .5, 0),
    'line': ('2A2026', .6, 0), 'lip': ('9E4C44', .6, 0), 'lipin': ('DE9A88', .6, 0), 'crease': ('C48C74', .7, 0), 'brow': ('474C59', .6, 0), 'lid': ('F0C3A4', .6, 0), 'mouth': ('5E2426', .8, 0),
}


def keen(p):
    """Long eyes with the outer corner raised, and a slightly narrower chin."""
    p = base.eye_shape(p, 1.14, .92, .13, -.0015)
    if p.z < 1.56 and p.y < .0:
        p.x *= 1 - .05 * min((1.56 - p.z) / .04, 1)
    return p


def head_parts(b):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(HERE.parent / 'data/floor_024_anime_head.glb'))
    new = [o for o in bpy.data.objects if o not in before]
    h = {'Head': 1}
    flip = Matrix.Rotation(math.pi, 4, 'Z')
    flip.translation = V((0, .0, .15))
    trees = {}
    for o in new:
        if o.type != 'MESH':
            continue
        vs = [keen(flip @ (o.matrix_world @ v.co)) for v in o.data.vertices]
        fs = [tuple(p.vertices) for p in o.data.polygons]
        name = o.name.split('.')[0]
        trees[name] = BVHTree.FromPolygons(vs, fs)
        s0 = len(b.v)
        b.v += vs; b.w += [h] * len(vs)
        for f in fs:
            b.f.append(tuple(s0 + i for i in f)); b.m.append('white' if name == 'Eye' else 'skin')
    for o in new:
        bpy.data.objects.remove(o)

    def hit(name, x, z):
        return trees[name].ray_cast(V((x, -1, z)), V((0, 1, 0)))[0]

    # the features: see base.Features. Raised corners, straight brows that drop to the nose, one corner of the mouth up.
    f = base.Features(b, h, hit)
    for x in (1, -1):
        f.eye(x, dict(line='line', under='line', crease='crease', rest=.0012, gaze=-.0006, lift=.0006, iris=(.0122, .0140), wing=(.0080, .0040),
                      lid=[.0008, .0026, .0036, .0040, .0001], lash=((.80, .0016, .0060),), fold=.0068))
        f.brow(x, [(.0145, 1.6176), (.0165, 1.6182), (.026, 1.6212), (.042, 1.6256), (.052, 1.6272), (.064, 1.6236)], [.0004, .0034, .0052, .0046, .0036, .0004])
    z = f.seam()
    f.lower_lip(-.0065, .0065, lambda q: z - .0056 + 14 * q * q, lambda q: z - .0046 + 2 * q * q)
    f.mouth(z, {x: ([(0, z), (.006, z + up * .06), (.0115, z + up * .4), (.0160, z + up)], [.0023, .0021, .0018, .0005]) for x, up in ((1, .0042), (-1, .0012))}, .0160)

    # one closed mass to the hairline, then large, medium and thin clumps falling from a parting above her left eye
    hr = base.Hair(b, h)
    hr.cap([(0, 18), (40, 17), (58, 4), (70, -16), (78, -22), (90, -16), (104, -20), (116, -50), (135, -68), (180, -76)], 'hairin')
    # large masses, back and sides
    for t, f, w in ((180, -92, 28), (150, -86, 27), (-150, -94, 27), (122, -78, 25), (-122, -84, 25), (96, -66, 26), (-96, -72, 23)):
        hr.lock([(t, 86, 2, w * .5), (t, 40, 9, w), (t, -16, 12 if abs(t) > 100 else 17, w), (t * .99, -46, 10 if abs(t) > 100 else 18, w * .9), (t * .97, f, 15, 0)], 'hair', rows=10, ridge=.2 if t > 0 else -.2)
    # the fringe has its own under layer, so no scalp shows between the clumps
    for t, f, w in ((-46, -8, 24), (-14, 2, 25), (18, 3, 27), (46, -4, 22)):
        hr.lock([(20, 78, 1, w * .6), (18 + (t - 18) * .8, 42, 7, w), (t, 18, 8, w * .8), (t, f, 4, 0)], 'hair', rows=7)
    # medium clumps turn around the crown and lie over the seams; each has its own length
    for t, d, f, w, m in ((168, 14, -52, 22, 'hairlt'), (-164, 12, -66, 21, 'hair'), (138, 12, -64, 20, 'hair'), (-132, 10, -46, 22, 'hairlt'), (110, 14, -40, 20, 'hairlt'), (-106, 6, -58, 19, 'hair'), (84, 12, -52, 18, 'hair'), (-82, 4, -38, 18, 'hairlt')):
        hr.lock([(t - d * 1.6, 88, 4, w * .55), (t - d, 48, 13, w), (t - d * .3, 6, 18, w), (t + d * .3, f * .5, 17, w * .78), (t + d, f, 29, 0)], m, rows=10, ridge=.3)
    # locks that frame the face, the right one longer
    for t, f, w in ((66, -48, 17), (56, -34, 11), (-66, -70, 20), (-55, -60, 13)):
        hr.lock([(t * .5, 76, 3, w * .6), (t * .88, 38, 13, w), (t, -2, 14, w), (t * 1.05, f * .5, 13, w * .8), (t * .97, f, 10, 0)], 'hair', rows=10, ridge=-.3 if t > 0 else .3)
    # fringe: long clumps to her right, short ones to her left, nothing below the brow line before the eyes
    for t1, f, w, m in ((-55, -30, 19, 'hair'), (57, -26, 19, 'hair'), (-40, -19, 18, 'hairlt'), (38, -16, 17, 'hairlt'), (-22, -20, 19, 'hair'), (15, -9, 15, 'hair'), (-3, -13, 18, 'hairlt')):
        a = 20 + (t1 - 20) * .5
        hr.lock([(20, 78, 3, w * .6), (a, 50, 13, w * .95), (20 + (t1 - 20) * .82, 22, 16, w), (t1, f * .25 + 3, 13, w * .68), (t1 - 5 if t1 < 10 else t1 + 4, f, 7, 0)], m, rows=10, ridge=-.35 if t1 > 20 else .35)
    # loose ends
    for t0, t1, f, lift in ((-76, -70, -80, 13), (76, 70, -60, 13), (142, 152, -92, 18), (-160, -168, -100, 17)):
        hr.lock([(t0, 0, 9, 4), (t0, f * .5, lift, 5.5), (t1, f, lift + 2, 0)], 'hair', rows=5)
    hr.lock([(-10, 82, 5, 7), (-70, 76, 17, 7), (-120, 58, 24, 0)], 'hairlt', rows=7)
    # a braided cord by the right temple, her one ornament, lying on the front lock
    cord = [hr.at(-66, f, l) for f, l in ((20, 12), (6, 19), (-10, 20.5), (-34, 19), (-56, 15), (-72, 12))]
    b.tube(cord, [.0030, .0050, .0060, .0060, .0050, .003], [h] * 6, 'cord')
    b.ball(cord[-1], .0085, h, 'bead', 6)


def build_body(d):
    """Head and hair here; `d` takes what is painted."""
    b = base.Body()
    b.tube([(0, 0, 1.44), (0, .000, 1.53), (0, .014, 1.585)], [.045, .044, .046], [{'Neck': 1}, {'Neck': .2, 'Head': .8}, {'Neck': .2, 'Head': .8}], 'skin')
    head_parts(b)
    O, st = HEAD['Staff'], {'Staff': 1}
    d.tube([O + V((0, 0, z)) for z in (-.175, -.165, -.06, .055, .065)], [.012, .0145, .013, .0145, .012], [st] * 5, 'grip', 1.25)
    d.ball(O + V((0, 0, -.185)), (.017, .021, .016), st, 'brass')
    d.loft([(O + V((0, 0, z)), (r * .6, 0, 0), (0, r, 0), st) for z, r in ((.062, .030), (.066, .047), (.076, .047), (.080, .030))], 'brass')
    return b


def animate(arm, name, at, T, loop):
    n = round(T * FPS)
    cape = cape_run(at, T, loop)
    arm.animation_data_create()
    act = bpy.data.actions.new(name); act.use_fake_user = True
    arm.animation_data.action = act
    rest = {x.name: x.matrix_local.to_3x3() for x in arm.data.bones}
    st = dict(grip_error_mm=0, leg_error_mm=0, lowest_foot_mm=1e9, lowest_blade_mm=1e9, planted_slip_mm=0)
    last, tips, worst = {}, [], (0, 0)
    base.LAST.clear(); base.WRIST.clear(); hands = {}
    st.update(wrist_bend_deg=0, hand_turn_deg_per_frame=0)
    held = {}
    for f in range(n + 1):
        q = at(0 if loop and f == n else f / FPS)
        pose, err, leg = base.solve(q)
        for i in range(3):
            up = pose['Chest'][1] if i == 0 else pose[f'Cape{i}'][1]
            a, c = cape[f][i], cape[f][i + 1]
            pose[f'Cape{i + 1}'] = (a, base.turn(CAPE[i + 1] - CAPE[i], V((1, 0, 0)), c - a, pose['Chest'][1] @ V((1, 0, 0))))
        o, R = pose['Staff']
        tip = o + R @ V((0, .05, .078 + BLADE))
        tips.append(tip)
        st['wrist_bend_deg'] = max(st['wrist_bend_deg'], *base.WRIST.values())
        for s in 'LR':
            now = pose['Hand.' + s][1].to_quaternion()
            if s in hands:
                st['hand_turn_deg_per_frame'] = max(st['hand_turn_deg_per_frame'], math.degrees(2 * math.acos(min(abs(now.dot(hands[s])), 1))))
            hands[s] = now
        worst = max(worst, (err, f / FPS))
        st['grip_error_mm'] = max(st['grip_error_mm'], err * 1000)
        st['leg_error_mm'] = max(st['leg_error_mm'], leg * 1000)
        st['lowest_blade_mm'] = min(st['lowest_blade_mm'], tip.z * 1000, o.z * 1000)
        for s in 'LR':
            h, m = pose['Foot.' + s]
            ps = [h + m @ V((0, y, -HEAD['Foot.' + s].z)) for y in base.SOLE[::-1]]
            st['lowest_foot_mm'] = min(st['lowest_foot_mm'], min(p.z for p in ps) * 1000)
            ball = ps[1]
            if ball.z < .002:
                if s in held:
                    st['planted_slip_mm'] = max(st['planted_slip_mm'], (ball - held[s]).length * 1000)
                held[s] = held.get(s, ball)
            else:
                held.pop(s, None)
        for bn, (h, m) in pose.items():
            pb = arm.pose.bones[bn]
            world = Matrix.Translation(h) @ (m @ rest[bn]).to_4x4()
            par, local = base.BONES[bn][0], arm.data.bones[bn].matrix_local
            if par:
                ph, pm = pose[par]
                pw = Matrix.Translation(ph) @ (pm @ rest[par]).to_4x4()
                basis = (pw @ arm.data.bones[par].matrix_local.inverted() @ local).inverted() @ world
            else:
                basis = local.inverted() @ world
            loc, qu, _ = basis.decompose()
            if bn in last and last[bn].dot(qu) < 0:
                qu.negate()
            last[bn] = qu
            pb.rotation_mode = 'QUATERNION'
            pb.rotation_quaternion = qu
            pb.keyframe_insert('rotation_quaternion', frame=f)
            if bn in ('Pelvis', 'Staff'):
                pb.location = loc
                pb.keyframe_insert('location', frame=f)
    st['grip_error_at'] = worst[1]
    sp = [(tips[i + 1] - tips[i]).length * FPS for i in range(n)]
    st = {a: round(c, 2) for a, c in st.items()}
    if name == 'SabreTriple':
        st['tip_speed_at_hits'] = {e: round(sp[round(t * FPS)], 1) for e, t in EVENTS.items() if e.startswith('hit')}
        st.update(events=EVENTS, travel_m=1.11)
    return dict(seconds=T, loop=loop, fps=FPS, **st)


def closed(keys):
    """Keys leave a channel out when it should flow on; the last key must hold every channel."""
    full = {}
    for _, q in keys:
        full.update(q)
    full.pop('thru', None)
    return [*keys[:-1], (keys[-1][0], {**full, **keys[-1][1]})]


# the blade over the shoulder, the weight on one leg
REST = dict(pel=(-.02, .0, -.022), pr=(0, -.12, .02), ch=(-.02, -.14, -.02), hd=(-.01, .02, .03), hp=(-.21, -.265, -.095), by=-.08, bp=2.24, be=0,
            lhp=(.225, -.03, -.43), lw=0, curl=.8, fL=(.0, -.10, 0), fLr=(0, .25, 0), fR=(-.01, .05, 0), fRr=(0, -.35, 0))


def walk(t):
    """The steps of the lamp-rounder, the blade over the shoulder."""
    q = base.walk(t)
    c, C = math.cos(2 * math.pi * t), rot(*q['ch'])
    chest = base.solve(q, False)[0]['Chest'][0]
    e = 2.22 + .03 * math.cos(4 * math.pi * t - .9)
    q.update(sp=tuple(chest + C @ V((-.21, -.265 - .012 * c, .09))), sd=tuple(half(C, rot()) @ V((-.05, -math.cos(e), math.sin(e)))), ref=(0, -math.sin(e), -math.cos(e)), gR=(0,), curl=(.8,))
    return q


def run(t):
    """The sword arm swings less than the free one, elbow bent, the blade upright beside the shoulder."""
    q = base.run(t, .65)
    k = .5 - .5 * math.cos(2 * math.pi * t / .65 - .15)
    wrist, fore, rp = base.arm_swing(q, 'R', .10 + .55 * k, 1.62 - .14 * k, out=.30, across=-.10)
    a = .10 + .55 * k - (1.62 - .14 * k) - math.pi / 2 - .22     # square to the forearm, leaning back a little
    d = V((-.16, math.sin(a), -math.cos(a))).normalized()
    q.update(sp=tuple(wrist + fore * .085), sd=tuple(d), ref=tuple(fore), gR=(0,), rp=tuple(rp))
    return q


CLIPS = {
    'Idle': (channels(base.keyed([
        (0, REST), (1.2, {**REST, 'ch': (-.045, -.13, -.02), 'hd': (.0, .22, .03), 'pel': (-.022, 0, -.024)}), (2.1, {**REST, 'hd': (.01, .24, .04), 'bp': 2.18}),
        (3.1, {**REST, 'ch': (-.045, -.16, -.02), 'hd': (-.02, -.12, .02), 'pel': (-.018, 0, -.024)}), (4.0, REST)], True, REST)), 4.0, True),
    'Walk': (walk, 1.0, True),
    'Run': (run, .65, True),
    'SabreReady': (channels(base.keyed([
        (0, READY), (.9, {**READY, 'pel': (.010, .012, -.128), 'ch': (.125, -.43, .01), 'hp': (-.245, -.31, -.285), 'bp': .60, 'lhp': (.225, -.28, -.25)}), (1.8, READY)], True, READY)), 1.8, True),
    'SabreTriple': (channels(base.keyed(closed(COMBO), False, CH)), COMBO[-1][0], False),
    **{n: (channels(base.keyed(closed(c), False, CH)), c[-1][0], False) for n, c in (('CutLevel', CUT_LEVEL), ('CutSlant', CUT_SLANT), ('CutDown', CUT_DOWN))},
}


# What the face does in every clip: see base.FACES. The three cuts land at .51, 1.24 and 2.23.
FACES = {
    'Idle': ([(0, dict(Stern=.1)), (1.4, dict(Smile=.35)), (2.6, dict(Smile=.25, Raise=.2)), (4, dict(Stern=.1))], (1.15, 3.1)),
    'Walk': ([(0, dict(Smile=.15))], ()),
    'Run': ([(0, dict(Stern=.45, Open=.25)), (.325, dict(Stern=.45, Open=.40)), (.65, dict(Stern=.45, Open=.25))], ()),
    'SabreReady': ([(0, dict(Stern=.85))], (.9,)),
    'SabreTriple': ([(0, dict(Stern=.85)), (.36, dict(Stern=1)), (.51, dict(Stern=1, Open=.7)), (.80, dict(Stern=1, Open=.1)), (1.08, dict(Stern=1, Open=.1)), (1.24, dict(Stern=1, Open=.8)),
                     (1.6, dict(Stern=1, Open=.1)), (2.05, dict(Stern=1, Open=.2)), (2.23, dict(Stern=1, Open=1)), (2.62, dict(Stern=.9, Open=.6)), (3.3, dict(Stern=.8, Open=.15)), (4.3, dict(Stern=.85))], (3.2,)),
    **{n: ([(0, dict(Stern=1)), (.12, dict(Stern=1, Open=.2)), (.20, dict(Stern=1, Open=.9)), (.40, dict(Stern=1, Open=.4)), (.8, dict(Stern=.85))], ()) for n in ('CutLevel', 'CutSlant', 'CutDown')},
}


def main():
    args = sys.argv[sys.argv.index('--') + 1:]
    base.MATS, base.build_body = MATS, build_body
    arm, ob = base.make_scene()
    print('SOLE head', HEAD['Head'], 'pelvis', HEAD['Pelvis'], 'neck', HEAD['Neck'], 'chest', HEAD['Chest'], 'knee', HEAD['Calf.L'], 'ankle', HEAD['Foot.L'])
    bpy.context.scene.render.fps = FPS
    arm.name = arm.data.name = 'HuoLan'
    for o in bpy.data.objects:
        if o.name.startswith('WeiNan'):
            o.name = o.data.name = o.name.replace('WeiNan', 'HuoLan')
    for m in bpy.data.materials:
        m.name = m.name.replace('WeiNan', 'HuoLan')
    report = {}
    for name, (at, T, loop) in CLIPS.items():
        report[name] = animate(arm, name, at, T, loop)
        print('REPORT', name, report[name])
    arm.animation_data.action = bpy.data.actions['Idle']
    bpy.context.scene.frame_set(0)
    bpy.ops.export_scene.gltf(filepath=args[0], export_format='GLB', export_yup=True, export_animations=True, export_animation_mode='ACTIONS',
                              export_force_sampling=True, export_optimize_animation_size=True, export_skins=True,
                              export_texcoords=True, export_image_format='WEBP', export_image_quality=84, export_extras=False)
    base.expression.write(args[0], ob.name, {n: (CLIPS[n][1], *FACES[n]) for n in CLIPS})
    if len(args) > 1:
        Path(args[1]).write_text(json.dumps(report, indent=1), encoding='utf-8')


main()
