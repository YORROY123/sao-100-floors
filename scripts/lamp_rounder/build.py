"""Wei Nan, the lamp-rounder: an original NPC with a pole-and-lantern motion set, built entirely from code.

    blender -b --factory-startup -P scripts/lamp_rounder/build.py -- OUT.glb [REPORT.json]

Blender axes: Z up, the character faces -Y, her left is +X (glTF: Y up, +Z forward). Metres, radians.
Rotations are (pitch, yaw, roll): pitch > 0 leans forward, yaw > 0 turns left, roll > 0 leans left.
Every frame is solved here (two-bone IK for limbs, a pendulum for the lantern) and written as plain keys.
AI-assisted, human_reviewed: false.
"""
import json
import math
from pathlib import Path
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
import dress  # noqa: E402
import expression  # noqa: E402

FPS = 30
V = Vector
FWD = V((0, -1, 0))
CROOK, TIP, BUTT = 0.17, 0.92, -1.00   # hook reach, pole ends measured from the usual grip

# name: (parent, head, tail)
BONES = {
    'Root': (None, (0, 0, 0), (0, 0, .1)),
    'Pelvis': ('Root', (0, 0, .92), (0, 0, 1.03)),
    'Spine': ('Pelvis', (0, 0, 1.03), (0, 0, 1.2)),
    'Chest': ('Spine', (0, 0, 1.2), (0, 0, 1.42)),
    'Neck': ('Chest', (0, 0, 1.42), (0, 0, 1.5)),
    'Head': ('Neck', (0, 0, 1.5), (0, 0, 1.74)),
    'Staff': ('Root', (-.5, 0, 1.0), (-.5, 0, 1.2)),
    'Lantern': ('Staff', (-.5, -CROOK, 1.0 + TIP), (-.5, -CROOK, .8 + TIP)),
}
for s, x in (('L', 1), ('R', -1)):
    BONES.update({
        f'Clavicle.{s}': ('Chest', (x * .03, 0, 1.39), (x * .165, 0, 1.385)),
        f'Arm.{s}': (f'Clavicle.{s}', (x * .165, 0, 1.385), (x * .32, .02, 1.165)),
        f'Forearm.{s}': (f'Arm.{s}', (x * .32, .02, 1.165), (x * .455, 0, .965)),
        f'Hand.{s}': (f'Forearm.{s}', (x * .455, 0, .965), (x * .505, 0, .89)),
        f'Fingers.{s}': (f'Hand.{s}', (x * .505, 0, .89), (x * .535, 0, .845)),
        f'Tips.{s}': (f'Fingers.{s}', (x * .535, 0, .845), (x * .56, 0, .81)),
        f'Thigh.{s}': ('Pelvis', (x * .09, 0, .92), (x * .1, -.02, .5)),
        f'Calf.{s}': (f'Thigh.{s}', (x * .1, -.02, .5), (x * .1, .01, .09)),
        f'Foot.{s}': (f'Calf.{s}', (x * .1, .01, .09), (x * .1, -.12, .025)),
        f'Toe.{s}': (f'Foot.{s}', (x * .1, -.12, .025), (x * .1, -.19, .025)),
    })
HEAD = {n: V(b[1]) for n, b in BONES.items()}
TAIL = {n: V(b[2]) for n, b in BONES.items()}


def fit(at):
    """Moves the skeleton into the joints of the dressed body."""
    for n, (p, h, t) in list(BONES.items()):
        if n in at:
            HEAD[n] = at[n]
    ends = dict(Pelvis='Spine', Spine='Chest', Chest='Neck', Neck='Head', Clavicle='Arm', Arm='Forearm', Forearm='Hand', Hand='Fingers', Fingers='Tips',
                Thigh='Calf', Calf='Foot', Foot='Toe')
    for n, (p, h, t) in list(BONES.items()):
        k, dot, s = n.partition('.')
        TAIL[n] = HEAD[ends[k] + dot + s] if k in ends else HEAD[n] + V(t) - V(h)
        BONES[n] = (p, tuple(HEAD[n]), tuple(TAIL[n]))


# ---------- pose solving ----------

def rot(p=0, y=0, r=0):
    return Matrix.Rotation(y, 3, 'Z') @ Matrix.Rotation(p, 3, 'X') @ Matrix.Rotation(r, 3, 'Y')


def frame(d, s):
    d = d.normalized()
    s = (s - d * d.dot(s)).normalized()
    return Matrix((d, s, d.cross(s))).transposed()


def turn(d0, s0, d1, s1):
    return frame(d1, s1) @ frame(d0, s0).transposed()


def half(a, b, k=.5):
    return a.to_quaternion().slerp(b.to_quaternion(), k).to_matrix()


def two_bone(root, target, pole, a, b):
    """Middle joint, reached end and hinge axis."""
    d = target - root
    n = min(max(d.length, abs(a - b) + 1e-3), (a + b) * .9995)
    d.normalize()
    side = d.cross(pole).normalized()
    up = side.cross(d)
    along = (a * a - b * b + n * n) / (2 * n)
    return root + d * along + up * math.sqrt(max(a * a - along * along, 0)), root + d * n, side


SOLE = [-.119, .050]   # ball and heel of the boot, measured from the ankle; set by make_scene

DEFAULT = dict(
    pel=(0, 0, -.015), pr=(0, 0, 0), ch=(0, 0, 0), hd=(0, 0, 0),
    sp=(-.36, -.14, 1.03), sd=(0, -.03, 1), ref=(0, -1, -.3), gR=0, gL=.4,
    lw=0, lh=(.27, -.03, .87), curl=.7, lp=(.4, .9, -.6), lt=(0, -1, 0), ltw=0, rp=(-.55, .75, -.75),
    fL=(.02, 0, 0), fLr=(0, .15, 0), fR=(-.02, 0, 0), fRr=(0, -.15, 0))


WRIST = {}
CALM = 3    # how strongly a gripping hand keeps its direction from frame to frame
LAST = {}   # hand direction of the previous frame, cleared at the start of a clip


def hold(s, x, sh, goal, thumb, pole, a, b):
    """Hand direction for a closed grip. Scans the ways a hand can close round the pole, up to 30 degrees aslant, and
    takes the one that bends the wrist least and stays near the previous frame."""
    u = thumb.cross(V((0, 0, 1)) if abs(thumb.z) < .9 else V((1, 0, 0))).normalized()
    v = thumb.cross(u)
    prev = LAST.get(s)

    def cost(p):
        hd = ((u * math.cos(p[0]) + v * math.sin(p[0])) * math.cos(p[1]) + thumb * math.sin(p[1])).normalized()
        palm = hd.cross(thumb).normalized() * x
        wrist = goal - hd * .085 - palm * .03
        el, end, _ = two_bone(sh, wrist, pole, a, b)
        c = hd.angle((end - el).normalized()) ** 2 + 400 * (end - wrist).length_squared
        return c + (CALM * hd.angle(prev) ** 2 if prev else 0), hd
    best = min(((2 * math.pi * i / 36, t) for i in range(36) for t in (-.5, 0, .5)), key=lambda p: cost(p)[0])
    dp, dt = math.pi / 36, .25
    for _ in range(8):
        near = [(best[0] + i * dp, max(-.52, min(.52, best[1] + j * dt))) for i in (-1, 0, 1) for j in (-1, 0, 1)]
        best = min(near, key=lambda p: cost(p)[0])
        dp, dt = dp / 2, dt / 2
    LAST[s] = cost(best)[1]
    return LAST[s]


def solve(q, limbs=True):
    """Pose channels -> {bone: (head, world rotation)}, plus the worst grip error."""
    out, err = {'Root': (V(), Matrix.Identity(3))}, 0
    P, C, H = rot(*q['pr']), rot(*q['ch']), rot(*q['hd'])
    out['Pelvis'] = (HEAD['Pelvis'] + V(q['pel']), P)

    def child(name, r):
        par = BONES[name][0]
        h, m = out[par]
        out[name] = (h + m @ (HEAD[name] - HEAD[par]), r)
        return out[name][0]
    child('Spine', half(P, C)); child('Chest', C); child('Neck', half(C, H)); child('Head', H)

    d = V(q['sd']).normalized()
    ref = V(q['ref'])
    R = turn(V((0, 0, 1)), FWD, d, ref)
    origin = V(q['sp']) - d * q['gR'][0]
    out['Staff'] = (origin, R)
    if not limbs:
        return out, 0, 0

    for s, x in (('L', 1), ('R', -1)):
        on = q['lw'][0] if s == 'L' else 1
        arm, fore, hand, fing = (f'{n}.{s}' for n in ('Arm', 'Forearm', 'Hand', 'Fingers'))
        a, b = (HEAD[fore] - HEAD[arm]).length, (HEAD[hand] - HEAD[fore]).length
        grip = origin + d * (q['gL'][0] if s == 'L' else q['gR'][0])
        free = V(q['lh'])
        clav = f'Clavicle.{s}'
        base = child(clav, C)
        goal = grip.lerp(free, 1 - on)
        # the shoulder follows a far reach a little
        want = (goal - (base + C @ (HEAD[arm] - HEAD[clav]))).normalized()
        rest = (C @ (HEAD[arm] - HEAD[clav])).normalized()
        out[clav] = (base, rest.rotation_difference(want).slerp(Matrix.Identity(3).to_quaternion(), .84).to_matrix() @ C)
        sh = child(arm, C)
        pole = C @ (V(q['lp']) * (1 - on) + V((.55, .75, -.75)) * on if s == 'L' else V(q['rp']))
        # a free hand rolls with its forearm; `lt` turns the thumb on purpose, by the weight `ltw`
        el, end, hinge = two_bone(sh, goal, pole, a, b)
        el0, _, hinge0 = two_bone(HEAD[arm], HEAD[hand], V((x * .55, .75, -.75)), a, b)
        loose = turn(HEAD[hand] - HEAD[fore], hinge0, end - el, hinge) @ FWD
        loose = loose.lerp(C @ V(q['lt']).normalized(), q['ltw'][0]).normalized()
        if on > 0:
            k = on * on * (3 - 2 * on)
            thumb = Matrix.Identity(3).to_quaternion().slerp(loose.rotation_difference(d), k) @ loose
        else:
            thumb = loose
        slide = 0
        if s == 'L' and on > 0:
            # an out-of-reach left hand slides along the pole towards the right one
            span = q['gR'][0] - q['gL'][0]
            far = lambda k: (origin + d * (q['gL'][0] + span * k) - sh).length > (a + b) * .93
            if far(0):
                lo, hi = 0, .7
                for _ in range(18):
                    m = (lo + hi) / 2
                    lo, hi = (m, hi) if far(m) else (lo, m)
                slide = hi * span
        goal = goal + d * slide * on
        el, end, hinge = two_bone(sh, goal, pole, a, b)
        hd = (end - el).normalized()
        if on > 0:
            w = min(on / .6, 1)
            hd = hd.lerp(hold(s, x, sh, goal, thumb, pole, a, b), w * w * (3 - 2 * w)).normalized()
        palm = hd.cross(thumb).normalized() * x
        wrist = goal - (hd * .085 + palm * .03) * on
        el, end, hinge = two_bone(sh, wrist, pole, a, b)
        if on > .95:
            err = max(err, (end + hd * .085 + palm * .03 - goal).length)   # palm to grip, not wrist to wrist
            WRIST[s] = math.degrees(hd.angle((end - el).normalized()))
        el0, _, hinge0 = two_bone(HEAD[arm], HEAD[hand], V((x * .55, .75, -.75)), a, b)
        out[arm] = (sh, turn(HEAD[fore] - HEAD[arm], hinge0, el - sh, hinge))
        out[fore] = (el, turn(HEAD[hand] - HEAD[fore], hinge0, end - el, hinge))
        m = turn(HEAD[fing] - HEAD[hand], FWD, hd, thumb)
        out[hand] = (end, m)
        curl = 1.75 * on + q['curl'][0] * (1 - on)
        axis = m @ (HEAD[fing] - HEAD[hand]).normalized().cross(
            (HEAD[fing] - HEAD[hand]).cross(FWD).normalized() * x)
        child(fing, Matrix.Rotation(curl * .62, 3, axis) @ m)
        child(f'Tips.{s}', Matrix.Rotation(curl * 1.45, 3, axis) @ m)

    for s, x in (('L', 1), ('R', -1)):
        th, ca, fo, to = (f'{n}.{s}' for n in ('Thigh', 'Calf', 'Foot', 'Toe'))
        p, y, r = q[f'f{s}r']
        F, flat = rot(p, y, r), rot(0, y, 0)
        ankle0 = HEAD[fo]
        ground = V((ankle0.x, ankle0.y, 0))
        # tiptoe turns about the ball, a heel strike about the heel
        pivot = V((0, SOLE[p <= 0], HEAD[to].z if p > 0 else 0))
        ankle = ground + V(q[f'f{s}']) + flat @ pivot + F @ (V((0, 0, ankle0.z)) - pivot)
        hip = child(th, P)
        a, b = (HEAD[ca] - HEAD[th]).length, (HEAD[fo] - HEAD[ca]).length
        pole = half(P, flat) @ V((x * .06, -1, 0))
        kn, end, hinge = two_bone(hip, ankle, pole, a, b)
        out['_leg' + s] = (end - ankle).length
        _, _, hinge0 = two_bone(HEAD[th], HEAD[fo], V((x * .06, -1, 0)), a, b)
        out[th] = (hip, turn(HEAD[ca] - HEAD[th], hinge0, kn - hip, hinge))
        out[ca] = (kn, turn(HEAD[fo] - HEAD[ca], hinge0, end - kn, hinge))
        out[fo] = (end, F)
        child(to, half(F, flat, min(max(p, 0) * 3, 1)))
    leg = max(out.pop('_legL'), out.pop('_legR'))
    return out, err, leg


