"""Wei Nan's body and clothes: the CC0 base body and the cloth tools of floor 24, fitted to the skeleton of build.py.

Everything here is painted into one 1024 picture. The face, the hair and the glowing glass stay in build.py.
AI-assisted, human_reviewed: false.
"""
import math
from pathlib import Path
import sys

import numpy as np
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import floor_024_folk_kit as kit  # noqa: E402

# our name of every bone of the kit, and the ones it does not have
NAMES = {'Hips': 'Pelvis', 'UpperArm': 'Arm', 'LowerArm': 'Forearm', 'UpperLeg': 'Thigh', 'LowerLeg': 'Calf'}
kit.BONES += [n + s for s in ('.L', '.R') for n in ('Clavicle', 'Fingers', 'Tips', 'Toe')] + ['Staff', 'Lantern']
kit_bone = kit.ours


def ours(joint):
    for side, tag in (('left', '.L'), ('right', '.R')):
        if joint.startswith(side):
            n = joint[len(side):]
            if n == 'Shoulder':
                return 'Clavicle' + tag
            if n == 'Toes':
                return 'Toe' + tag
            if n.endswith('Proximal') and not n.startswith('Thumb'):
                return 'Fingers' + tag
            if n.endswith(('Intermediate', 'Distal')) and not n.startswith('Thumb'):
                return 'Tips' + tag
    return kit_bone(joint)


kit.ours = ours

from floor_024_folk_kit import BONES, Body, Figure, ease, mix, rough, shadow  # noqa: E402
from floor_024_folk_trades import belt, laid_on, long_sleeves, scarf  # noqa: E402
from floor_024_folk_wear import boots, cloth, leather, levels, moves_with, rgb, shawl, shirt, skirt, solid, trousers, waistcoat  # noqa: E402


def name(bone):
    head, dot, side = bone.partition('.')
    return NAMES.get(head, head) + dot + side


LEG, TRUNK = 1.130, .996   # what the legs gain the trunk gives, so the head stays where the face is built
BUILD = dict(all=(1.08, 1.08, 1.08), hips=(1.13, 1.08, TRUNK), spine=(.97, 1.00, TRUNK), chest=(1.05, 1.05, TRUNK), upperChest=(1.14, 1.06, TRUNK),
             neck=(1, 1, 1.08), head=(1, 1, 1), leftShoulder=(1.14, 1.08, 1.08), leftUpperArm=(1.20, 1.16, 1.16), leftLowerArm=(1.16, 1.16, 1.16),
             leftHand=(1.12, 1.16, 1.20), leftUpperLeg=(1.12, 1.12, LEG), leftLowerLeg=(1.10, 1.10, LEG))
POSE = dict(leftUpperArm=(0, 56, 0), leftLowerArm=(-10, 0, 0), leftHand=(0, 0, 0), leftUpperLeg=(0, -3, 0), leftLowerLeg=(0, 1, 0),
            leftThumbProximal=(0, 20, 26), leftThumbIntermediate=(0, 14, 14))


def person():
    root = Path(__file__).resolve().parents[1] / 'data/floor_024_folk_female.npz'
    return Figure('WeiNan', Body(root, BUILD, POSE, dict(flat=.35)))


def places(f):
    """Where the joints of the dressed body are, by our names."""
    return {name(b): Vector(p) for b, p in f.body.bone_at.items()}


PLACED = []   # where the paint of the finished picture lies
SINK = .020   # how far the head comes down: the base has a long neck


class Painted:
    """The `loft` of build.Body, on the painted picture."""

    def __init__(self, f, paints):
        self.f, self.rects = f, {k: f.rect(*p) for k, p in paints.items()}

    def loft(self, rings, mat, cap=True, cols=20):
        a = np.linspace(0, 2 * np.pi, cols, endpoint=False)
        g = np.array([[np.array(c) + np.array(u) * math.cos(t) + np.array(v) * math.sin(t) for t in a] for c, u, v, _ in rings])
        w = np.zeros((len(rings) * cols, len(BONES)))
        back = {name(b): b for b in BONES}
        for r, (_, _, _, held) in enumerate(rings):
            for i in range(cols):
                for bone, k in (held(Vector(g[r, i])) if callable(held) else held).items():
                    w[r * cols + i, BONES.index(back[bone])] = k
        # the way round of the rings decides which side is out
        turn = np.cross(g[:, 1] - g[:, 0], g[:, 2] - g[:, 1]).sum(0)
        self.f.grid(g, self.rects[mat], w, closed=True, caps=cap, flip=bool(turn @ (g[-1].mean(0) - g[0].mean(0)) < 0))


