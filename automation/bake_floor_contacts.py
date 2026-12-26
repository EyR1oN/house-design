"""Bake near-floor contact shadows after model or dining layout edits."""
import gzip
import struct
import numpy as np
from scipy.ndimage import gaussian_filter
from embreex.mesh_construction import TriangleMesh
from embreex.rtcore_scene import EmbreeScene
from bake_viewer_lighting import geometry, UPPER, VIEWER, ORIGIN, SHAPE, STEP


def contacts(level, layout):
    scene = EmbreeScene()
    TriangleMesh(scene, np.concatenate(list(geometry(level, [], [], layout))))
    # Four samples per light-volume cell in X and Z. Above the 11 mm rugs.
    w, _, d = SHAPE
    z, x = np.indices((d*4, w*4), dtype='f')
    points = np.column_stack((ORIGIN[0]+(x.ravel()+.5)*STEP/4,
                              np.full(x.size, (level-1)*UPPER+.015, 'f'),
                              ORIGIN[2]+(z.ravel()+.5)*STEP/4))
    shadow = np.zeros(len(points), 'f')
    rays = np.empty_like(points)
    count = 32
    for i in range(count):
        y = np.sqrt((i+.5)/count)
        angle = i*2.39996323
        r = np.sqrt(1-y*y)
        rays[:] = [r*np.cos(angle),y,r*np.sin(angle)]
        distance = scene.run(points, rays, query='DISTANCE')
        shadow += .64*np.exp(-distance/.22) + .36*np.exp(-distance/.67)
    # A second slice shares the first slice's layout selection. A moving
    # console therefore leaves no permanent sun shadow on the floor.
    sunlight = np.zeros(len(points), 'f')
    for i in range(12):
        r = .019 * np.sqrt((i+.5) / 12)
        rays[:] = [.41 + r*np.cos(i*2.4), .52 + r*np.sin(i*2.4), -.88]
        sunlight += (scene.run(points, rays, query='DISTANCE') > 20) / 12
    sunlight = gaussian_filter(sunlight.reshape(x.shape), .95)
    field = gaussian_filter(shadow.reshape(x.shape)/count, .78)
    print('Floor contacts', level, layout, flush=True)
    return np.rint(np.clip([field, sunlight], 0, 1)*85).astype('u1')*3


if __name__ == '__main__':
    channels = [contacts(1, layout) for layout in ('daily','folded','guests')]
    channels.append(contacts(2, None))
    _, h, w = channels[0].shape
    raw = struct.pack('<2I',w,h) + np.stack(channels, axis=-1).tobytes()
    (VIEWER/'contacts.bin.gz').write_bytes(gzip.compress(raw, compresslevel=6, mtime=0))