def pchip(ts, vs, t, loop, thru=()):
    """Monotone cubic: settles at extremes, flows through the keys in between, never overshoots."""
    n = len(ts)
    h = [ts[i + 1] - ts[i] for i in range(n - 1)]
    g = [(vs[i + 1] - vs[i]) / h[i] for i in range(n - 1)]

    def slope(i):
        if ts[i] in thru and 0 < i < n - 1:
            return 1.5 * (vs[i + 1] - vs[i - 1]) / (ts[i + 1] - ts[i - 1])   # a blow passes through this key
        if 0 < i < n - 1:
            a, b = g[i - 1], g[i]
        elif loop:
            a, b = g[-1], g[0]
        else:
            return 0
        return 0 if a * b <= 0 else 2 * a * b / (a + b)
    i = max(j for j in range(n - 1) if ts[j] <= t + 1e-9)
    u = (t - ts[i]) / h[i]
    return ((1 + 2 * u) * (1 - u) ** 2 * vs[i] + u * (1 - u) ** 2 * h[i] * slope(i)
            + u * u * (3 - 2 * u) * vs[i + 1] + u * u * (u - 1) * h[i] * slope(i + 1))


def tup(v):
    return tuple(v) if isinstance(v, (tuple, list)) else (v,)


def keyed(keys, loop, base=None):
    """keys: [(time, {channel: value})]. A channel left out of a key simply flows past it."""
    base = {**DEFAULT, **(base or {})}
    end = keys[-1][0]
    tracks = {}
    thru = {c: [t for t, k in keys if c in k.get('thru', ())] for c in base}
    for c, dv in base.items():
        pts = [(t, tup(k[c])) for t, k in keys if c in k]
        if not pts:
            pts = [(0, tup(dv))]
        if pts[0][0] > 0:
            pts.insert(0, (0, tup(dv)))
        if pts[-1][0] < end:
            pts.append((end, pts[0][1] if loop else tup(dv)))
        tracks[c] = pts

    def at(t):
        return {c: tuple(pchip([p[0] for p in pts], [p[1][j] for p in pts], t, loop, thru[c])
                         for j in range(len(pts[0][1]))) for c, pts in tracks.items()}
    return at


# ---------- the motions ----------

def gait(T, stance, S, lift, strike, push, width):
    def foot(ph):
        ph %= 1
        if ph < stance:
            k = ph / stance
            y = -S / 2 + S * k
            z = 0
            if k < .18:
                p = -strike * (1 - k / .18)
            else:
                u = max((k - .55) / .45, 0)
                p = push * u * u * (3 - 2 * u)
        else:
            k = (ph - stance) / (1 - stance)
            e = k * k * (3 - 2 * k)
            # leave and land at ground speed so the foot does not snap
            v = S / stance * (1 - stance)
            y = S / 2 - S * e + v * (k * (1 - k) ** 2 - k * k * (1 - k))
            z = lift * math.sin(math.pi * k) ** 1.5
            p = push * (1 - e) ** 2 - strike * e ** 3
        return (0, y, z), p
    return foot


def walk(t, T=1.0):
    a = 2 * math.pi * t / T
    f = gait(T, .62, .66, .07, .32, .62, 0)
    (_, yl, zl), pl = f(t / T)
    (_, yr, zr), pr = f(t / T + .5)
    q = {k: tup(v) for k, v in DEFAULT.items()}
    s, c = math.sin(a), math.cos(a)
    q.update(fL=(-.035, yl, zl), fLr=(pl, .06, 0), fR=(.035, yr, zr), fRr=(pr, -.06, 0),
             pel=(.018 * math.sin(a - .3), 0, -.045 - .018 * math.cos(2 * a - .5)),
             pr=(.03, -.10 * c, -.035 * s), ch=(.055, .09 * c, .02 * s), hd=(.01, .02 * c, 0),
             sp=(-.33, -.17 - .05 * c, 1.04 + .012 * math.cos(2 * a - .9)), sd=(-.05, -.12 + .035 * c, 1), gR=(-.12,),
             lh=(.29 - .03 * abs(c), -.02 + .20 * c, .90 + .035 * c * c), curl=(.9,), lp=(.18, 1, -.35))
    return q


def arm_swing(q, s, shoulder, elbow, out=.16, across=.0):
    """Hand and elbow of an arm that swings from the shoulder with a bent elbow. shoulder: angle of the upper arm, > 0 behind the
    body; elbow: how far it is bent; out: the upper arm away from the body; across: the forearm towards the middle.
    Returns wrist, direction of the forearm, and the way the elbow points, as `solve` wants it."""
    x = 1 if s == 'L' else -1
    ch, C = solve(q, False)[0]['Chest']
    lean = Matrix.Rotation(q['ch'][1], 3, 'Z')                    # the arms swing upright, however far the chest leans
    sh = ch + C @ (HEAD['Arm.' + s] - HEAD['Chest'])
    up = lean @ V((x * out, math.sin(shoulder), -math.cos(shoulder))).normalized()
    a = shoulder - elbow
    fore = lean @ V((-x * across, math.sin(a), -math.cos(a))).normalized()
    el = sh + up * (HEAD['Forearm.' + s] - HEAD['Arm.' + s]).length
    hand = el + fore * (HEAD['Hand.' + s] - HEAD['Forearm.' + s]).length
    return hand, fore, C.transposed() @ (el - (sh + hand) / 2)


def run(t, T=.66):
    a = 2 * math.pi * t / T
    f = gait(T, .36, .78, .24, .10, .85, 0)
    (_, yl, zl), pl = f(t / T)
    (_, yr, zr), pr = f(t / T + .5)
    q = {k: tup(v) for k, v in DEFAULT.items()}
    s, c = math.sin(a), math.cos(a)
    q.update(fL=(-.055, yl + .06, zl), fLr=(pl, 0, 0), fR=(.055, yr + .06, zr), fRr=(pr, 0, 0),
             pel=(.012 * s, 0, -.09 - .035 * math.cos(2 * a - 2.0)),
             pr=(.15, -.16 * c, -.04 * s), ch=(.25, .16 * c, .02 * s), hd=(.06, .02 * c, 0),
             sp=(-.33, -.12 - .07 * c, 1.0 + .02 * math.cos(2 * a - 2.4)), sd=(.10, -.93, .42), ref=(0, -.4, -1), gR=(-.05,), curl=(1.75,))
    # elbow behind and hand at the hip, then elbow at the ribs and hand before the chest
    k = .5 + .5 * math.cos(a - .15)
    lh, _, lp = arm_swing(q, 'L', -.42 + 1.30 * k, 1.75 + .27 * k, out=.22 + .20 * k, across=.42 * (1 - k) ** 1.5 - .20 * k)
    q.update(lh=tuple(lh), lp=tuple(lp))
    return q


STAND = {}
# the ferrule points at the threat, the lantern stays behind her, and the face is clear of the pole
GUARD = dict(pel=(.0, .03, -.085), pr=(.03, -.45, 0), ch=(.07, -.55, 0), hd=(.04, -.08, 0),
             sp=(-.27, .05, 1.06), sd=(-.12, .92, .30), ref=(0, -1, .5), gR=.12, gL=-.32, lw=1, rp=(.2, .6, -1),
             fL=(.0, -.27, 0), fLr=(0, .05, 0), fR=(-.07, .25, 0), fRr=(0, -.75, 0))
HOOKUP = dict(pel=(0, -.06, .035), pr=(-.04, .05, 0), ch=(-.13, .10, 0), hd=(-.42, .02, 0),
              sp=(-.10, -.30, 1.30), sd=(.03, -.30, 1), gR=-.35, gL=-.72, lw=1,
              fL=(.02, -.10, 0), fLr=(.42, .1, 0), fR=(-.02, .06, 0), fRr=(.5, -.2, 0))
KNEEL = dict(pel=(0, .03, -.533), pr=(.10, .05, 0), ch=(.38, .12, 0), hd=(.50, .10, 0),
             sp=(-.36, -.22, 1.015), sd=(-.03, -.02, 1), gR=0, lh=(.12, -.43, .62), curl=1.1,
             fL=(.03, -.30, 0), fLr=(0, .1, 0), fR=(-.03, .47, 0), fRr=(1.25, -.05, 0))


def mix(a, **b):
    return {**a, **b}


