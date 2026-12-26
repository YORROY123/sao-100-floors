"""Huo Lan's body, clothes and sabre: the CC0 base body and the cloth tools of floor 24, through dress.py of the lamp-rounder.

Everything here is painted into one 1024 picture. The face and the hair are in build.py.
AI-assisted, human_reviewed: false.
"""
import math
from pathlib import Path
import sys

import numpy as np
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'lamp_rounder'))
import dress as wei  # noqa: E402
from dress import BONES, Body, Figure, belt, boots, cloth, ease, kit, leather, levels, mix, moves_with, rgb, rough, shadow, shawl, shirt, skirt, solid, trousers, waistcoat  # noqa: E402
from floor_024_folk_kit import stroke, unit  # noqa: E402
from floor_024_folk_wear import ARM, hang, ring, sleeve, sleeve_paint, waistband  # noqa: E402

BONES.remove('Lantern')
BONES += ['Cape1', 'Cape2', 'Cape3']
places, Painted, PLACED = wei.places, wei.Painted, wei.PLACED

IVORY, DARK, GOLD, GREEN, RUST, HIDE = 'E6DAC0', '34363F', 'BD8E3E', '1F4F40', '8E3A2C', '6E4530'
BLADE = .74
PAINTS = dict(brass=(60, 50, wei.metal(GOLD)), grip=(50, 70, leather('4A2E22', lambda s: [('241510', .9 * ease(.6, .9, np.sin(s.v * 75 + s.u * 6.3)))])))


# an athlete: open shoulders, a narrow waist, strong hips and thighs
SINK = .040   # how far the head comes down, see build.sink
LEG, TRUNK = 1.155, .958   # longer legs, a shorter trunk: the head stays where the face is built
BUILD = dict(wei.BUILD, hips=(1.13, 1.08, TRUNK), spine=(.95, .98, TRUNK), chest=(1.04, 1.04, TRUNK), upperChest=(1.15, 1.06, TRUNK), leftUpperLeg=(1.13, 1.13, LEG), leftLowerLeg=(1.08, 1.08, LEG),
             leftShoulder=(1.16, 1.08, 1.08), leftUpperArm=(1.14, 1.10, 1.10), leftLowerArm=(1.12, 1.08, 1.08))


PALE = []   # rects of ivory cloth, where a baked speck shows


def finish(f):
    return wei.finish(f, PALE)


def person():
    root = Path(__file__).resolve().parents[1] / 'data/floor_024_folk_female.npz'
    return Figure('HuoLan', Body(root, BUILD, wei.POSE, dict(flat=.35)))


def front(s):
    """The tunic closes aslant, from her left collar to the right hip, with three toggles."""
    x, z = s.q[:, 0], s.q[:, 2]
    v = LEVEL
    line = [(.050, v['neck'] - .045), (.012, v['neck'] - .14), (-.045, v['waist'] + .06), (-.085, v['waist'] - .10)]
    on = s.q[:, 1] < .01
    out = [(shadow(rgb(IVORY), .5), on * stroke(x, z, [(a - .009, b, .0022) for a, b in line], .0012)), (GOLD, on * stroke(x, z, [(a, b, .0062) for a, b in line], .0008))]
    for a, b in ((.018, v['neck'] - .125), (-.014, v['waist'] + .125), (-.043, v['waist'] + .065)):
        out.append((GREEN, on * stroke(x, z, [(a - .020, b - .004, .0042), (a + .022, b + .004, .0042)], .0008)))
        out.append((GOLD, on * ease(.0075, .0062, np.hypot(x - a - .022, z - b - .004))))
    return out


LEVEL = {}


