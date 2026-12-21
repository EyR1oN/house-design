"""Per-fixture direct light for the interactive viewer. Same dependencies as bake_viewer_lighting."""
from collections import defaultdict
import gzip
import json
import struct

from bake_viewer_lighting import (np, gaussian_filter, EmbreeScene, TriangleMesh, geometry,
                                  sources, illuminate, SHAPE, ORIGIN, STEP, VIEWER)


def bake():
    accents, night = [], []
    scene = EmbreeScene()
    TriangleMesh(scene, np.concatenate([t for floor in (1, 2) for t in geometry(floor, accents, night)]))
    grid = np.indices(SHAPE[::-1], dtype='f')[::-1].reshape(3, -1).T
    xyz = np.ascontiguousarray((grid + .5) * STEP + np.array(ORIGIN, 'f'))
    groups = defaultdict(list)
    for key, channel, center, strength, radius in sources(accents, night):
        groups[key, channel].append((center, strength, radius))
    fields, payload = [], bytearray()
    for (key, channel), lights in groups.items():
        field = np.zeros(len(xyz), 'f')
        for center, strength, radius in lights:
            illuminate(scene, xyz, field, center, strength, radius)
        blurred = gaussian_filter(field.reshape(SHAPE[::-1]), 1.7 if channel == 2 else 1.18)
        # Store only the lit box. Runtime combines independent transmittances.
        pixels = np.rint((1 - np.exp(-blurred)) * 255).astype('u1')
        if not pixels.any():
            print('No lit samples:', key)
            continue
        bounds = [(int(axis.min()), int(axis.max()) + 1) for axis in np.nonzero(pixels)]
        box = pixels[tuple(slice(a, b) for a, b in bounds)]
        fields.append(dict(key=key, channel=channel, origin=[a for a, _ in reversed(bounds)],
                           size=list(reversed(box.shape))))
        payload.extend(box.tobytes())
    head = json.dumps(dict(shape=SHAPE, fields=fields), separators=(',', ':')).encode()
    out = gzip.compress(struct.pack('<I', len(head)) + head + payload, compresslevel=6, mtime=0)
    (VIEWER / 'circuits.bin.gz').write_bytes(out)
    print('Baked', len(fields), 'fields, bytes:', len(payload), 'compressed:', len(out))


if __name__ == '__main__':
    bake()