CLIPS = {
    # name: (function of time, seconds, loop, notes)
    'Idle': (keyed([
        (0, dict(pel=(-.015, 0, -.02), ch=(.015, 0, 0), hd=(.02, 0, 0), sp=(-.36, -.14, 1.03), lh=(.27, -.03, .87))),
        (1.1, dict(ch=(-.012, .02, .012), hd=(-.01, .16, 0), lh=(.275, -.035, .878))),
        (2.0, dict(pel=(.02, 0, -.024), ch=(.018, .03, -.01), hd=(.02, .18, 0), lh=(.27, -.03, .868))),
        (3.0, dict(ch=(-.012, .0, -.012), hd=(-.01, -.10, 0), lh=(.275, -.035, .878))),
        (4.0, dict(pel=(-.015, 0, -.02), ch=(.015, 0, 0), hd=(.02, 0, 0), sp=(-.36, -.14, 1.03), lh=(.27, -.03, .87)))],
        True), 4.0, True, {}),
    'Walk': (walk, 1.0, True, dict(speed=round(.66 / .62, 3))),
    'Run': (run, .66, True, dict(speed=round(.78 / (.36 * .66), 3))),
    'LightLamp': (keyed([
        (0, STAND),
        (.45, dict(pel=(0, .02, -.07), pr=(.03, 0, 0), ch=(.08, -.05, 0), hd=(-.12, 0, 0), sp=(-.25, -.28, 1.05),
                   sd=(.02, -.12, 1), gR=-.12, gL=-.45, lw=1, fL=(.02, -.05, 0), fLr=(0, .1, 0), fR=(-.02, .03, 0), fRr=(0, -.2, 0))),
        (1.05, HOOKUP),
        (1.35, mix(HOOKUP, sp=(-.07, -.31, 1.33), sd=(.09, -.31, 1))),
        (1.65, mix(HOOKUP, sp=(-.11, -.30, 1.30), sd=(-.02, -.29, 1))),
        (2.05, mix(HOOKUP, pel=(0, -.05, .03), sp=(-.10, -.30, 1.30))),
        (2.6, dict(pel=(0, .01, -.05), ch=(.05, 0, 0), hd=(-.20, 0, 0), sp=(-.27, -.26, 1.06), sd=(.01, -.10, 1), gR=-.10,
                   gL=-.42, lw=1, fL=(.02, -.04, 0), fLr=(0, .12, 0), fR=(-.02, .02, 0), fRr=(0, -.17, 0))),
        (3.2, STAND)], False), 3.2, False, dict(events=dict(ignite=1.35))),
    'PoleGuard': (keyed([
        (0, GUARD),
        (1.0, mix(GUARD, pel=(.012, .02, -.145), ch=(.115, -.53, .01), sp=(-.235, -.105, 1.035))),
        (2.0, GUARD)], True, GUARD), 2.0, True, {}),
    # The pole is drawn back past the hip, then shot through the left hand like a cue. Hips, chest and hands have their
    # own key times; the front foot lands as the ferrule arrives.
    'PoleThrust': (keyed([
        (0, GUARD),
        (.24, dict(pel=(-.03, .13, -.13), pr=(-.02, -.72, 0), fL=(0, -.27, 0), fLr=(0, .05, 0), fRr=(0, -.75, 0))),
        (.29, dict(ch=(-.04, -.92, .04), hd=(.02, -.06, 0), fL=(0, -.30, .03))),
        (.33, dict(sp=(-.34, .27, 1.05), sd=(-.05, .98, .12), gL=-.50, fL=(0, -.40, .09), fLr=(-.25, .05, 0))),
        (.44, dict(pel=(.02, -.20, -.21), pr=(.12, -.22, 0), fL=(0, -.62, 0), fLr=(0, .03, 0), fRr=(.30, -.62, 0))),
        (.47, dict(ch=(.24, .10, 0), sp=(-.17, -.56, 1.13), sd=(-.03, 1, .03), gL=-.06)),
        (.54, dict(pel=(.02, -.26, -.235), pr=(.14, -.16, 0), fRr=(.45, -.58, 0))),
        (.66, dict(pel=(.02, -.265, -.235), pr=(.14, -.16, 0), ch=(.25, .13, 0), hd=(.03, -.03, 0), sp=(-.17, -.57, 1.12),
                   sd=(-.03, 1, .035), gL=-.06, fL=(0, -.62, 0), fRr=(.45, -.58, 0))),
        (.86, dict(pel=(0, -.08, -.15), sp=(-.25, -.06, 1.08), gL=-.30, fL=(0, -.48, .06), fLr=(.15, .04, 0))),
        (1.0, dict(fL=(0, -.27, 0), fLr=(0, .05, 0))),
        (1.2, GUARD)], False, GUARD), 1.2, False, dict(events=dict(hit=.45, recovery=.66))),
    'PoleSweep': (keyed([
        (0, GUARD),
        (.38, mix(GUARD, pel=(-.03, .07, -.17), pr=(.03, -.75, 0), ch=(.05, -1.15, 0), hd=(.05, -.25, 0), sp=(-.33, -.02, 1.02),
                  sd=(.72, .62, .32), gL=-.42)),
        (.56, mix(GUARD, pel=(.01, -.05, -.20), pr=(.08, -.15, 0), ch=(.14, -.10, 0), hd=(.05, -.05, 0), sp=(-.12, -.33, 1.05),
                  sd=(-.10, .97, .20), gL=-.36, thru=('sd', 'sp'))),
        (.72, mix(GUARD, pel=(.03, -.08, -.19), pr=(.06, .30, 0), ch=(.12, .70, 0), hd=(.05, .20, 0), sp=(.10, -.33, 1.05),
                  sd=(-.86, .45, .22), gL=-.36, fRr=(.3, -.35, 0))),
        (.9, mix(GUARD, pel=(.03, -.07, -.18), pr=(.05, .34, 0), ch=(.10, .78, 0), hd=(.05, .22, 0), sp=(.12, -.31, 1.05),
                 sd=(-.90, .38, .24), gL=-.36, fRr=(.3, -.35, 0))),
        (1.5, GUARD)], False, GUARD), 1.5, False, dict(events=dict(hit=.56, recovery=.9))),
    # the blow turns the chest first, the left hand is thrown off the pole, two steps back catch her
    'Stagger': (keyed([
        (0, GUARD),
        (.07, dict(ch=(-.34, -.14, -.17), hd=(.20, -.02, -.14), pel=(-.02, .09, -.12), sp=(-.29, .08, 1.10), sd=(-.24, .80, .50), lw=.9,
                   fR=(-.07, .25, 0), fRr=(.2, -.75, 0), lh=(.36, -.20, 1.20))),
        (.18, dict(pel=(-.04, .19, -.13), pr=(-.10, -.30, -.07), ch=(-.38, -.10, -.20), hd=(-.10, .05, -.16), lw=.25, lh=(.52, .02, 1.26), curl=.3,
                   fR=(-.08, .42, .08), sp=(-.36, .14, 1.16), sd=(-.46, .52, .72))),
        (.29, dict(lw=0, fR=(-.09, .56, 0), fRr=(0, -.75, 0), fL=(0, -.27, 0), fLr=(.30, .05, 0))),
        (.36, dict(pel=(-.03, .27, -.24), pr=(.05, -.40, -.05), ch=(.18, -.40, -.09), hd=(.28, -.10, -.04), sp=(-.32, .19, 1.0), sd=(-.12, .86, .46),
                   lh=(.47, .20, 1.0), fL=(0, -.14, .06), fLr=(.45, .05, 0))),
        (.48, dict(fL=(0, .02, 0), fLr=(0, .05, 0))),
        (.62, dict(pel=(-.01, .29, -.21), ch=(.22, -.46, -.04), hd=(.24, -.12, 0), sp=(-.29, .22, 1.0), sd=(-.15, .85, .44), lw=0, lh=(.36, .12, .96), curl=.8,
                   fL=(0, .02, 0))),
        (.80, dict(pel=(-.01, .24, -.18), hd=(.04, -.10, 0), lw=.5, fL=(0, .02, 0), fR=(-.09, .56, 0), fRr=(.15, -.75, 0))),
        (.92, dict(fL=(0, -.14, .06), lw=1)),
        (1.04, dict(pel=(0, .14, -.13), fL=(0, -.27, 0), fR=(-.09, .56, 0), fRr=(.35, -.75, 0), sp=(-.27, .12, 1.04), sd=(-.13, .90, .34))),
        (1.18, dict(fR=(-.08, .40, .06))),
        (1.30, dict(fR=(-.07, .25, 0))),
        (1.45, GUARD)], False, GUARD), 1.45, False, {}),
    'KneelRepair': (keyed([
        (0, KNEEL),
        (.4, mix(KNEEL, lh=(.07, -.45, .60), ch=(.40, .10, 0))),
        (.8, mix(KNEEL, lh=(.14, -.43, .645), ch=(.38, .13, 0))),
        (1.2, mix(KNEEL, lh=(.07, -.45, .60), ch=(.40, .10, 0))),
        (1.7, mix(KNEEL, lh=(.17, -.38, .68), ch=(.33, .12, 0), hd=(.42, .18, .08))),
        (2.3, mix(KNEEL, lh=(.17, -.38, .68), ch=(.33, .12, 0), hd=(.44, .02, -.08))),
        (3.0, KNEEL)], True, KNEEL), 3.0, True, {}),
    'Greet': (keyed([
        (0, STAND),
        (.40, dict(lh=(.36, -.20, 1.50), curl=.12, lp=(.5, .25, -1), lt=(-1, -.2, 0), ltw=1, ch=(0, .10, -.03), hd=(-.05, .08, .06), pel=(-.02, 0, -.015))),
        (.62, dict(lh=(.45, -.18, 1.47), curl=.08, hd=(-.05, .10, .08))),
        (.84, dict(lh=(.33, -.20, 1.51), curl=.08, hd=(-.05, .08, .06))),
        (1.06, dict(lh=(.45, -.18, 1.47), curl=.08, lp=(.5, .25, -1), lt=(-1, -.2, 0), ltw=1, ch=(0, .10, -.03), hd=(-.05, .10, .08), pel=(-.02, 0, -.015))),
        (1.45, dict(lh=(.33, -.18, 1.08), ltw=.2, curl=.4, ch=(.12, .05, 0), hd=(.22, .04, 0))),
        (2.0, STAND)], False), 2.0, False, {}),
}