def dress(f):
    b, v = f.body, levels(f.body)
    LEVEL.update(v)
    shirt(f, DARK, (.060, .030, .052, .02), low=.105, room=.004)
    pants = len(f.parts)
    legs = trousers(f, '3A3C46', .262)
    body = len(f.parts)
    vest = waistcoat(f, IVORY, deep=.09, hem=.085, count=0, sign=front, bound=GOLD, room=.9)
    z = vest[0][:, 2].min() + .030
    tunic = f.rects[f.parts[body]['rect']]
    ivory = tunic['paint']                                         # what shows between mantle and collar is mantle
    # the kit draws a full second tone on cloth that looks down; under the chest a third of it is enough, the light does the rest
    lift = .20 * (rgb(IVORY) - shadow(rgb(IVORY), .68))
    soft = lambda s: ivory(s) + (2.5 * ease(-.12, -.42, s.n[:, 2]) * ease(z, z + .02, s.q[:, 2]))[:, None] * lift  # noqa: E731
    tunic['paint'] = lambda s: mix(soft(s), rgb('183F33'), ease(.112, .104, np.hypot(s.q[:, 0], s.q[:, 1] - .012)) * ease(v['neck'] - .075, v['neck'] - .068, s.q[:, 2]))
    # a dark undersleeve to the wrist and a wide ivory one that ends above the elbow
    under, over = f.rect(120, 150, sleeve_paint(DARK, long=.55)), f.rect(150, 110, trimmed(sleeve_paint(IVORY, long=.22)))
    PALE[:] = [f.parts[body]['rect'], over]
    arms = []
    for side in ('left', 'right'):
        at = len(f.parts)
        sleeve(f, side, 2.92, ([0, .3, .6, .85, 1], [.006, .009, .012, .009, .006]), under, solid(vest), start=.42, rows=18)
        sleeve(f, side, 1.80, ([0, .3, .7, 1], [.010, .017, .023, .030]), over, solid(vest), start=.40, rows=11, cols=16, weave=.005)
        arms.append((f.parts[at + 1]['p'], f.parts[at + 1]['faces']))
        inner = f.parts[at + 1]['p'].reshape(11, 16, 3)
        cuff = inner[-4:] + (inner[-4:].mean(1, keepdims=True) - inner[-4:]) * .10
        f.grid(cuff, f.rect(24, 24, cloth('8C7F66')), f.parts[at + 1]['w'][-64:], closed=True, flip=side == 'left')
        bracer(f, side)
    limbs = b.w[:, [i for i, n in enumerate(BONES) if n.split('.')[0] in ('UpperArm', 'LowerArm', 'Hand', 'Fingers', 'Tips')]].sum(1) > .2
    trunk = b.p, b.faces[(b.labels == 'body') & ~limbs[b.faces].any(1)]
    near, sway = panels(f, (trunk, vest, legs), z)
    # below the skirt the trousers lie tight, so a bent hip does not push them through it
    p = f.parts[pants]['p']
    n = kit.normals(p, f.parts[pants]['faces'])
    f.parts[pants]['p'] = p - n * (.016 * ease(z - .30, z - .20, p[:, 2]) * ease(.03, .07, np.abs(p[:, 0])))[:, None]
    first = len(f.parts)
    boots(f, '4B3226', .40, wide=1.0, toe=.98)
    for part in f.parts[first:]:                                   # soles that bend at the ball of the foot
        for tag in ('.L', '.R'):
            foot, toe, y = BONES.index('Foot' + tag), BONES.index('Toe' + tag), b.bone_at['Toe' + tag][1]
            k = ease(y + .022, y - .022, part['p'][:, 1])
            part['w'] = np.array(part['w'])
            part['w'][:, toe], part['w'][:, foot] = part['w'][:, foot] * k, part['w'][:, foot] * (1 - k)
    wei.lined(f, first, '35241B')
    f.shell(('body', 'hand'), [lambda q: np.abs(q[:, 0]) - v['hand'] + .055], .0020, f.rect(190, 110, leather('5A3A28', lambda s: [
        ('2C1B12', .8 * np.exp(-((np.abs(s.q[:, 0]) - v['hand'] - .046) / .0016) ** 2))])), smooth=1, rim=.003)
    wei.wrists(f, '2A2C36', .011)
    # a wide sash, a belt on it, and the end of the sash hanging over the left thigh
    first = len(f.parts)
    waistband(f, solid(vest, near), z + .012, RUST, .082, out=.009, rect=f.rect(200, 36, cloth(RUST, lambda s: .9 * ease(.25, .8, np.sin(s.v * 17 + 2.2 * np.sin(s.u * 19))))))
    sash = f.parts[first]
    rim, w = sash['p'][-32:], sash['w'][-32:]
    f.grid(np.array([rim, rim * [.70, .70, 1] + [0, 0, .004]]), sash['rect'], np.r_[w, w], closed=True, span=(0, 1, .9, 1), flip=True)
    belt(f, ((sash['p'], sash['faces']),), z + .008, '3E281C', buckle=GOLD, tall=.028)
    tail(f, solid(vest, near), near[0], sway, z)
    at = len(f.parts)
    thick = [(p + kit.normals(p, np.asarray(q)) * .010, q) for p, q in (vest, *arms)]   # room for the cape over the seams
    shawl(f, [*thick, (b.p, b.faces[b.labels == 'body'])], GREEN, GOLD, tied=False)
    mantle = f.parts[at]
    wei.shorten(f, at, (.50, .12, .30), '163A2F')
    cape(f, mantle)
    collar(f)
    plates(f, mantle)
    sabre(f)
    return z


