"""Bake RGBA8 room lighting for both viewers. Run after geometry/fixture changes.

Optional build dependencies: numpy, scipy, embreex 4.4.0.post1.
The site build only needs the checked-in compressed result.
"""
import gzip
import json
import struct
from pathlib import Path

import numpy as np
from embreex.mesh_construction import TriangleMesh
from embreex.rtcore_scene import EmbreeScene
from scipy.ndimage import gaussian_filter
from scipy.spatial.transform import Rotation

from open_stair_exit_viewer import read_glb

ROOT = Path(__file__).resolve().parents[1]
VIEWER = ROOT / 'House_Browser_Viewer'
ORIGIN = (4.96, -.24, -12.93)
SHAPE = (116, 104, 224)  # x, height, -plan y. X varies fastest in WebGL.
STEP = .0625
UPPER = 3.2


def geometry(level, accents, night_accents, layout=None):
    doc, buf = read_glb((VIEWER / f'House_Floor_{level}.glb').read_bytes())

    def values(index, width):
        a = doc['accessors'][index]
        view = doc['bufferViews'][a['bufferView']]
        dtype = np.dtype({5126: '<f4', 5125: '<u4', 5123: '<u2', 5121: 'u1'}[a['componentType']])
        return np.ndarray((a['count'], width), dtype=dtype, buffer=buf,
                          offset=view.get('byteOffset', 0) + a.get('byteOffset', 0),
                          strides=(view.get('byteStride', width * dtype.itemsize), dtype.itemsize))

    def visit(index, parent, extra_seat=False):
        node = doc['nodes'][index]
        name = node.get('name', '')
        # Do not bake a permanent floor shadow for movable passage doors.
        if node.get('extras', {}).get('door_leaf'):
            return
        data = node.get('extras', {})
        if name == 'Walk_Garden' or (level == 2 and name == 'PART_R_STAIRS'):
            return
        # Movable tables only enter the high-resolution pass for a specific layout.
        if data.get('dining_stow') and layout in (None, 'guests'):
            return
        if 'dining_guest' in data:
            if layout is None:
                return
            console = name.startswith('LIB_Dining_Console_')
            if data.get('dining_pivot'):
                if layout != 'daily':
                    return
            elif layout == 'guests':
                if 'dining_extra' in data and not extra_seat:
                    yield from visit(index, parent, True)
                node = dict(node, **data['dining_extra' if extra_seat else 'dining_guest'])
            elif layout == 'folded' and not console:
                return
        if 'matrix' in node:
            local = np.reshape(node['matrix'], (4, 4)).T
        else:
            local = np.eye(4)
            local[:3, :3] = Rotation.from_quat(node.get('rotation', [0, 0, 0, 1])).as_matrix()
            local[:3, :3] *= node.get('scale', [1, 1, 1])
            local[:3, 3] = node.get('translation', [0, 0, 0])
        world = (parent @ local).astype('f')
        for child in node.get('children', []):
            yield from visit(child, world)
        if 'mesh' not in node:
            return
        if name.startswith('R3_LED_Living_'):
            for t in np.linspace(-.45, .45, 8):
                accents.append((world[:3, 3] + t * world[:3, :3].sum(axis=1) - [0, .09, 0], .09, name))
        if name.startswith('R15_Hood_Underside_Light'):
            accents.append((world[:3, 3] - [0, .07, 0], .19, name))
        for p in doc['meshes'][node['mesh']]['primitives']:
            material = doc['materials'][p['material']] if 'material' in p else {}
            if material.get('alphaMode') == 'BLEND' or p.get('mode', 4) != 4:
                continue
            points = values(p['attributes']['POSITION'], 3) @ world[:3, :3].T + world[:3, 3]
            # Portable lamps and built-in strips have no separate outlet
            # coordinates for each emitter. Sample their actual geometry.
            if name.startswith(('LIB_Office_Task_Lamp_', 'LIB_Child_Task_Lamp')):
                head = points[points[:, 1] > points[:, 1].max() - .08]
                center = (head.min(0) + head.max(0)) * .5
                if name == 'LIB_Child_Task_Lamp':
                    night_accents.append((center - [.03, .09, 0], .22, .85, name))
                else:
                    night_accents.append((center - [.04, .13, 0], .43, 1.2, name))
            if name.startswith('R3_LED_Closet_'):
                center = (points.min(0) + points.max(0)) * .5
                for dy in (-.72, -.24, .24, .72):
                    night_accents.append((center + [0, dy, 0], .052, 1.1, name))
            if material.get('name') == 'WEB_R3 LED warm dimmable diffuser':
                # Two perpendicular ceiling strips in the bedroom.
                for axis in (0, 2):
                    cross = 2 - axis
                    side = points[:, cross]
                    edge = side.min() if axis == 0 else side.max()
                    strip = points[np.abs(side - edge) < .04]
                    center = (strip.min(0) + strip.max(0)) * .5 - [0, .11, 0]
                    for pos in np.arange(strip[:, axis].min() + .18, strip[:, axis].max(), .38):
                        center[axis] = pos
                        night_accents.append((center.copy(), .095, 1.9, 'Bedroom_LED'))
            if 'indices' in p:
                points = points[values(p['indices'], 1).ravel()]
            yield points.reshape(-1, 3, 3)

    base = np.eye(4)
    base[1, 3] = (level - 1) * UPPER
    for index in doc['scenes'][doc.get('scene', 0)]['nodes']:
        yield from visit(index, base)