def swing(at, T, loop):
    """The lantern as a damped pendulum hung from the crook. Loops are run in until they repeat."""
    sub, L, g, damp = 8, .16, 9.81, 2.6
    dt = 1 / (FPS * sub)
    n = round(T * FPS)

    def hook(t):
        o, R = solve(at(min(max(t, 0), T)), False)[0]['Staff']
        return o + R @ V((0, -CROOK, TIP))
    pts = [hook(i * T / (n * sub)) for i in range(n * sub + 1)]
    pos = pts[0] + V((0, 0, -L))
    vel = V()
    dirs = []
    for rnd in range(8 if loop else 1):
        dirs = [(pos - pts[0]).normalized()]
        for i in range(1, n * sub + 1):
            hv = (pts[i] - pts[i - 1]) / dt
            vel += (V((0, 0, -g)) - (vel - hv) * damp) * dt
            new = pos + vel * dt
            arm = (new - pts[i]).normalized()
            # a lantern on a short chain, not a flail
            down = V((0, 0, -1))
            ang = arm.angle(down)
            if ang > 1.0:
                arm = down.slerp(arm, 1.0 / ang)
            new = pts[i] + arm * L
            vel = (new - pos) / dt
            pos = new
            if i % sub == 0:
                dirs.append(arm.copy())
    if loop:
        dirs[-1] = dirs[0]
    return dirs


# ---------- the body ----------

class Body:
    def __init__(self):
        self.v, self.f, self.w, self.m = [], [], [], []
        self.shapes = {n: {} for n in expression.SHAPES}   # {shape: {vertex: how far it moves}}

    def loft(self, rings, mat, cap=True):
        """rings: [(centre, axis a, axis b, weights or function(vertex) -> weights)]"""
        N = 20
        start = len(self.v)
        for c, a, b, w in rings:
            for i in range(N):
                t = 2 * math.pi * i / N
                p = V(c) + V(a) * math.cos(t) + V(b) * math.sin(t)
                self.v.append(p); self.w.append(w(p) if callable(w) else w)
        for r in range(len(rings) - 1):
            for i in range(N):
                j = (i + 1) % N
                self.f.append((start + r * N + i, start + r * N + j, start + (r + 1) * N + j, start + (r + 1) * N + i))
                self.m.append(mat)
        if cap:
            for r in (0, len(rings) - 1):
                f = [start + r * N + i for i in range(N)]
                self.f.append(tuple(f if r else reversed(f))); self.m.append(mat)

    def stack(self, rows, mat, w, cap=True):
        """Upright shape: rows of (z, half width, half depth, y)"""
        self.loft([((0, y, z), (a, 0, 0), (0, b, 0), w) for z, a, b, y in rows], mat, cap)

    def tube(self, path, radii, ws, mat, squash=1.0):
        rings = []
        for i, p in enumerate(path):
            d = (V(path[min(i + 1, len(path) - 1)]) - V(path[max(i - 1, 0)])).normalized()
            ref = V((0, 1, 0)) if abs(d.y) < .8 else V((0, 0, 1))
            a = d.cross(ref).normalized()
            rings.append((p, a * radii[i], d.cross(a) * radii[i] * squash, ws[i]))
        self.loft(rings, mat)

    def ball(self, c, r, w, mat, rows=9):
        r = V(r) if isinstance(r, tuple) else V((r, r, r))
        rings = []
        for i in range(rows):
            t = math.pi * (i + .02) / (rows - 1 + .04)
            k = max(math.sin(t), .02)
            rings.append((V(c) + V((0, 0, -math.cos(t) * r.z)), (r.x * k, 0, 0), (0, r.y * k, 0), w))
        self.loft(rings, mat)


class Props(dress.Painted, Body):
    """The same shapes, on the painted picture of the clothes."""


MATS = {
    'coat': ('A8492B', .85, 0), 'lining': ('5E2A1E', .9, 0), 'scarf': ('1F6F73', .9, 0), 'trouser': ('D8C9A6', .9, 0),
    'boot': ('3A2C25', .6, 0), 'skin': ('E2A684', .6, 0), 'hair': ('4B4F58', .6, 0), 'hat': ('2E3B45', .85, 0),
    'glove': ('6B4A32', .7, 0), 'wood': ('7A5634', .7, 0), 'brass': ('C79A45', .3, .9), 'iron': ('4A4D52', .45, .8),
    'eye': ('241C1E', .4, 0), 'white': ('F1ECE4', .4, 0), 'iris': ('4E8A5E', .3, 0), 'irisin': ('A6D08A', .3, 0), 'irisdk': ('24452F', .3, 0), 'shine': ('FFFFFF', .3, 0), 'scleradk': ('A9A5A8', .5, 0), 'freckle': ('A9683F', .7, 0), 'hairlt': ('5F646F', .6, 0), 'glow': ('FFC766', .4, 0), 'lip': ('8E4A3E', .6, 0), 'lipin': ('C98872', .6, 0), 'crease': ('A06A4C', .7, 0), 'brow': ('33363E', .7, 0),
    'hairin': ('3B3F48', .7, 0), 'lid': ('E2A684', .6, 0), 'mouth': ('5A2422', .8, 0),
}


def torso_w(p):
    z = p.z
    marks = [('Pelvis', .95), ('Spine', 1.1), ('Chest', 1.27)]
    if z <= marks[0][1]:
        return {'Pelvis': 1}
    for (a, za), (b, zb) in zip(marks, marks[1:]):
        if z <= zb:
            k = (z - za) / (zb - za)
            return {a: 1 - k, b: k}
    return {'Chest': 1}


def skirt_w(p):
    k = min(max((.95 - p.z) / .16, 0), 1) * .94
    l = min(max(p.x / .11 * .5 + .5, 0), 1)
    return {'Pelvis': 1 - k, 'Thigh.L': k * l, 'Thigh.R': k * (1 - l)}


def eye_shape(p, wide, tall, tilt, shift):
    """Reshape the round eye opening of the base: scale about its middle, raise the outer corner, move it sideways."""
    side, u, v = math.copysign(1, p.x), abs(p.x) - .0445, p.z - 1.595
    k = min(max((2.3 - math.hypot(u / .020, v / .0155)) / 1.3, 0), 1) * min(max((.0 - p.y) / .04, 0), 1)
    k = k * k * (3 - 2 * k)
    return V((p.x + side * k * (shift + u * (wide - 1)), p.y, p.z + k * (v * (tall - 1) + tilt * u)))