def wood(color):
    tone = rgb(color)

    def paint(s):
        out = tone * (1 + .10 * rough(s.p * [1, 1, .12], 260, 4))[:, None]
        out = mix(out, shadow(tone, .6), .7 * ease(.55, .9, rough(s.p * [1, 1, .1], 420, 9)))
        return mix(out, tone * 1.3 + .03, .35 * ease(.2, .8, -s.n[:, 1]))
    return paint


def metal(color):
    tone = rgb(color)

    def paint(s):
        out = tone * (1 + .06 * rough(s.p, 60, 3))[:, None]
        out = mix(out, shadow(tone, .5), .85 * ease(.0, -.6, s.n[:, 2] - .4 * s.n[:, 1]))
        return mix(out, tone * 1.3 + .22, .8 * ease(.55, .9, .7 * s.n[:, 2] - .7 * s.n[:, 1]))
    return paint


COAT, CAPE, TRIM, TEAL = 'A4482C', '7E3224', 'D0A25A', '1F6F73'


def felt(s):
    """A hat that has seen rain: a sewn edge, a crease in the crown and a paler rim."""
    tone = rgb('34434E')
    out = tone * (1 + .07 * rough(s.p, 34, 6))[:, None]
    out = mix(out, shadow(tone, .6), .75 * ease(-.1, -.5, s.n[:, 2]))
    out = mix(out, tone * 1.45 + .03, .55 * ease(.35, .9, s.n[:, 2] + .25 * rough(s.p, 16, 2)))
    far = np.hypot(s.p[:, 0] * 1.08, s.p[:, 1])
    return mix(out, shadow(tone, .45), .8 * np.exp(-((far - .200) / .0022) ** 2))


PAINTS = dict(
    hat=(210, 90, felt), band=(120, 20, cloth(TEAL, lambda s: .8 * ease(.3, .8, np.sin(s.u * 40 + 6 * s.v)))),
    wood=(40, 230, wood('80593A')), brass=(70, 60, metal('C2933F')), iron=(40, 24, metal('5A5E64')),
    wrap=(60, 40, leather('5E2A1E', lambda s: [('2E1510', .8 * ease(.6, .9, np.sin(s.v * 70 + s.u * 6.3)))])),
)