def trimmed(paint):
    return lambda s: mix(mix(paint(s), rgb(GOLD), ease(.905, .915, s.v) * ease(.975, .965, s.v)), shadow(rgb(IVORY), .5), .8 * np.exp(-((s.v - .895) / .006) ** 2))


def bracer(f, side):
    """Stiff leather round the forearm, with three straps."""
    _, c, d, flesh = f.body.limb([side + j for j in ARM], 2.20, 2.90, 9)
    a = np.linspace(0, 2 * np.pi, 16, endpoint=False)
    rows = []
    for t, out in ((0, .008), (.01, .018), (.10, .019), (.5, .017), (.9, .015), (.99, .015), (1, .006)):
        q, m, r = (np.array([np.interp(t * 8, range(9), k[:, j]) for j in range(k.shape[1])]) for k in (d, c, flesh[:, None]))
        u = unit(np.array([1.0, 0, 0]) - unit(q) * unit(q)[0])
        rows.append(m + (r[0] + out) * (np.cos(a)[:, None] * u + np.sin(a)[:, None] * np.cross(unit(q), u)))
    tag = '.L' if side == 'left' else '.R'
    # stiff: the whole of it turns with the forearm, only the end gives way to the wrist
    w = f.body.weights_near(np.array(rows).mean(1), count=12, only=['LowerArm' + tag, 'Hand' + tag])
    band = lambda s: sum(np.exp(-((s.v - k) / .035) ** 4) for k in (.22, .50, .78))  # noqa: E731
    f.grid(np.array(rows), f.rect(150, 100, leather(HIDE, lambda s: [('2E1B12', .85 * band(s)), (GOLD, band(s) * ease(.035, .025, np.abs(s.u - .30))), ('B98A5E', .6 * np.exp(-((np.minimum(s.v, 1 - s.v) - .06) / .012) ** 2))])),
           np.repeat(w, 16, 0), closed=True)
    inner = f.rect(40, 16, leather('3A2419'))                      # both open ends have an inside
    axis = [r.mean(0) for r in rows]
    for i, j in ((0, 3), (-1, 3)):
        deep = axis[i] + (axis[j] - axis[i]) * .35
        ends = [rows[i], deep + (rows[i] - axis[i]) * .84]
        f.grid(np.array(ends if i else ends[::-1]), inner, np.repeat(w[[i, i]], 16, 0), closed=True)