class Features:
    """Flat painted shapes that lie on the skin or on the eyeball: eyes, brows, lips. Used by both characters."""

    def __init__(self, b, h, hit):
        self.b, self.h, self.cast, self.ball = b, h, hit, None

    def shape(self, name, s0, s1, to):
        """Vertices s0 to s1 go to to(v) in the shape `name`."""
        for i in range(s0, s1):
            expression.add(self.b, name, i, to(self.b.v[i]) - self.b.v[i])

    def slide(self, v, x, z):
        """The place (x, z) on the skin, as far in front of it as v is now."""
        a, c = self.hit('Skin', v.x, v.z), self.hit('Skin', x, z)
        return V((x, v.y + (c.y - a.y if a and c else 0), z))

    def brow(self, x, pts, widths, lift=.0009):
        s0 = len(self.b.v)
        self.stroke(pts, widths, lift, 'brow', x=x)
        a, c = pts[0][0], pts[-1][0]
        far = lambda v: min(max((abs(v.x) - a) / (c - a), 0), 1)  # noqa: E731
        self.shape('Stern', s0, len(self.b.v), lambda v: self.slide(v, v.x - x * .0016 * (1 - far(v)), v.z - .0058 * (1 - far(v)) ** 1.3 + .0008 * far(v)))
        self.shape('Raise', s0, len(self.b.v), lambda v: self.slide(v, v.x, v.z + .0050 - .0018 * far(v)))
        self.shape('Smile', s0, len(self.b.v), lambda v: self.slide(v, v.x, v.z + .0014))

    def mouth(self, z, sides, wide, low=.0098):
        """The line of the lips and, waiting behind it, an open mouth. sides: {1 or -1: (points, widths)}."""
        def corner(v, up, out):
            k = min(abs(v.x) / wide, 1.1)
            return self.slide(v, v.x * (1 + out * k), v.z + up * k ** 1.6)

        def front(x, z, lift):   # clear of the lips and the chin of the base, which bulge
            ys = [p.y for p in (self.hit('Skin', x + i * .002, z + j * .002) for i in (-1, 0, 1) for j in (-2, -1, 0, 1, 2)) if p]
            return V((x, min(ys) - lift, z))

        def rim(q, w=.86):
            return math.sqrt(max(1 - (q / (wide * w)) ** 2, 0))
        s0 = len(self.b.v)
        self.patch(-wide * .86, wide * .86, lambda q: z - .0005, lambda q: z + .0004, .0008, 'mouth', cols=14, rows=4)
        self.shape('Open', s0, len(self.b.v), lambda v: front(v.x * .94, z + .0008 - (z + .0004 - v.z) / .0009 * low * rim(v.x), .0004))
        s0 = len(self.b.v)
        self.patch(-wide * .86, wide * .86, lambda q: z - .0005, lambda q: z + .0002, .0011, 'lip', cols=14, rows=1)
        self.shape('Open', s0, len(self.b.v), lambda v: front(v.x * .94, z + .0008 - low * rim(v.x) + (v.z - z) * 1.4, .0010))
        s0 = len(self.b.v)
        for x, (pts, widths) in sides.items():
            self.stroke(pts, widths, .0014, 'lip', 14, 4, x)
        end = len(self.b.v)
        self.shape('Smile', s0, end, lambda v: corner(v, .0056, .20))
        self.shape('Stern', s0, end, lambda v: corner(v, -.0026, -.04))
        self.shape('Open', s0, end, lambda v: front(v.x * .94, v.z + .0008, .0012))

    def lower_lip(self, *patch):
        s0 = len(self.b.v)
        self.patch(*patch, .0004, 'lipin', cols=8, rows=1)
        self.shape('Open', s0, len(self.b.v), lambda v: self.slide(v, v.x, v.z - .0088))

    def hit(self, on, x, z):
        return V((x, self.ball(x, z), z)) if on == 'Ball' else self.cast(on, x, z)

    def seam(self):
        """Height of the crease between the lips of the base."""
        ys = [(self.hit('Skin', .004, z).y - self.hit('Skin', .004, z + .001).y, z) for z in (1.505 + i * .0005 for i in range(80))
              if self.hit('Skin', .004, z)]
        return max(ys)[1]

    def patch(self, x0, x1, lo, hi, lift, mat, on='Skin', cols=14, rows=3):
        """Fill between the curves lo(x) and hi(x), laid on the surface `on`."""
        b, s0, last = self.b, len(self.b.v), None
        for i in range(cols + 1):
            x = (x0 + x1) / 2 - (x1 - x0) / 2 * math.cos(math.pi * i / cols)
            a, c = lo(x), hi(x)
            c = max(a, c)
            for j in range(rows + 1):
                z = a + (c - a) * j / rows
                p = self.hit(on, x, z)
                y = p.y if p else last
                if y is None:
                    y = next(q.y for q in (self.hit(on, x + (x1 - x0) * k / 40, z) for k in range(40)) if q)
                last = y
                b.v.append(V((x, y - lift, z))); b.w.append(self.h)
        n = rows + 1
        for i in range(cols):
            for j in range(rows):
                q = s0 + i * n + j
                b.f.append((q, q + n, q + n + 1, q + 1)); b.m.append(mat)

    def oval(self, cx, cz, rx, rz, lift, mat, on='Skin', lo=None, hi=None, cols=14, rows=3):
        def e(x):
            return rz * math.sqrt(max(1 - ((x - cx) / rx) ** 2, 0))
        self.patch(cx - rx, cx + rx, lambda x: max(cz - e(x), lo(x) if lo else -9), lambda x: min(cz + e(x), hi(x) if hi else 9), lift, mat, on, cols, rows)

    def stroke(self, pts, widths, lift, mat, cols=14, rows=2, x=1):
        """A tapering line given by (|x|, z) points on the skin; widths are full heights."""
        xs, zs = [p[0] for p in pts], [p[1] for p in pts]

        def at(v):
            return lambda q: pchip(xs, v, min(max(x * q, xs[0]), xs[-1]), False)
        mid, wid = at(zs), at(widths)
        self.patch(x * xs[0], x * xs[-1], lambda q: mid(q) - wid(q) / 2, lambda q: mid(q) + wid(q) / 2, lift, mat, 'Skin', cols, rows)

    def opening(self, x):
        """Lower and upper edge of the eye as functions of |x|, smoothed, with the two corners."""
        def seen(u, z):
            e, k = self.hit('Eye', x * u, z), self.hit('Skin', x * u, z)
            return e and (not k or e.y < k.y)
        us, lo, hi = [], [], []
        for i in range(30, 150):
            col = [1.575 + j * .0004 for j in range(100) if seen(i / 2000, 1.575 + j * .0004)]
            if col:
                us.append(i / 2000); lo.append(col[0]); hi.append(col[-1])
        keep = [0, *range(4, len(us) - 4, 5), len(us) - 1]

        def curve(v):
            ks, vs = [us[i] for i in keep], [sum(v[max(i - 2, 0):i + 3]) / len(v[max(i - 2, 0):i + 3]) for i in keep]
            return lambda q: pchip(ks, vs, min(max(x * q, ks[0]), ks[-1]), False)
        return us[0], us[-1], curve(lo), curve(hi)

    def eye(self, x, o):
        """One eye in layers, back to front: lid shadow, iris (rim, body, light below, shade above), pupil, two lights, lids, lashes."""
        a, c, lo, hi0 = self.opening(x)
        w, mz = c - a, (lo(x * (a + c) / 2) + hi0(x * (a + c) / 2)) / 2
        # the eyeball of the base has folds; a smooth, slightly hollow surface just before it carries the paint and holds the gaze from the side
        base = [(1, u - (a + c) / 2, z - mz) for u in (a + w * i / 12 for i in range(1, 12)) for z in (mz + j * .0015 for j in range(-7, 8)) if lo(x * u) < z < hi0(x * u)]
        base = [(i, u, z, u * u, z * z, u * z) for i, u, z in base]
        ys = [self.cast('Eye', x * (q[1] + (a + c) / 2), q[2] + mz).y for q in base]
        k = np.linalg.lstsq(np.array(base), np.array(ys), rcond=None)[0]
        fit = lambda u, z: float(k @ np.array((1, u, z, u * u, z * z, u * z)))
        near = max(fit(q[1], q[2]) - y for q, y in zip(base, ys)) + .0014
        self.ball = lambda q, z: fit(x * q - (a + c) / 2, z - mz) - near

        def hi(q):   # the upper lid may rest lower than the opening
            return hi0(q) - o['rest'] * math.sin(math.pi * min(max((x * q - a) / w, 0), 1))
        cx, cz = x * ((a + c) / 2 + o['gaze']), (lo(x * (a + c) / 2) + hi(x * (a + c) / 2)) / 2 + o['lift']
        rx, rz = o['iris']
        E, X = 'Ball', dict(lo=lambda q: lo(q) - .0006, hi=lambda q: hi(q) + .0006, rows=6)
        line = o['line']
        self.patch(x * (a - .001), x * (c + .001), lambda q: lo(q) - .001, lambda q: hi(q) + .001, 0, 'white', E, 16, 6)
        self.patch(x * a, x * c, lambda q: max(hi(q) - .0042, lo(q)), hi, .0005, 'scleradk', E, 14, 2)
        self.oval(cx, cz, rx, rz, .0009, line, E, **X)
        self.oval(cx, cz, rx * .90, rz * .92, .0013, 'iris', E, **X)
        self.oval(cx, cz - rz * .40, rx * .70, rz * .46, .0017, 'irisin', E, **X)
        self.patch(cx - rx * .88, cx + rx * .88, lambda q: min(cz + rz * (.30 + .30 * ((q - cx) / rx) ** 2), hi(q)),
                   lambda q: min(cz + rz * .92 * math.sqrt(max(1 - ((q - cx) / rx / .90) ** 2, 0)), hi(q) + .0006), .0021, 'irisdk', E)
        self.oval(cx, cz + rz * .02, rx * .40, rz * .42, .0025, line, E, **X)
        # both lights sit on the same side in both eyes: there is one sun
        self.oval(cx - rx * .36, cz + rz * .36, rx * .27, rz * .25, .0030, 'shine', E, cols=10, rows=2)
        self.oval(cx + rx * .34, cz - rz * .42, rx * .13, rz * .12, .0030, 'shine', E, cols=8, rows=2)
        # the lid waits behind the lash line and comes down to just above the lower one
        shut = lambda q: lo(q) + .0010  # noqa: E731

        def before(q, z):   # in front of all the paint on the eye and of the rim below it
            ys = [p.y for p in (self.hit('Skin', q, z - d) for d in (.0015, .003)) if p]
            return min([self.hit('Ball', q, z).y - .0040] + [y - .0006 for y in ys])
        s0 = len(self.b.v)
        self.patch(x * (a - .0012), x * (c + .0012), lambda q: hi(q) + .0002, lambda q: hi(q) + .0016, .0004, 'lid', E, 16, 4)

        def fall(v):
            k = (hi(v.x) + .0016 - v.z) / .0014
            z = hi(v.x) + .0030 + (shut(v.x) - hi(v.x) - .0030) * k
            return V((v.x, before(v.x, z), z))
        self.shape('Blink', s0, len(self.b.v), fall)
        narrow = lambda s0, s1, to: [self.shape(n, s0, s1, lambda v, k=k: v.lerp(to(v), k)) for n, k in (('Smile', .30), ('Stern', .18))]  # noqa: E731
        narrow(s0, len(self.b.v), fall)

        # lids: hung in front of the skin at the rim, so that they also read from the side
        def rim(q, z):
            ys = [p.y for p in (self.hit('Skin', q, z + d) for d in (.0015, .003, .0045)) if p]
            return min(ys) if ys else self.hit('Ball', q, z).y - .006
        b, h, N = self.b, self.h, 16
        out, up = o['wing']
        rows = []
        for i in range(N + 1):
            t = i / N
            u = a - .0008 + (w + .0008 + out) * t
            over = max(u - c, 0) / out if out else 0
            q = x * min(u, c)
            z = hi(q) + over * over * up + over * up * .35
            th = pchip([0, .2, .55, .82, 1], o['lid'], t, False)
            y = rim(q, hi(q)) - .0012 + over * .0035
            rows.append([V((x * u, y + .0014, z - .0007)), V((x * u, y, z + th * .35)), V((x * u, y + .0002, z + th)), V((x * u, y + .0022, z + th + .0002))])
        s0 = lashes = len(b.v)
        for r in rows:
            b.v += r; b.w += [h] * 4
        for i in range(N):
            for j in range(3):
                q = s0 + i * 4 + j
                b.f.append((q, q + 4, q + 5, q + 1)); b.m.append(line)
        # lashes: short wedges that leave the lid near the outer corner
        for t, ln, dx in o['lash']:
            i = round(t * N)
            p0, p1, r2 = rows[i - 1][2], rows[min(i + 1, N)][2], rows[i][1]
            tip = r2 + V((x * dx, -.0015, ln))
            s0 = len(b.v)
            b.v += [p0, p1, tip, r2 + V((0, -.0012, 0))]; b.w += [h] * 4
            b.f += [(s0, s0 + 3, s0 + 2), (s0 + 3, s0 + 1, s0 + 2)]; b.m += [line] * 2

        def drop(v):
            q = x * min(max(x * v.x, a), c)
            z = shut(q)
            return v + V((0, before(q, z) - .0008 - (rim(q, hi(q)) - .0012), z - hi(q)))
        self.shape('Blink', lashes, len(b.v), drop)
        narrow(lashes, len(b.v), drop)

        def under(u):
            return lo(x * u)
        us = [c - w * k for k in (.62, .45, .28, .12, .0)]
        s0 = len(b.v)
        for u, th in zip(us, (.0001, .0006, .0010, .0011, .0004)):
            z = under(u)
            p = self.hit('Skin', x * u, z - .0022)
            y = (p.y if p else rim(x * u, z)) - .0006
            b.v += [V((x * u, y, z - .0002)), V((x * u, y, z - .0002 - th))]; b.w += [h] * 2
        for i in range(4):
            q = s0 + i * 2
            b.f.append((q, q + 2, q + 3, q + 1)); b.m.append(o['under'])
        # the fold above the lid
        n, s0 = [a + w * k for k in (.12, .35, .62, .88, 1.05)], len(b.v)
        self.stroke([(u, hi(x * u) + o['fold'] + pchip([0, .5, 1], [-.001, 0, -.0004], (u - a) / w if u < c else 1, False)) for u in n],
                    [.0002, .0008, .0010, .0008, .0002], .0004, o['crease'], x=x)
        self.shape('Blink', s0, len(b.v), lambda v: self.slide(v, v.x, v.z - .0022))
        self.shape('Raise', s0, len(b.v), lambda v: self.slide(v, v.x, v.z + .0012))


def older(p):
    """The base is a youth. A longer lower face, narrower and level eyes, a firmer nose bridge, a broader chin."""
    p = eye_shape(p, 1.10, .86, .03, -.0025)
    d = p.z - 1.597
    if d < -.018:
        d = -.018 + (d + .018) * 1.13
    k = min(max((-.045 - d) / .045, 0), 1)
    p.x *= 1 + .16 * k * k * (3 - 2 * k)
    if p.y < -.07:
        p.y -= .0035 * math.exp(-(p.x / .007) ** 2 - ((p.z - 1.580) / .016) ** 2)
    p.x *= .97
    p.z = 1.597 + d
    return p