def dress(f):
    b, v = f.body, levels(f.body)
    neck = (.060, .030, .052, .02)
    shirt(f, CAPE, neck)
    trousers(f, 'CDBD98', .262, .80)
    pale, under = f.rects[-1]['paint'], shadow(rgb(COAT), .8)
    f.rects[-1]['paint'] = lambda s: mix(pale(s), under, ease(.665, .675, s.p[:, 2]))   # below the skirt it is always dark
    vest = waistcoat(f, COAT, deep=.09, hem=.085, button='C9A45C', count=4, bound=COAT, room=.85)
    z = vest[0][:, 2].min() + .030
    first = len(f.parts)
    long_sleeves(f, COAT, CAPE, solid(vest), start=.40, room=(.009, .014, .018, .021, .017))
    for i in (first, first + 2):                                   # narrower under the cuff, or its folds come through
        g = f.parts[i]['p'].reshape(18, 14, 3)
        middle = g[-3:].mean(1, keepdims=True)
        f.parts[i]['p'] = np.concatenate([g[:-3], middle + (g[-3:] - middle) * np.array([.95, .86, .84])[:, None, None]]).reshape(-1, 3)
    sleeves = [(f.parts[i]['p'], f.parts[i]['faces']) for i in (first, first + 2)]
    arms = b.w[:, [i for i, n in enumerate(BONES) if n.split('.')[0] in ('UpperArm', 'LowerArm', 'Hand', 'Fingers', 'Tips')]].sum(1) > .2
    trunk = b.p, b.faces[(b.labels == 'body') & ~arms[b.faces].any(1)]
    long, sway = skirt(f, (trunk, vest), COAT, z, .62, .225, .016, 6, TRIM, rows=10, cols=48)
    # The skirt hangs from the belt and opens with the thighs. (The kit's own weights are made for a stroll.)
    sway = hung(long[0], z)
    f.parts[-2]['w'] = sway
    del f.parts[-1]                                                # a lining up to the belt instead of the kit's narrow hem
    inside = long[0].reshape(10, 48, 3)
    inside = inside - kit.unit((inside - [0, .012, 0]) * [1, 1, 0]) * np.linspace(.001, .005, 10)[:, None, None]
    f.grid(inside, f.rect(120, 60, cloth('5E2A1E', lambda s: .7 * ease(.1, .8, np.sin(s.u * 2 * np.pi * 9)))), sway, closed=True)
    first = len(f.parts)
    boots(f, '4A3428', .40, wide=1.0, toe=.98)
    for part in f.parts[first:]:                                   # soles that bend at the ball of the foot
        for tag in ('.L', '.R'):
            foot, toe, y = BONES.index('Foot' + tag), BONES.index('Toe' + tag), b.bone_at['Toe' + tag][1]
            k = ease(y + .022, y - .022, part['p'][:, 1])
            part['w'] = np.array(part['w'])
            part['w'][:, toe], part['w'][:, foot] = part['w'][:, foot] * k, part['w'][:, foot] * (1 - k)
    lined(f, first, '35241B')
    # leather gloves: the hands of the base, a little thicker
    f.shell(('body', 'hand'), [lambda q: np.abs(q[:, 0]) - v['hand'] + .055], .0022, f.rect(210, 120, leather('74502F', lambda s: [
        ('4A301C', .8 * np.exp(-((np.abs(s.q[:, 0]) - v['hand'] - .046) / .0016) ** 2)), ('4A301C', .8 * np.exp(-((np.abs(s.q[:, 0]) - v['hand'] - .010) / .0016) ** 2))])), smooth=1, rim=.003)
    wrists(f, '3A2A22', .019)
    first = len(f.parts)
    belt(f, (vest, long), z, '4A3222', tall=.040)
    rim, w = f.parts[first]['p'][:32], f.parts[first]['w'][:32]     # closes the gap between the belt and the waist
    f.grid(np.array([rim, rim * [.72, .72, 1] - [0, 0, .004]]), f.parts[first]['rect'], np.r_[w, w], closed=True, span=(0, 1, 0, .1), flip=False)
    outer = solid(vest, long)
    flap = f.rect(44, 50, cloth(COAT, None, lambda s: [(shadow(rgb(COAT), .5), np.maximum(ease(.06, .03, np.abs(s.v - .34)), ease(.07, .03, np.minimum(np.minimum(s.u, 1 - s.u), 1 - s.v)))),
                                                       (TRIM, ease(.085, .065, np.hypot(s.u - .5, s.v - .26)))]))
    laid_on(f, outer, (-.112, z - .115), (.048, .052), flap, lambda g: moves_with(g, long[0], sway), lift=.010)
    at = len(f.parts)
    thick = [(p + kit.normals(p, np.asarray(q)) * .011, q) for p, q in (vest, *sleeves)]   # room for the cape over the seams
    shawl(f, [*thick, (b.p, b.faces[b.labels == 'body'])], CAPE, TRIM, tied=False)
    shorten(f, at, (.66, .06, .12), '4E1F17')
    cape = [(p['p'], p['faces']) for p in f.parts[at:at + 1]]
    strap(f, solid(vest, long, (b.p, trunk[1])), long[0], sway)
    satchel(f, solid(vest, long), long[0], sway)
    wrap(f, TEAL)
    scarf(f, [vest, *cape], TEAL, 'D9C58F', thick=.029, tail=.21)
    # its hanging end is two sheets that look at each other; change their places, so each looks outward
    for part, back in ((f.parts[-2], .004), (f.parts[-1], -.004)):
        part['p'] = part['p'] + [0, back, 0]
    return z


def lined(f, first, color):
    """An inner wall for the open top of each boot, so nobody looks through it when the knee bends."""
    rect = f.rect(40, 24, leather(color))
    for part in [p for p in f.parts[first:] if len(p['p']) == 12 * 18]:
        rim, w = part['p'][-18:], part['w'][-18:]
        middle = rim.mean(0)
        f.grid(np.array([middle + (rim - middle) * k - [0, 0, down] for k, down in ((1, 0), (.95, .02), (.80, .07))]), rect, np.tile(w, (3, 1)), closed=True)


def wrists(f, color, flare):
    """A dark wrist inside each glove, wider inside the sleeve: a bent hand shows no gap there. It turns with the forearm only."""
    rect, a = f.rect(40, 24, cloth(color)), np.linspace(0, 2 * np.pi, 14, endpoint=False)
    for side, tag in (('left', '.L'), ('right', '.R')):
        _, c, d, flesh = f.body.limb([side + j for j in ('Shoulder', 'UpperArm', 'LowerArm', 'Hand')], 2.70, 2.99, 6)
        rows = []
        for m, q, r, out in zip(c, kit.unit(d), flesh, (flare, flare * .85, .002, .001, .0, -.004)):
            u = kit.unit(np.array([1.0, 0, 0]) - q * q[0])
            rows.append(m + (r + out) * (np.cos(a)[:, None] * u + np.sin(a)[:, None] * np.cross(q, u)))
        f.grid(np.array(rows), rect, 'LowerArm' + tag, closed=True, caps=True)