def illuminate(scene, xyz, target, center, strength, radius):
    center = np.asarray(center, 'f')
    region = np.flatnonzero(np.all(np.abs(xyz - center) < radius, axis=1))
    start = xyz[region]
    delta = center - start
    distance = np.linalg.norm(delta, axis=1).clip(.001)
    # Sample a small luminous surface rather than casting one hard shadow
    # from its centre. Both the preset and the per-switch baker use this.
    spread = .115 if radius >= 4 else (.04 if radius >= 2 else 0)
    samples = ((0, 0), (spread, 0), (-spread, 0), (0, spread), (0, -spread)) if spread else ((0, 0),)
    visible = np.zeros(len(region), 'f')
    for dx, dz in samples:
        ray = delta + np.array([dx, 0, dz], 'f')
        length = np.linalg.norm(ray, axis=1).clip(.001)
        hit = scene.run(start, ray / length[:, None], query='DISTANCE')
        visible += (hit >= length - .018) / len(samples)
    falloff = (1 - np.minimum(distance / radius, 1)**2)**2
    target[region] += strength * visible * falloff / (.36 + distance**2)


def diffuse_lamp(field, channel):
    # Small warm spill around lit surfaces, with no additional runtime samples.
    source = field.reshape(SHAPE[::-1])
    return .88 * gaussian_filter(source, 1.4 if channel == 2 else .96) + .12 * gaussian_filter(source, 3.9)

def sources(accents, night_accents):
    devices = ROOT / 'House_Library_Design/data/electrical_points.json'
    for light in json.loads(devices.read_text(encoding='utf-8')):
        if light['type'] != 'LIGHT_POINT':
            continue
        height = light['height_aff_m'] + (light['level'] - 1) * UPPER
        center = np.array([light['x_m'], height, -light['y_m']])
        if light['face'] == 'CEILING_OR_FIXTURE':
            yield light["id"], 2, center - [0, .19, 0], 1.35, 4.1
        else:
            dx, dz = {'N': (0, -1), 'S': (0, 1), 'E': (1, 0), 'W': (-1, 0)}[light['face']]
            if light['proposed_group'].startswith('NIGHT_'):
                yield light["id"], 3, center + [.13 * dx, -.045, .13 * dz], .38, 1.38
            else:
                # Set the virtual source just clear of the shade and mounting plate.
                yield light["id"], 3, center + [.19 * dx, .08, .19 * dz], .86, 2.75
    for center, strength, radius, name in night_accents:
        key = 'L2_114' if name.startswith('R3_LED_Closet_') else name
        yield key, 3, center, strength, radius
    for center, strength, name in accents:
        key = 'Living_LED' if name.startswith('R3_LED_Living_') else 'Hood'
        yield key, 2, center, strength, 1.9


def bake():
    accents = []
    night_accents = []
    scene = EmbreeScene()
    triangles = np.concatenate([tri for i in (1, 2) for tri in geometry(i, accents, night_accents)])
    TriangleMesh(scene, triangles)
    print('Triangles:', len(triangles), flush=True)
    del triangles
    grid = np.indices(SHAPE[::-1], dtype='f')[::-1].reshape(3, -1).T
    xyz = np.ascontiguousarray((grid + .5) * STEP + np.array(ORIGIN, 'f'))

    def blur(field, radius):
        return gaussian_filter(field.reshape(SHAPE[::-1]), radius).ravel()

    def trace(direction):
        rays = np.empty_like(xyz)
        rays[:] = direction
        return scene.run(xyz, rays, query='DISTANCE')

    # A low-discrepancy sphere estimates short-range occlusion and sky visibility.
    ao = np.zeros(len(xyz), 'f')
    sky = np.zeros_like(ao)
    samples = 48
    for i in range(samples):
        y = (i + .5) * 2 / samples - 1
        angle = i * 2.39996323
        r = np.sqrt(1 - y*y)
        d = trace([r*np.cos(angle), y, r*np.sin(angle)])
        ao += .68 * np.exp(-d / .23) + .32 * np.exp(-d / 1.1)
        if y > -.2:
            sky += (d > 20)
        if i % 8 == 7:
            print('Ambient samples:', i + 1, flush=True)
    openness = np.clip(1.15 - blur(ao / samples, .55) * 1.45, .16, 1)
    # Keep diffuse window light below the sun band in G. Four close directions
    # soften window bars at distance without blurring all of the contact edges.
    sun = np.zeros_like(ao)
    for dx, dz in ((-.014, 0), (.014, 0), (0, -.014), (0, .014)):
        sun += .25 * (trace([.41 + dx, .52 + dz, -.88]) > 20)
    diffuse = np.minimum(blur(sky, 2.3) * .032, .34)
    diffuse = np.minimum(.83 * diffuse + .17 * blur(diffuse, 6) + .048 * blur(sun, 5), .34)
    daylight = diffuse + .66 * blur(sun, .68)
    warm = np.zeros_like(ao)
    night = np.zeros_like(ao)

    for _, channel, center, strength, radius in sources(accents, night_accents):
        illuminate(scene, xyz, warm if channel == 2 else night, center, strength, radius)

    # Store linear light with a soft shoulder near each lamp.
    channels = (openness, daylight, 1 - np.exp(-diffuse_lamp(warm, 2).ravel()), 1 - np.exp(-diffuse_lamp(night, 3).ravel()))
    rgba = np.rint(np.column_stack(channels) * 255).astype('u1')
    header = struct.pack('<3I4f', *SHAPE, *ORIGIN, STEP)
    # Planar layout compresses the mostly-empty night channel efficiently.
    planes = ((rgba.T.astype('u2') + 1) // 3 * 3).astype('u1')
    compressed = gzip.compress(header + planes.tobytes(), compresslevel=6, mtime=0)
    (VIEWER / 'lighting.bin.gz').write_bytes(compressed)
    print('Lighting bytes:', len(compressed), 'channel maxima:', rgba.max(axis=0))


if __name__ == '__main__':
    bake()