class Hair:
    """Hair laid on an egg around the skull. A place is (turn, fall, lift): turn in degrees from the face, + to her left;
    fall in degrees from 90 at the crown through 0 at the widest line, below it straight down (1 degree is 2 mm); lift in mm."""

    def __init__(self, b, w, size=(.102, .112, .108, .115), mid=(0, .010, 1.655), draw=.30):
        self.b, self.w, self.size, self.mid, self.draw = b, w, size, V(mid), draw

    def at(self, turn, fall, lift=0.0):
        rx, front, back, up = self.size
        t, s = math.radians(turn), math.radians(fall)
        c = V((math.sin(t), -math.cos(t), 0))
        r = 1 / math.hypot(c.x / rx, c.y / (front if c.y < 0 else back))
        if fall > 0:
            return self.mid + c * math.cos(s) * (r + lift / 1000) + V((0, 0, math.sin(s) * (up + lift / 1000)))
        return self.mid + c * (r * (1 - self.draw * (-s * up / .15) ** 2) + lift / 1000) + V((0, 0, s * up))

    def cap(self, rim, mat, lift=1.0, N=40, R=7):
        """One closed mass down to the hairline; nothing of the scalp can show between the clumps. rim: [(turn, fall)] of one half."""
        s0 = len(self.b.v)
        for r in range(R + 2):
            for i in range(N):
                a = 360 * i / N
                q = min(a, 360 - a)
                (a0, f0), (a1, f1) = next(p for p in zip(rim, rim[1:]) if q <= p[1][0])
                low = f0 + (f1 - f0) * (q - a0) / (a1 - a0)
                if r == 0:   # tucked under, so the mass has no open edge
                    p = self.at(a, low, 0).lerp(V((0, .02, 1.56)), .6)
                else:
                    p = self.at(a, low + (89.5 - low) * ((r - 1) / R) ** .9, lift if r > 1 else -4)
                self.b.v.append(p); self.b.w.append(self.w)
        for r in range(R + 1):
            for i in range(N):
                j = (i + 1) % N
                self.b.f.append((s0 + r * N + i, s0 + r * N + j, s0 + r * N + N + j, s0 + r * N + N + i)); self.b.m.append(mat)

    def lock(self, keys, mat, rows=8, ridge=.0, thick=.42, high=7.0):
        """A flat clump with a hard ridge that runs to a point. keys: [(turn, fall, lift, half width in mm)], root first."""
        n = len(keys) - 1
        path = []
        for k in range(rows + 1):
            u = n * (1 - (1 - k / rows) ** 1.15)
            i = min(int(u), n - 1)
            f, q = u - i, [V(keys[min(max(j, 0), n)]) for j in range(i - 1, i + 3)]
            path.append(q[1] + (q[2] - q[0]) * .5 * f + (q[0] - q[1] * 2.5 + q[2] * 2 - q[3] * .5) * f * f + (q[1] * 1.5 - q[0] * .5 - q[2] * 1.5 + q[3] * .5) * f ** 3)
        pts = [self.at(*p[:3]) for p in path]
        rings = []
        for k, p in enumerate(pts):
            d = (pts[min(k + 1, rows)] - pts[max(k - 1, 0)]).normalized()
            out = p - self.mid
            out.z = max(out.z, 0) * (1 if path[k][1] > 0 else 0)
            side = d.cross(out).normalized()
            out = side.cross(d)
            wide = max(path[k][3], .15) / 1000
            tall = min(wide * thick, high / 1000)
            sit = tall * .35   # the edges bend towards the skull
            rings.append([p + side * wide * x + out * (tall * y - sit) for x, y in ((-1, 0), (-.55 + ridge * .4, .72), (ridge, 1), (.55 + ridge * .4, .72), (1, 0))])
        # the two slopes and the underside do not share corners: that keeps the ridge and the rim crisp under smooth shading
        for cols in ((0, 1, 2), (2, 3, 4), (4, 0)):
            s0, C = len(self.b.v), len(cols)
            for g in rings:
                self.b.v += [g[c] for c in cols]; self.b.w += [self.w] * C
            for k in range(rows):
                for c in range(C - 1):
                    q = s0 + k * C + c
                    self.b.f.append((q, q + 1, q + C + 1, q + C)); self.b.m.append(mat)


def face(b, h):
    """Face and ears on the CC0 base of scripts/data (see its README). Eyes, brows, mouth, freckles and hair are made here."""
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(Path(__file__).resolve().parents[1] / 'data/floor_024_anime_head.glb'))
    new = [o for o in bpy.data.objects if o not in before]
    flip = Matrix.Rotation(math.pi, 4, 'Z')
    flip.translation = V((0, 0, .15))
    trees = {}
    for o in new:
        if o.type == 'MESH':
            name = o.name.split('.')[0]
            vs = [older(flip @ (o.matrix_world @ v.co)) for v in o.data.vertices]
            fs = [tuple(p.vertices) for p in o.data.polygons]
            trees[name] = BVHTree.FromPolygons(vs, fs)
            s0 = len(b.v)
            b.v += vs; b.w += [h] * len(vs)
            b.f += [tuple(s0 + i for i in q) for q in fs]
            b.m += ['white' if name == 'Eye' else 'skin'] * len(fs)
    for o in new:
        bpy.data.objects.remove(o)

    def hit(name, x, z):
        return trees[name].ray_cast(V((x, -1, z)), V((0, 1, 0)))[0]

    # the features: see Features. Level lids that rest a little low, soft arched brows, a closed smile.
    f = Features(b, h, hit)
    # the line lies in the crease that the base already has between its lips
    zm = f.seam()
    for x in (1, -1):
        f.eye(x, dict(line='eye', under='crease', crease='crease', rest=.0020, gaze=-.0008, lift=.0006, iris=(.0112, .0122), wing=(.0050, .0002),
                      lid=[.0008, .0022, .0030, .0030, .0001], lash=(), fold=.0062))
        f.brow(x, [(.0155, 1.6222), (.0180, 1.6231), (.026, 1.6262), (.040, 1.6288), (.052, 1.6262), (.061, 1.6205)], [.0004, .0042, .0060, .0056, .0038, .0004])
        # laughter at the outer corner: about forty, and mostly good years
        for (u, z), (u1, z1) in (((.0655, 1.5925), (.0705, 1.5945)), ((.0650, 1.5885), (.0700, 1.5865))):
            f.stroke([(u, z), ((u + u1) / 2, (z + z1) / 2), (u1, z1)], [.0010, .0008, .0002], .0004, 'crease', 5, 1, x)
        f.stroke([(.0022, 1.5540), (.0050, 1.5536), (.0080, 1.5549)], [.0002, .0009, .0002], .0004, 'crease', 6, 1, x)
        for u, w, q in ((.012, 1.5715, .8), (.020, 1.5675, 1.0), (.027, 1.5705, .8), (.033, 1.5650, 1.0), (.040, 1.5690, .8), (.046, 1.5640, .9), (.026, 1.5615, .7)):
            f.oval(x * u + (0 if x > 0 else .0017), w + (.0012 if x > 0 else -.0006), .0012 * q, .0011 * q, .0005, 'freckle', cols=6, rows=2)
    f.lower_lip(-.0085, .0085, lambda q: zm - .0062 + 12 * q * q, lambda q: zm - .0050 + 2 * q * q)
    line = [(0, zm), (.007, zm + .0003), (.0135, zm + .0017), (.0195, zm + .0046)], [.0023, .0021, .0018, .0006]
    f.mouth(zm, {1: line, -1: line}, .0195)

    # hair pressed down by the hat: every root ends inside the brim (z 1.672-1.70), so nothing can come through the crown
    hr = Hair(b, h, size=(.098, .110, .104, .100), draw=.26)
    hr.cap([(0, 12), (42, 10), (58, 0), (70, -14), (78, -20), (90, -16), (104, -20), (116, -52), (135, -72), (180, -78)], 'hairin')
    R = 11
    # large masses: back and nape, long enough to close the neck
    for t, f, w in ((180, -88, 25), (152, -84, 24), (-152, -92, 24), (127, -76, 21), (-127, -84, 23)):
        hr.lock([(t, R, 2, w * .9), (t, -20, 12, w), (t * .99, -55, 11, w * .85), (t * .96, f, 6, 0)], 'hair', ridge=.25)
    # her right side hangs loose over the ear, her left is tucked behind it
    for t, f, w, m in ((-104, -76, 22, 'hair'), (-82, -70, 20, 'hair'), (-62, -54, 16, 'hair')):
        hr.lock([(t, R, 2, w * .9), (t, -16, 13, w), (t * 1.02, f * .56, 13 if t > -70 else 18, w * .8), (t * 1.0, f, 8, 0)], m, ridge=-.25)
    hr.lock([(66, R, 2, 14), (69, -6, 7, 14), (73, -26, 6, 9), (73, -50, 3, 0)], 'hair')
    hr.lock([(80, R, 2, 16), (92, -6, 9, 18), (112, -26, 12, 16), (126, -66, 11, 0)], 'hair', ridge=-.2)
    # medium clumps over the seams, all falling a little towards the nape
    for t, d, f, w, m in ((160, 8, -68, 18, 'hairlt'), (-160, -10, -76, 17, 'hair'), (-134, -9, -62, 18, 'hairlt'), (136, 9, -58, 16, 'hairlt'), (-108, -10, -66, 17, 'hairlt'), (-86, -8, -46, 15, 'hair')):
        hr.lock([(t, R, 5, w * .8), (t + d * .2, -14, 16, w), (t + d * .6, -38, 18, w * .8), (t + d, f, 17, 0)], m, ridge=.3 if t > 0 else -.3)
    hr.lock([(70, R, 5, 11), (86, 1, 12, 13), (106, -14, 16, 12), (126, -48, 17, 0)], 'hairlt', ridge=-.3)
    hr.lock([(104, -4, 6, 10), (116, -22, 15, 12), (118, -50, 16, 10), (106, -84, 14, 0)], 'hair', ridge=.3)
    # fringe swept from her left to her right, each clump lying over the next
    for t0, t1, f, w, m in ((-34, -66, -34, 17, 'hair'), (-20, -48, -24, 18, 'hairlt'), (54, 63, -26, 14, 'hair'), (-2, -28, -17, 19, 'hair'), (44, 40, -13, 14, 'hairlt'), (18, -8, -14, 19, 'hairlt'), (37, 16, -13, 20, 'hair')):
        hr.lock([(t0, R, 3, w * .85), (t0 + (t1 - t0) * .3, 5, 10, w), (t0 + (t1 - t0) * .7, f * .42, 9, w * .72), (t1, f, 4, 0)], m, ridge=.35)
    # a few loose ends
    for t0, t1, f, lift in ((-74, -68, -74, 16), (-122, -114, -90, 18), (133, 126, -84, 18), (172, 178, -98, 12), (70, 64, -40, 8)):
        hr.lock([(t0, -10, 6, 4), (t0, -34, lift, 5.5), (t1, f, lift + 2, 0)], 'hair', rows=5)