def shorten(f, at, reach, lining):
    """The kit's shawl reaches the ribs and hides the figure. This keeps a share of it: in front, more at the sides, more behind."""
    part = f.parts[at]
    g, w = part['p'].reshape(10, 44, 3), part['w'].reshape(10, 44, -1)
    a = np.linspace(0, 2 * np.pi, 44, endpoint=False)
    keep = reach[0] + reach[1] * np.sin(a) ** 2 + reach[2] * ((1 - np.cos(a)) / 2) ** 3
    row = np.linspace(0, 1, 10)[:, None] * keep * 9
    i = np.minimum(row.astype(int), 8)
    k, j = (row - i)[..., None], np.arange(44)
    part['p'], part['w'] = ((m[i, j] * (1 - k) + m[i + 1, j] * k).reshape(440, -1) for m in (g, w))
    part['q'], part['n'] = part['p'], kit.normals(part['p'], part['faces'])
    del f.parts[at + 1]                                            # its inner hem no longer fits
    inner = part['p'].reshape(10, 44, 3)[-5:] - part['n'].reshape(10, 44, 3)[-5:] * np.linspace(.006, .003, 5)[:, None, None]
    f.grid(inner, f.rect(60, 24, cloth(lining)), part['w'][-220:], closed=True)


def wrap(f, color):
    """The first, looser turn of the scarf. It lies on the shoulders and closes the neck of the cape."""
    c = f.body.bone_at['Neck'] + [0, -.010, -.004]
    a, q = np.linspace(0, 2 * np.pi, 32, endpoint=False), np.linspace(0, 2 * np.pi, 11)
    front = np.cos(a)
    rows = []
    for k in q:
        lump = 1 + .16 * np.sin(4 * a + 2 * k) + .10 * np.sin(7 * a - k)
        out, up = .027 * lump * math.cos(k), .026 * lump * math.sin(k)
        rows.append(np.stack([c[0] + (.084 + out) * np.sin(a), c[1] - (.070 + out) * front, c[2] - .022 * front + .004 * np.sin(3 * a) + up], -1))
    rows = np.array(rows)
    w = f.body.weights_near(rows.reshape(-1, 3), only=['Chest', 'Neck'])
    f.grid(rows, f.rect(240, 60, cloth(color, lambda s: .9 * ease(.1, .7, np.sin(s.v * 2 * np.pi * 3 + 4 * np.sin(s.u * 2 * np.pi * 2))), depth=.6)), w, closed=True)


def satchel(f, over, near, sway):
    """A small stiff bag with a buckled flap, against the left hip."""
    z, wide, high = .845, .078, .066
    hit = over.ray_cast(Vector((1, .015, z)), Vector((-1, 0, 0)))[0]
    lean = np.array([-.16, 0, 1.0]) / math.hypot(.16, 1)          # along the slope of the skirt
    c, out, ahead = np.array([hit.x + .004, .015, z]), np.array([lean[2], 0, -lean[0]]), np.array([0, 1.0, 0])
    a = np.linspace(0, 2 * np.pi, 24, endpoint=False)
    box = lambda t: np.sign(t) * np.abs(t) ** .38  # noqa: E731
    sheet = lambda d, k, up=0: c + out * d + np.outer(box(np.cos(a)) * wide * k, ahead) + np.outer(box(np.sin(a)) * high * k + up, lean)  # noqa: E731
    seam = lambda s: [('D8B98A', .8 * ease(.2, .7, np.sin(s.u * 260)) * np.exp(-((s.v - .72) / .02) ** 2))]  # noqa: E731
    hide = f.rect(150, 60, leather('7A5233', seam))
    hold = lambda g: moves_with(g, near, sway)  # noqa: E731
    g = np.array([sheet(0, .93), sheet(.004, 1), sheet(.040, 1), sheet(.047, .95), sheet(.049, .5)])
    f.grid(g, hide, hold(g), closed=True, caps=True)
    # the flap comes over the top and hangs down two thirds of the front
    u = np.linspace(-1, 1, 7)
    lines = [(-.002, .92), (.004, 1.07), (.026, 1.10), (.050, 1.05), (.057, .80), (.057, .20), (.056, -.22), (.050, -.24)]
    g = np.array([[c + out * d + ahead * x * wide * 1.03 * (1 - .12 * max(0, .3 - h) * abs(x) ** 3) + lean * (h * high + (.10 * high * x * x if h < 0 else 0)) for x in u] for d, h in lines])
    flap = f.rect(80, 80, leather('5F3D26', lambda s: [('C9A878', .75 * ease(.2, .7, np.sin((s.u + s.v) * 150)) * np.exp(-((np.minimum(np.minimum(s.u, 1 - s.u), 1 - s.v) - .07) / .012) ** 2))]))
    f.grid(g, flap, hold(g))
    f.grid(g - out * .003, flap, hold(g), flip=True)
    g = np.array([[c + out * .0605 + ahead * x * .009 + lean * h * high for x in (-1, 1)] for h in (.35, -.10, -.45)])
    f.grid(g, flap, hold(g))
    g = np.array([[c + out * .063 + ahead * x * .015 + lean * (-.08 + h) * high for x in (-1, 0, 1)] for h in (.2, 0, -.2)])
    f.grid(g, f.rect(24, 24, lambda s: mix(np.broadcast_to(rgb(TRIM), (len(s.u), 3)), rgb('3A2416'), ease(.28, .24, np.maximum(np.abs(s.u - .5), np.abs(s.v - .5))))), hold(g))


