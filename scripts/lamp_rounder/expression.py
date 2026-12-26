"""The face in motion: shapes of the drawn features (morph targets) and their course in every clip.

The features are drawn on the skin, so a shape only moves the drawing: a lid that waits behind the lashes, the lash line, the
brows, the line of the mouth and a dark mouth that waits behind it. The skin itself stays.
AI-assisted, human_reviewed: false.
"""
import json
import struct

SHAPES = ('Blink', 'Smile', 'Stern', 'Raise', 'Open')
STEP = 1 / 30


def add(body, name, index, delta):
    keys = body.shapes[name]
    keys[index] = keys[index] + delta if index in keys else delta.copy()


def smooth(x):
    x = min(max(x, 0), 1)
    return x * x * (3 - 2 * x)


def course(T, keys, blinks=()):
    """keys: [(second, {shape: amount})], a shape that is not named is 0. blinks: seconds at which the eyes shut."""
    n = max(round(T / STEP), 1)
    rows = []
    for i in range(n + 1):
        t = T * i / n
        k = max((j for j, (at, _) in enumerate(keys) if at <= t + 1e-9), default=0)
        (t0, a), (t1, b) = keys[k], keys[min(k + 1, len(keys) - 1)]
        q = smooth((t - t0) / (t1 - t0)) if t1 > t0 else 0
        now = [a.get(s, 0) * (1 - q) + b.get(s, 0) * q for s in SHAPES]
        for at in blinks:                                          # quick to shut, slower to open
            d = t - at
            now[0] = max(now[0], smooth((d + .07) / .07) if d < 0 else 1 - smooth((d - .04) / .14))
        rows.append((t, now))
    return rows


def write(path, face, clips):
    """Adds the weights of the shapes to the clips of a finished GLB. clips: {clip: (seconds, keys, blinks)}."""
    raw = open(path, 'rb').read()
    size = struct.unpack('<I', raw[12:16])[0]
    doc, data = json.loads(raw[20:20 + size]), bytearray(raw[28 + size:])
    node = next(i for i, n in enumerate(doc['nodes']) if n.get('name') == face)
    mesh = doc['meshes'][doc['nodes'][node]['mesh']]
    assert mesh['extras']['targetNames'] == list(SHAPES), mesh.get('extras')
    names = {a['name'] for a in doc['animations']}
    assert names == set(clips), names ^ set(clips)

    def store(values, **more):
        while len(data) % 4:
            data.append(0)
        doc['bufferViews'].append(dict(buffer=0, byteOffset=len(data), byteLength=4 * len(values)))
        data.extend(struct.pack(f'<{len(values)}f', *values))
        doc['accessors'].append(dict(bufferView=len(doc['bufferViews']) - 1, componentType=5126, type='SCALAR', count=len(values), **more))
        return len(doc['accessors']) - 1
    for a in doc['animations']:
        a['channels'] = [c for c in a['channels'] if c['target']['path'] != 'weights']
        rows = course(*clips[a['name']])
        times = store([t for t, _ in rows], min=[rows[0][0]], max=[rows[-1][0]])
        a['samplers'].append(dict(input=times, output=store([w for _, row in rows for w in row]), interpolation='LINEAR'))
        a['channels'].append(dict(sampler=len(a['samplers']) - 1, target=dict(node=node, path='weights')))
    while len(data) % 4:
        data.append(0)
    doc['buffers'][0]['byteLength'] = len(data)
    text = json.dumps(doc, separators=(',', ':'), ensure_ascii=False).encode()
    text += b' ' * (-len(text) % 4)
    with open(path, 'wb') as fh:
        fh.write(struct.pack('<III', 0x46546C67, 2, 28 + len(text) + len(data)) + struct.pack('<II', len(text), 0x4E4F534A) + text
                 + struct.pack('<II', len(data), 0x004E4942) + data)