def build_body(d):
    """Head, hair and glass here; `d` takes what is painted."""
    b = Body()
    # head
    h = {'Head': 1}
    b.tube([(0, 0, 1.44), (0, .000, 1.53), (0, .014, 1.585)], [.045, .044, .046], [{'Neck': 1}, {'Neck': .2, 'Head': .8}, {'Neck': .2, 'Head': .8}], 'skin')
    face(b, h)
    # hat: shallow crown, broad brim dipping front and back
    d.stack([(1.672, .100, .112, .004), (1.668, .205, .222, .006), (1.676, .212, .230, .006), (1.692, .150, .165, .004), (1.700, .101, .113, .004),
             (1.760, .092, .103, .006), (1.785, .070, .080, .010), (1.792, .02, .024, .012)], 'hat', h)
    d.stack([(1.698, .104, .116, .004), (1.705, .106, .118, .004), (1.722, .103, .114, .005), (1.728, .097, .108, .005)], 'band', h)
    d.ball((.104, -.02, 1.713), (.007, .016, .016), h, 'brass')

    # pole, shod foot, crook and lantern, at rest beside her
    O = HEAD['Staff']
    st, la = {'Staff': 1}, {'Lantern': 1}
    zs = [BUTT + .10, -.5, 0, .5, TIP - .05]
    d.tube([O + V((0, 0, z)) for z in zs], [.0145, .0155, .016, .015, .0135], [st] * 5, 'wood')
    d.tube([O + V((0, 0, z)) for z in (BUTT, BUTT + .015, BUTT + .10, BUTT + .13)], [.010, .019, .0195, .016], [st] * 4, 'iron')
    d.tube([O + V((0, 0, z)) for z in (-.16, -.155, .155, .16)], [.016, .0185, .0185, .016], [st] * 4, 'wrap')
    arc = [O + V((0, 0, TIP - .10)), O + V((0, 0, TIP - .02))]
    arc += [O + V((0, -CROOK / 2 + math.cos(t) * CROOK / 2, TIP - .02 + math.sin(t) * .075)) for t in (math.pi * k / 8 for k in range(1, 8))]
    arc += [O + V((0, -CROOK, TIP - .015)), O + V((0, -CROOK, TIP - .002))]
    d.tube(arc, [.0165, .0115] + [.0095] * 7 + [.0085, .0085], [st] * len(arc), 'brass')
    h0 = HEAD['Lantern']

    def lan(rows, mat):
        d.loft([(h0 + V((0, 0, -z)), (r, 0, 0), (0, r, 0), la) for z, r in rows], mat)
    lan([(-.004, .006), (.03, .006), (.034, .012), (.045, .016), (.062, .046), (.070, .050), (.074, .044)], 'brass')
    b.loft([(h0 + V((0, 0, -z)), (r, 0, 0), (0, r, 0), la) for z, r in ((.072, .034), (.085, .040), (.125, .041), (.150, .034))], 'glow')
    lan([(.148, .042), (.153, .048), (.166, .048), (.176, .030), (.180, .010)], 'brass')
    for k in range(4):
        a = math.pi / 4 + k * math.pi / 2
        o = V((math.cos(a) * .044, math.sin(a) * .044, 0))
        d.tube([h0 + o + V((0, 0, -.068)), h0 + o + V((0, 0, -.155))], [.0035, .0035], [la] * 2, 'iron')
    return b


def srgb(h):
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return [x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4 for x in c] + [1]


# Face materials: {name: (roughness, own light)}. Matt skin, and eyes with a trace of light for the shade of a hat.
FACE_LOOK = {'skin': (.85, 0), 'lid': (.85, 0), 'mouth': (.9, 0), 'lip': (.7, 0), 'blush': (.85, 0), 'freckle': (.85, 0), 'white': (.9, .06), 'iris': (.7, .06), 'irisin': (.7, .06), 'eye': (.8, 0), 'line': (.8, 0),
             'irisdk': (.7, .06), 'scleradk': (.9, .04), 'shine': (.5, .35), 'lipin': (.7, 0), 'crease': (.85, 0), 'brow': (.8, 0)}


def ramp(x, a, b):
    """0 at a, 1 at b, smooth between (a may be the larger one)."""
    k = min(max((x - a) / (b - a), 0), 1)
    return k * k * (3 - 2 * k)


def face_light(ob):
    """How the face takes light. Shape and outline stay; only the shading normals and the face materials change.

    The front of the face borrows the normals of one smooth egg, so nose, muzzle and chin stop casting small grey
    patches; the drawn-on parts borrow them from the skin below; the neck looks down, so it is always darker than the
    chin. Call it last: the normals are stored against the finished mesh (after recalc_face_normals).
    """
    me = ob.data
    kind = [m.name.split('_', 1)[1] for m in me.materials]
    head, neck = ob.vertex_groups['Head'].index, ob.vertex_groups['Neck'].index
    weight = [{g.group: g.weight for g in v.groups} for v in me.vertices]
    skin, throat, drawn = [], [], []
    for p in me.polygons:
        k, w = kind[p.material_index], [weight[i] for i in p.vertices]
        if k == 'skin' and any(neck in q for q in w):
            throat.append(p)
        elif k in FACE_LOOK and all(q.get(head, 0) > .99 for q in w):
            (skin if k == 'skin' and len(p.vertices) < 5 else drawn if k != 'skin' else throat).append(p)
    co = [v.co for v in me.vertices]
    front = [co[i] for p in skin for i in p.vertices if co[i].y < -.02]
    wide, tip = max(abs(q.x) for q in front), min(q.y for q in front)
    size = V((wide * 1.12, .030 - tip, .200))   # tall on purpose: forehead and chin turn only a little

    def egg(q):
        d = q - V((0, .030, 1.570))
        return V((d.x / size.x ** 2, d.y / size.y ** 2, d.z / size.z ** 2)).normalized()
    # smooth normal per place, not per vertex, so doubled vertices leave no seam
    key = lambda q: tuple(round(c * 1e5) for c in q)
    form = {}
    for p in skin:
        for i in p.vertices:
            form[key(co[i])] = form.get(key(co[i]), V()) + p.normal * p.area

    def lit(q):
        n = form[key(q)].normalized()
        under = ramp(n.z, -.62, -.88) * ramp(n.y, -.45, -.10) * ramp(q.y, tip + .022, tip + .030)   # under the jaw the real form stays
        nose = ramp(abs(q.x), .018, .008) * ramp(q.z, 1.532, 1.542) * ramp(q.z, 1.590, 1.570)
        k = ramp(q.y, .010, -.035) * (1 - under) * (1 - .42 * nose)
        return n.lerp(egg(q), k).normalized()
    # The eye, blush and freckle discs are open sheets, so recalc_face_normals had to guess their side; viewers turn the
    # normal of a sheet seen from behind, which would light an eye from the wrong side. Make every sheet face outward.
    of, once = {}, {}

    def root(i):
        while of.setdefault(i, i) != i:
            i = of[i]
        return i
    for p in drawn:
        for a, c in p.edge_keys:
            of[root(a)] = root(c)
            once[a, c] = once.get((a, c), 0) + 1
    sheets, side = {root(a) for (a, _), n in once.items() if n == 1}, {}
    for p in drawn:
        i = root(p.vertices[0])
        side[i] = side.get(i, 0) + p.normal.dot(egg(p.center)) * p.area
    for p in drawn:
        i = root(p.vertices[0])
        if i in sheets and side[i] < 0:
            p.flip()
    me.update()
    out = [n.vector.copy() for n in me.corner_normals]
    pts = sorted({i for p in skin for i in p.vertices})
    at = {i: j for j, i in enumerate(pts)}
    on = [lit(co[i]) for i in pts]
    tris = [tuple(at[i] for i in p.vertices) for p in skin]
    tree = BVHTree.FromPolygons([co[i] for i in pts], tris)
    for p, t in zip(skin, tris):
        for c, j in zip(p.loop_indices, t):
            out[c] = on[j]
    for p in drawn:
        k = kind[p.material_index]
        for c, i in zip(p.loop_indices, p.vertices):
            if k in ('lip', 'blush', 'freckle', 'mouth'):
                t = tris[tree.find_nearest(co[i])[2]]
                near = [1 / ((co[pts[j]] - co[i]).length + 1e-5) for j in t]
                n = sum((on[j] * a for j, a in zip(t, near)), V()).normalized()
                out[c] = out[c].lerp(n, .8 if k == 'lip' else 1).normalized()
            else:
                out[c] = egg(co[i])
    for p in throat:
        for c, i in zip(p.loop_indices, p.vertices):
            flat = V((co[i].x, co[i].y, 0)).normalized()
            down = ramp(co[i].z, 1.40, 1.50) * ramp(co[i].y, .06, -.02)
            out[c] = (flat * (1 - .55 * down) + V((0, 0, -1.1 * down))).normalized()
    # Stored as plain vectors (not with normals_split_custom_set, which loses them at the zero-size faces in disc centres).
    me.attributes.new('custom_normal', 'FLOAT_VECTOR', 'CORNER').data.foreach_set('vector', [c for n in out for c in n])
    me.update()

    for m, k in zip(me.materials, kind):
        if k in FACE_LOOK:
            p = next(x for x in m.node_tree.nodes if x.type == 'BSDF_PRINCIPLED')
            p.inputs['Roughness'].default_value, p.inputs['Emission Strength'].default_value = FACE_LOOK[k][0], 1.0 if FACE_LOOK[k][1] else 0
            p.inputs['Emission Color'].default_value = [c * FACE_LOOK[k][1] for c in p.inputs['Base Color'].default_value[:3]] + [1]


# One draw call per surface instead of one per colour; the colours move into the picture.
SURFACES = {'Hair': ('hair', 'hairlt', 'hairin', 'bead'), 'Eyes': ('white', 'iris', 'irisin', 'irisdk', 'scleradk'), 'EyesLight': ('shine',), 'Glow': ('glow',)}