def hung(p, top):
    k = ease(top - .015, top - .20, p[:, 2]) * .95
    left = ease(-.10, .10, p[:, 0])
    w = np.zeros((len(p), len(BONES)))
    w[:, BONES.index('Hips')], w[:, BONES.index('UpperLeg.L')], w[:, BONES.index('UpperLeg.R')] = 1 - k, k * left, k * (1 - left)
    return w


def strap(f, over, near, sway):
    """From the right shoulder to the satchel on the left hip, lying on whatever is worn there."""
    from floor_024_folk_kit import unit
    way = np.array([(.185, .93), (.150, 1.00), (.095, 1.09), (.03, 1.19), (-.03, 1.29), (-.070, 1.38)])
    rows = []
    for side in (-1, 1):
        half = []
        for t in np.linspace(0, 1, 16):
            x, z = (np.interp(t, np.linspace(0, 1, len(way)), way[:, k]) for k in (0, 1))
            hit = over.ray_cast(Vector((x, side, z)), Vector((0, -side, 0)))
            y = hit[0].y if hit[0] else half[-1][1] if half else side * .02
            half.append([x, y + side * .007, z])
        rows.append(half)
    line = np.array(rows[0] + rows[1][::-1])
    for _ in range(3):
        line[1:-1] = line[1:-1] * .5 + (line[2:] + line[:-2]) * .25
    d = unit(np.gradient(line, axis=0))
    out = unit(line - np.c_[line[:, 0] * .55, np.full(len(line), .01), np.minimum(line[:, 2], 1.26)])
    side = unit(np.cross(d, out))
    out = np.cross(side, d)
    g = np.stack([line + side * a + out * b for a, b in ((-.015, -.003), (-.013, .003), (.013, .003), (.015, -.003))], 1)
    w = f.body.weights_near(line, only=['Chest', 'Spine', 'Hips'])
    low = line[:, 2] < 1.0
    w[low] = moves_with(line[low], near, sway)
    f.grid(g, f.rect(18, 190, leather('4A3222', lambda s: [('B89468', .7 * ease(.2, .7, np.sin(s.v * 420)) * ease(.05, .02, np.abs(np.abs(s.u - .5) - .24)))])), np.repeat(w, 4, 0), flip=False)


def without_specks(shade, wide=19):
    """Fills dark spots narrower than `wide` pixels: rays that catch a corner of the belt or the mantle leave them on pale cloth."""
    def sweep(a, best, axis):
        r = wide // 2
        pad = np.pad(a, [(r, r) if i == axis else (0, 0) for i in range(2)], mode='edge')
        return best(np.lib.stride_tricks.sliding_window_view(pad, wide, axis=axis), axis=-1)
    for best in (np.max, np.min):
        for axis in (0, 1):
            shade = sweep(shade, best, axis)
    return shade


def finish(f, pale=()):
    """Bakes the picture and gives every group of weights its name in our skeleton. pale: rects cleaned of baked specks."""
    used = sorted({p['rect'] for p in f.parts})
    f.rects = [f.rects[i] for i in used]
    for p in f.parts:
        p['rect'] = used.index(p['rect'])
    bake, clean = f._bake, [used.index(i) for i in pale]

    def cleaned(*args):
        shade = bake(*args)
        for r in (f.rects[i] for i in clean):
            at = np.s_[r['y']:r['y'] + r['h'], r['x']:r['x'] + r['w'], 0]
            shade[at] = without_specks(shade[at])
        return shade
    f._bake = cleaned
    ob = f.build(tint=(.55, .60, .62))['Body']
    PLACED[:] = f.rects
    for g in ob.vertex_groups:
        g.name = name(g.name)
    return ob