def panels(f, under, z):
    """The skirt of the tunic: two halves, open in front and behind, so that each goes with its own leg."""
    long, _ = skirt(f, under, IVORY, z, .60, .235, .014, 5, GOLD, rows=11, cols=48)
    rect = f.parts[-2]['rect']
    del f.parts[-2:]
    PALE.append(rect)
    paint = f.rects[rect]['paint']
    f.rects[rect]['paint'] = lambda s: mix(mix(paint(s), rgb(IVORY), ease(.40, .28, s.v) * ease(.05, .09, s.v)), rgb(GOLD), ease(.0125, .0105, np.minimum(np.minimum(s.u, 1 - s.u), np.abs(s.u - .5))) * ease(.05, .1, s.v))
    lining = f.rect(120, 60, cloth(RUST, lambda s: .7 * ease(.1, .8, np.sin(s.u * 2 * np.pi * 9))))
    g = long[0].reshape(11, 48, 3)
    g = np.concatenate([g, g[:, :1]], 1)
    turn = np.linspace(0, 48, 49)
    points, weights, faces, start = [], [], [], 0
    for side in (0, 1):
        half = []
        for i, row in enumerate(g):
            gap = np.interp(i / 10, [0, .25, 1], [-.5, .1, 1.5])
            at = np.linspace(side * 24 + gap, side * 24 + 24 - gap, 25)
            half.append(np.stack([np.interp(at % 48, turn, row[:, k]) for k in range(3)], 1) + (0 if side else unit(row[0] * [0, 1, 0]) * 0))
        half = np.array(half)
        p = half.reshape(-1, 3)
        k = ease(z - .005, z - .13, p[:, 2]) * .96
        w = np.zeros((len(p), len(BONES)))
        w[:, BONES.index('Hips')], w[:, BONES.index('UpperLeg.R' if side else 'UpperLeg.L')] = 1 - k, k
        f.grid(half, rect, w, span=(side * .5, side * .5 + .5, 0, 1), flip=True)
        faces.append(f.parts[-1]['faces'] + start)
        inside = half - unit((half - [0, .012, 0]) * [1, 1, 0]) * np.linspace(.001, .005, 11)[:, None, None]
        f.grid(inside, lining, w)
        points.append(p); weights.append(w); start += len(p)
    return (np.concatenate(points), np.concatenate(faces)), np.concatenate(weights)


def tail(f, over, near, sway, z):
    rows = []
    for t in np.linspace(0, 1, 9):
        row = []
        for x in np.linspace(-1, 1, 5):
            at = np.array([.098 + .020 * t + x * (.022 + .014 * t), 0, z + .02 - .30 * t + .012 * x * t])
            hit = over.ray_cast(Vector((at[0], -1, at[2])), Vector((0, 1, 0)))[0]
            at[1] = (hit.y if hit else rows[-1][0][1]) - .016 + .003 * math.cos(x * 5)
            row.append(at)
        rows.append(row)
    g = np.array(rows)
    for _ in range(2):
        g[1:-1, :, 1] = np.minimum(g[1:-1, :, 1], (g[:-2, :, 1] + g[2:, :, 1]) / 2)
    rect = f.rect(50, 120, cloth(RUST, lambda s: .8 * ease(.3, .8, np.sin(s.u * 14 + 1.5 * np.sin(s.v * 4))), lambda s: [(GOLD, ease(.84, .85, s.v) * ease(.89, .88, s.v)), (shadow(rgb(RUST), .5), ease(.92, .93, s.v) * ease(.1, .5, np.sin(s.u * 50)))]))
    w = moves_with(g, near, sway)
    f.grid(g + [0, .004, 0], rect, w)
    f.grid(g, rect, w, flip=True)                                  # the sheet that looks forward lies in front


CAPE = [Vector((0, .135, 1.365)), Vector((0, .185, 1.17)), Vector((0, .215, .97)), Vector((0, .235, .77))]