def join_materials(ob, cloth):
    """Call it after face_light, which still tells the parts of the face apart by their materials.

    Every colour becomes a small square in a free corner of the painted picture, so that looks which only know a picture,
    like docs/shared/anime/anime-material.js, fit these figures too (it knows hair and eyes by the start of the name).
    """
    me = ob.data
    shader = lambda m: next(x for x in m.node_tree.nodes if x.type == 'BSDF_PRINCIPLED')  # noqa: E731
    kind = [m.name.split('_', 1)[1] for m in me.materials]
    image = next(n.image for n in cloth.data.materials[0].node_tree.nodes if n.type == 'TEX_IMAGE' and n.image)
    size, side, wide = image.size[0], 16, 8
    pix = np.empty(size * size * 4, np.float32)
    image.pixels.foreach_get(pix)
    pix = pix.reshape(size, size, 4)
    taken = np.zeros((size, size), bool)
    for q in dress.PLACED:
        taken[max(q['y'] - 4, 0):q['y'] + q['h'] + 4, max(q['x'] - 4, 0):q['x'] + q['w'] + 4] = True
    tall = -(-len(kind) // wide)
    X, Y = next((x, y) for y in range(0, size - tall * side, side) for x in range(0, size - wide * side, side) if not taken[y:y + tall * side, x:x + wide * side].any())
    for i, k in enumerate(kind):
        x, y = X + i % wide * side, Y + i // wide * side
        pix[y:y + side, x:x + side, :3] = [int(MATS[k][0][j:j + 2], 16) / 255 for j in (0, 2, 4)]
    image.pixels.foreach_set(pix.ravel())
    image.update()
    image.pack()
    goes = [next((n for n, parts in SURFACES.items() if k in parts), 'Skin') for k in kind]
    order = [n for n in ('Skin', *SURFACES) if n in goes]
    old = [p.material_index for p in me.polygons]
    uv = me.uv_layers.new(name='UVMap').data
    for p in me.polygons:
        i = p.material_index
        for c in p.loop_indices:
            uv[c].uv = ((X + (i % wide + .5) * side) / size, (Y + (i // wide + .5) * side) / size)
    looks = {'Skin': (.85, None), 'Hair': (.55, None), 'Eyes': (.8, .035), 'EyesLight': (.5, .35), 'Glow': (.4, None)}
    keep = {n: me.materials[goes.index(n)] for n in order}
    me.materials.clear()
    for n in order:
        m, (rough, light) = keep[n], looks[n]
        m.name = n + '_WeiNan'
        q, tree = shader(m), m.node_tree
        q.inputs['Roughness'].default_value, q.inputs['Metallic'].default_value = rough, 0
        if light:
            q.inputs['Emission Color'].default_value, q.inputs['Emission Strength'].default_value = (light, light, light, 1), 1
        node = tree.nodes.new('ShaderNodeTexImage')
        node.image = image
        tree.links.new(node.outputs['Color'], q.inputs['Base Color'])
        me.materials.append(m)
    for p, i in zip(me.polygons, old):
        p.material_index = order.index(goes[i])
    me.update()


def sink(ob):
    """The head of the base stands high for this trunk. It comes down by dress.SINK, and the neck gives way."""
    head = ob.vertex_groups['Head'].index
    low = [dress.SINK * sum(g.weight for g in v.groups if g.group == head) for v in ob.data.vertices]
    keys = ob.data.shape_keys
    for data in ([k.data for k in keys.key_blocks] if keys else []) + [ob.data.vertices]:
        for v, d in zip(data, low):
            v.co.z -= d


def split_face(ob):
    """Only what moves carries the shapes; hair and glass become an object of their own."""
    import bmesh
    rest = ob.copy()
    rest.data = ob.data.copy()
    rest.shape_key_clear()
    bpy.context.scene.collection.objects.link(rest)
    still = [i for i, m in enumerate(ob.data.materials) if m.name.startswith(('Hair', 'Glow'))]
    for o, drop in ((ob, lambda i: i in still), (rest, lambda i: i not in still)):
        bm = bmesh.new(); bm.from_mesh(o.data)
        bmesh.ops.delete(bm, geom=[f for f in bm.faces if drop(f.material_index)], context='FACES')
        bm.to_mesh(o.data); bm.free()
    ob.name = ob.data.name = 'WeiNanFace'
    rest.name = rest.data.name = 'WeiNanHair'
    return ob


def make_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.fps = FPS
    who = dress.person()
    places = dress.places(who)
    places['Head'] = places['Head'] - V((0, 0, dress.SINK))
    fit(places)
    arm = bpy.data.objects.new('WeiNan', bpy.data.armatures.new('WeiNan'))
    sc.collection.objects.link(arm)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode='EDIT')
    for n, (p, h, t) in BONES.items():
        e = arm.data.edit_bones.new(n)
        e.head, e.tail = h, t
        if p:
            e.parent = arm.data.edit_bones[p]
    bpy.ops.object.mode_set(mode='OBJECT')
    dress.dress(who)
    body = build_body(Props(who, dress.PAINTS))
    cloth = dress.finish(who)
    cloth.parent = arm
    flat = [v.co.y - HEAD['Foot.L'].y for v in cloth.data.vertices if v.co.z < .003 and v.co.x > 0 and v.co.y > -.4]
    SOLE[:] = [HEAD['Toe.L'].y - HEAD['Foot.L'].y, max(flat)]
    print('SOLE', SOLE)
    cloth.modifiers.new('Armature', 'ARMATURE').object = arm
    me = bpy.data.meshes.new('WeiNanBody')
    me.from_pydata(body.v, [], body.f)
    names = list(MATS)
    for n in names:
        hexa, rough, metal = MATS[n]
        m = bpy.data.materials.new('WeiNan_' + n)
        m.use_nodes = True
        p = next(x for x in m.node_tree.nodes if x.type == 'BSDF_PRINCIPLED')
        p.inputs['Base Color'].default_value = srgb(hexa)
        p.inputs['Roughness'].default_value = rough
        p.inputs['Metallic'].default_value = metal
        if n == 'glow':
            p.inputs['Emission Color'].default_value = srgb('FFB347')
            p.inputs['Emission Strength'].default_value = 1.0
        if n == 'shine':   # the lights in the eyes stay white under a hat
            p.inputs['Emission Color'].default_value = srgb('FFFFFF')
            p.inputs['Emission Strength'].default_value = .5
        me.materials.append(m)
    for poly, m in zip(me.polygons, body.m):
        poly.material_index = names.index(m)
        poly.use_smooth = len(poly.vertices) <= 4
    import bmesh
    bm = bmesh.new(); bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new('WeiNanBody', me)
    ob.shape_key_add(name='Basis')
    for n in expression.SHAPES:
        key = ob.shape_key_add(name=n, from_mix=False)
        for i, d in body.shapes[n].items():
            key.data[i].co += d
    sc.collection.objects.link(ob)
    ob.parent = arm
    groups = {n: ob.vertex_groups.new(name=n) for n in BONES}
    for i, w in enumerate(body.w):
        for n, k in w.items():
            if k > 0:
                groups[n].add([i], k, 'REPLACE')
    ob.modifiers.new('Armature', 'ARMATURE').object = arm
    face_light(ob)
    join_materials(ob, cloth)
    for o in (ob, cloth):
        sink(o)
    return arm, split_face(ob)


def animate(arm, name, at, T, loop):
    n = round(T * FPS)
    arm.animation_data_create()
    act = bpy.data.actions.new(name)
    act.use_fake_user = True
    arm.animation_data.action = act
    rest = {b.name: b.matrix_local.to_3x3() for b in arm.data.bones}
    lamp = swing(at, T, loop)
    stats = dict(grip_error_mm=0, leg_error_mm=0, lowest_foot_mm=1e9, lowest_knee_mm=1e9, lowest_pole_mm=1e9)
    last, first = {}, {}
    LAST.clear(); WRIST.clear(); hands = {}
    stats.update(wrist_bend_deg=0, hand_turn_deg_per_frame=0)
    for f in range(n + 1):
        t = 0 if loop and f == n else f * T / n
        pose, err, leg = solve(at(t))
        for s in WRIST:
            stats['wrist_bend_deg'] = max(stats['wrist_bend_deg'], WRIST[s])
        for s in 'LR':
            now = pose['Hand.' + s][1].to_quaternion()
            if s in hands:
                stats['hand_turn_deg_per_frame'] = max(stats['hand_turn_deg_per_frame'], math.degrees(2 * math.acos(min(abs(now.dot(hands[s])), 1))))
            hands[s] = now
        o, R = pose['Staff']
        pose['Lantern'] = (o + R @ V((0, -CROOK, TIP)), turn(V((0, 0, -1)), FWD, lamp[f], R @ FWD + V((0, -.2, 0))))
        stats['grip_error_mm'] = max(stats['grip_error_mm'], err * 1000)
        stats['leg_error_mm'] = max(stats['leg_error_mm'], leg * 1000)
        for s in 'LR':
            stats['lowest_knee_mm'] = min(stats['lowest_knee_mm'], pose['Calf.' + s][0].z * 1000)
            h, m = pose['Foot.' + s]
            for y in SOLE:
                p = h + m @ V((0, y, -HEAD['Foot.' + s].z))
                stats['lowest_foot_mm'] = min(stats['lowest_foot_mm'], p.z * 1000)
        stats['lowest_pole_mm'] = min(stats['lowest_pole_mm'], min((o + R @ V((0, 0, z))).z for z in (BUTT, TIP)) * 1000)
        for bn, (h, m) in pose.items():
            pb = arm.pose.bones[bn]
            world = Matrix.Translation(h) @ (m @ rest[bn]).to_4x4()
            par = BONES[bn][0]
            local = arm.data.bones[bn].matrix_local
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
    return {k: round(v, 2) for k, v in stats.items()}


# What the face does in every clip: [(second, {shape: amount})] and the seconds at which the eyes shut.
FACES = {
    'Idle': ([(0, dict(Smile=.25)), (1.4, dict(Smile=.45, Raise=.15)), (2.8, dict(Smile=.15)), (4, dict(Smile=.25))], (1.0, 3.2)),
    'Walk': ([(0, dict(Smile=.25))], ()),
    'Run': ([(0, dict(Stern=.25, Open=.30)), (.33, dict(Stern=.25, Open=.45)), (.66, dict(Stern=.25, Open=.30))], ()),
    'LightLamp': ([(0, dict(Smile=.2)), (.6, dict(Raise=.6)), (1.25, dict(Raise=.5, Stern=.2)), (1.7, dict(Smile=.9, Raise=.3)), (2.6, dict(Smile=.8)), (3.2, dict(Smile=.2))], (.35, 2.3)),
    'KneelRepair': ([(0, dict(Stern=.25)), (1.5, dict(Stern=.45)), (3, dict(Stern=.25))], (1.2,)),
    'Greet': ([(0, dict(Smile=.2)), (.45, dict(Smile=1, Raise=.7, Open=.35)), (1.0, dict(Smile=1, Raise=.3)), (1.5, dict(Smile=.9)), (2, dict(Smile=.2))], (1.2,)),
    'PoleGuard': ([(0, dict(Stern=.7))], (1.1,)),
    'PoleThrust': ([(0, dict(Stern=.7)), (.30, dict(Stern=1)), (.45, dict(Stern=1, Open=.9)), (.66, dict(Stern=1, Open=.5)), (1.2, dict(Stern=.7))], ()),
    'PoleSweep': ([(0, dict(Stern=.7)), (.38, dict(Stern=1)), (.56, dict(Stern=1, Open=.9)), (.85, dict(Stern=1, Open=.4)), (1.5, dict(Stern=.7))], ()),
    'Stagger': ([(0, dict()), (.10, dict(Blink=1, Stern=.8, Open=.8)), (.40, dict(Blink=.8, Stern=.9, Open=.6)), (.75, dict(Raise=.4, Stern=.5, Open=.3)), (1.47, dict())], ()),
}


def build():
    arm, ob = make_scene()
    report = {}
    for name, (at, T, loop, extra) in CLIPS.items():
        report[name] = dict(seconds=T, loop=loop, **extra, **animate(arm, name, at, T, loop))
        print(name, report[name])
    return arm, ob, report


def main():
    args = sys.argv[sys.argv.index('--') + 1:]
    arm, ob, report = build()
    arm.animation_data.action = bpy.data.actions['Idle']
    bpy.context.scene.frame_set(0)
    bpy.ops.export_scene.gltf(
        filepath=args[0], export_format='GLB', export_yup=True, export_animations=True, export_animation_mode='ACTIONS',
        export_force_sampling=True, export_optimize_animation_size=True, export_skins=True, export_def_bones=False,
        export_texcoords=True, export_image_format='WEBP', export_image_quality=84, export_materials='EXPORT', export_extras=False)
    expression.write(args[0], ob.name, {n: (CLIPS[n][1], *FACES[n]) for n in CLIPS})
    if len(args) > 1:
        with open(args[1], 'w', encoding='utf-8') as fh:
            json.dump(report, fh, indent=1, ensure_ascii=False)


if __name__ == '__main__':
    main()