def cape(f, mantle):
    """The long part. It leaves from below the mantle and is carried by three bones."""
    top = mantle['p'].reshape(10, 44, 3)
    m = 29
    u = np.linspace(-1, 1, m)
    fold = np.cos(u * 17 + .6) * .7 + np.cos(u * 27) * .3
    rows, zs = [], np.linspace(1.335, .735, 13)
    for i, z in enumerate(zs):
        t = i / 12
        turn = u * (1.18 - .22 * t)
        wide, deep = .172 + .085 * t, np.interp(z, [.735, .97, 1.17, 1.335], [.240, .212, .166, .100])
        k = .004 + .015 * t
        # a pleat pushes only outwards, never into the back
        rows.append(np.stack([np.sin(turn) * (wide + k * fold), np.cos(turn) * deep + k * (fold + .6) - .004, np.full(m, z) - .014 * t * np.cos(u * 6)], -1))
    g = np.array(rows)
    # the first rows stay inside the mantle
    p, w = g.reshape(-1, 3), np.zeros((13 * m, len(BONES)))
    marks = [('Chest', 1.36), ('Cape1', 1.25), ('Cape2', 1.06), ('Cape3', .87)]
    for (a, za), (c, zc) in zip(marks, marks[1:]):
        inside = (p[:, 2] <= za) & (p[:, 2] > zc)
        s = ((za - p[:, 2]) / (za - zc))[inside]
        w[inside, BONES.index(a)], w[inside, BONES.index(c)] = 1 - s, s
    w[p[:, 2] <= .87, BONES.index('Cape3')] = 1
    tone = rgb(GREEN)
    pleat = lambda s: np.cos((s.u * 2 - 1) * 17 + .6) * .7 + np.cos((s.u * 2 - 1) * 27) * .3  # noqa: E731
    edge = lambda s: np.minimum(np.minimum(s.u, 1 - s.u) * 1.0, (1 - s.v) * 1.2)  # noqa: E731
    rect = f.rect(330, 300, cloth(GREEN, lambda s: .85 * ease(-.25, -.42, pleat(s) + .5 * ease(.4, 0, s.v)), lambda s: [
        (tone * 1.22 + .02, .5 * ease(.55, .8, pleat(s)) * ease(.1, .5, s.v)), (GOLD, ease(.018, .022, edge(s)) * ease(.044, .040, edge(s)))]))
    f.grid(g, rect, w, flip=False)
    n = kit.normals(p, f.parts[-1]['faces']).reshape(g.shape)
    f.grid(g - n * .005, f.rect(130, 110, cloth(RUST, lambda s: .8 * ease(-.1, -.4, pleat(s)))), w, flip=True)


def collar(f):
    """A soft roll of cloth that closes the neck of the mantle, and its clasp."""
    c = f.body.bone_at['Neck'] + [0, -.008, .006]
    a, q = np.linspace(0, 2 * np.pi, 32, endpoint=False), np.linspace(0, 2 * np.pi, 10)
    rows = []
    for k in q:
        lump = 1 + .10 * np.sin(3 * a + 2 * k)
        out, up = .025 * lump * math.cos(k), .027 * lump * math.sin(k)
        rows.append(np.stack([c[0] + (.080 + out) * np.sin(a), c[1] - (.068 + out) * np.cos(a), c[2] - .014 * np.cos(a) - .006 + up], -1))
    rows = np.array(rows)
    f.grid(rows, f.rect(200, 46, cloth(GREEN, lambda s: .8 * ease(.1, .7, np.sin(s.v * 2 * np.pi * 2 + 3 * np.sin(s.u * 2 * np.pi * 2))))), f.body.weights_near(rows.reshape(-1, 3), only=['Chest', 'Neck']), closed=True)
    at = rows[:, 0][np.argmin(rows[:, 0, 1])] + [0, -.001, -.010]
    t = np.linspace(0, 2 * np.pi, 16, endpoint=False)
    disc = lambda s: mix(wei.metal(GOLD)(s), rgb(RUST), ease(.62, .66, s.v))  # noqa: E731
    f.grid(np.array([[at + [math.cos(x) * r, y, math.sin(x) * r] for x in t] for r, y in ((.021, .006), (.021, -.004), (.017, -.008), (.012, -.007), (.011, -.010), (.004, -.012))]), f.rect(40, 40, disc), 'Chest', closed=True, caps=True)


def plates(f, mantle):
    """Three steel lames over the right shoulder, on the mantle."""
    tree, c = solid((mantle['p'], mantle['faces'])), f.body.bone_at['UpperArm.R'] + [.02, 0, -.02]
    steel = f.rect(130, 60, lambda s: mix(wei.metal('6A737D')(s), rgb(GOLD), np.maximum(ease(.80, .84, s.v), ease(.035, .025, np.minimum(s.u, 1 - s.u)))))
    for i, (a, b) in enumerate(((66, 104), (38, 76), (10, 48))):
        rows = []
        for t in np.linspace(0, 1, 5):
            up = math.radians(a + (b - a) * (1 - t))
            row = []
            for q in np.linspace(-1.02, 1.02, 13):
                d = np.array([-math.cos(up), 0, math.sin(up)]) * math.cos(q) + np.array([0, -math.sin(q), 0])
                hit = tree.ray_cast(Vector(c + d * .35), Vector(-d), .35)
                row.append(.35 - hit[3] if hit[0] else np.nan)
            rows.append((up, row))
        r = np.array([x[1] for x in rows])
        r = np.where(np.isnan(r), np.nanmax(r), r)
        r = np.maximum(r, r.max() * .93) + .009 + .003 * (2 - i) + np.linspace(0, .006, 5)[:, None]
        g = np.array([[c + r[j, k] * (np.array([-math.cos(up), 0, math.sin(up)]) * math.cos(q) + np.array([0, -math.sin(q), 0])) for k, q in enumerate(np.linspace(-1.02, 1.02, 13))] for j, (up, _) in enumerate(rows)])
        w = moves_with(g[2:3, 6:7], mantle['p'], mantle['w']).repeat(65, 0)
        out = kit.normals(g.reshape(-1, 3), np.array([[j * 13 + k, j * 13 + k + 1, j * 13 + k + 14, j * 13 + k + 13] for j in range(4) for k in range(12)])).reshape(g.shape)
        wrong = ((out * (g - c)).sum(-1).mean() < 0)
        f.grid(g, steel, w, flip=bool(wrong))
        f.grid(g - (out if not wrong else -out) * .003, steel, w, flip=not wrong, span=(0, 1, .1, .2))


GRIP = np.array([-.5, 0, 1.0])


def sabre(f):
    """Broad, single-edged, curved towards the back. The edge looks to -Y, the point along +Z."""
    n = 17
    rows = []
    for i in range(n):
        u = i / (n - 1)
        spine = .020 + .075 * u ** 2.2
        wide = (.062 + .046 * math.sin(min(u, .78) / .78 * math.pi * .5)) * (1 if u < .80 else max(1 - ((u - .80) / .20) ** 1.7, .02))
        t = .0055 * (1 - .55 * u)
        flat = spine - wide * .68
        rows.append([(x, y, .078 + BLADE * u) for x, y in ((t, spine), (t, flat), (0, spine - wide), (-t, flat), (-t, spine), (t, spine))])
    g = np.array(rows) + GRIP

    def steel(s):
        k = s.u * 5
        side = np.where(k < 2.5, k, 5 - k - 1)                     # the same picture on both faces: 0 back, 1 bevel, 2 edge
        out = rgb('BAC2CB') * (1 + .05 * rough(s.p * [1, 1, .15], 60, 3))[:, None]
        out = mix(out, rgb('C9D0D8'), .8 * ease(.35, .75, np.sin(s.v * 9 + side * 1.4)))
        out = mix(out, rgb('66707C'), .8 * np.exp(-((side - .30) / .07) ** 2) * ease(.72, .66, s.v))
        wave = 1.02 + .10 * np.sin(s.v * 34) + .05 * np.sin(s.v * 61)
        out = mix(out, rgb('EEF2F5'), ease(wave - .03, wave + .03, side))
        return mix(out, rgb('5C636D'), ease(4.0, 4.05, k))
    rect = f.rect(110, 300, steel)
    for i in range(5):                                             # every face has its own normals, so the ridges stay crisp
        f.grid(g[:, i:i + 2], rect, 'Staff', span=(i / 5, (i + 1) / 5, 0, 1), flip=True)
