"""Run in Blender on the r83 backup. Raise the appliance stack inside its existing shell."""
import json
import struct
import sys
from pathlib import Path

import bpy
from mathutils import Vector

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root/'automation'))
from open_stair_exit_viewer import read_glb, write_glb

source = root/'.local-preview/before84'
library = root/'House_Library_Design'
floor = 'House_Floor_1.glb'
assert Path(bpy.data.filepath).resolve() == (source/'House_Library_Design.blend').resolve()
assert bpy.context.scene['room_fittings_revision'] == 83
doc, raw = read_glb((source/floor).read_bytes())
scene = doc['scenes'][0]['extras']
assert scene['interior_revision'] == 83
buf = bytearray(raw)
nodes = {n['name']: n for n in doc['nodes'] if 'name' in n}
rise = .150
sockets = {'E1_008_SOCKET': .37, 'E1_009_SOCKET': 1.80}
appliances = ('OvenBody', 'Oven', 'MWBody', 'MW')


def parts(name):
    ob, node = bpy.data.objects[name], nodes[name]
    assert not ob.parent and 'matrix' not in node and not node.get('children')
    meta = node.setdefault('extras', {})
    ob['revision'] = meta['revision'] = 84
    return ob, node, meta


def lift(name, delta=rise):
    ob, node, meta = parts(name)
    ob.location.z += delta
    node.setdefault('translation', [0., 0., 0.])[1] += delta
    if name == 'LIB_F69_Oven':
        # Horizontal hinge. The microwave and upper cabinet rotate about vertical axes.
        for data in (ob, meta):
            motion = list(data['cabinet_motion'])
            motion[2] += delta
            data['cabinet_motion'] = motion
    if meta.get('point_id') in sockets:
        height = sockets[meta['point_id']]
        assert abs(ob.location.z-height) < 1e-5 and abs(node['translation'][1]-height) < 1e-5
        ob['height_above_finished_floor_m'] = meta['height_above_finished_floor_m'] = height


def reshape(name, moves):
    # Stretch only vertical spans. Keep the drawer floor, grips and edge profiles intact.
    ob, node, _ = parts(name)
    assert ob.data.users == 1 and not {'rotation', 'translation', 'scale'}.intersection(node)
    vector = ob.matrix_world.to_3x3().inverted() @ Vector((0, 0, rise))
    for vert in ob.data.vertices:
        if moves((ob.matrix_world @ vert.co).z):
            vert.co += vector
    ob.data.update()
    mesh = doc['meshes'][node['mesh']]
    assert sum(n.get('mesh') == node['mesh'] for n in doc['nodes']) == 1
    positions = {p['attributes']['POSITION'] for p in mesh['primitives']}
    for i, other in enumerate(doc['meshes']):
        if i != node['mesh']:
            assert positions.isdisjoint(p['attributes']['POSITION'] for p in other['primitives'])
    for idx in positions:
        acc = doc['accessors'][idx]
        assert acc['componentType'] == 5126 and acc['type'] == 'VEC3' and 'sparse' not in acc
        view = doc['bufferViews'][acc['bufferView']]
        start = view.get('byteOffset', 0) + acc.get('byteOffset', 0) + 4
        heights = []
        for i in range(acc['count']):
            offset = start + i*view.get('byteStride', 12)
            z, = struct.unpack_from('<f', buf, offset)
            if moves(z):
                struct.pack_into('<f', buf, offset, z+rise)
            heights.append(struct.unpack_from('<f', buf, offset)[0])
        acc['min'][1], acc['max'][1] = min(heights), max(heights)


for suffix in appliances:
    lift('LIB_F69_'+suffix)
housing = 'LIB_Kitchen_Oven_Housing_'
for suffix in ('Trim0', 'Trim1', 'Front1'):
    lift(housing+suffix)
# Keep the service bay above the microwave. Share the lost height across three upper bays.
for i, delta in enumerate((rise, rise, rise, rise, rise, .100, .050), 1):
    lift(housing+'Shelf'+str(i), delta)
for point in sockets:
    for suffix in ('', '_hole', '_hole.001'):
        lift(point+suffix)
reshape('LIB_F69_OvenBase', lambda z: z > .20)
reshape('LIB_F69_Tall', lambda z: z < 2.1)
bpy.context.view_layer.update()

for file in ('placements.json', 'interior_F.json', 'electrical_points.json'):
    rows = json.loads((source/'data'/file).read_bytes())
    for row in rows:
        label = row.get('label', '')
        if row.get('id') in sockets:
            row['height_aff_m'] = sockets[row['id']]
        elif label in {'F69_'+s for s in (*appliances, 'Tall', 'OvenBase')}:
            ob = bpy.data.objects['LIB_'+label]
            zs = [(ob.matrix_world @ Vector(p)).z for p in ob.bound_box]
            row['bounds'][2] = [round(min(zs), 4), round(max(zs), 4)]
            if label == 'F69_Oven' and 'motion' in row:
                row['motion'][2] += rise
    (library/'data'/file).write_text(json.dumps(rows, ensure_ascii=False, indent=2)+'\n',
                                     encoding='utf8', newline='\n')

scene['interior_revision'] = bpy.context.scene['room_fittings_revision'] = 84
bpy.ops.wm.save_as_mainfile(filepath=str(root/'.local-preview/master84.blend'), relative_remap=False, compress=True)
(root/'House_Browser_Viewer'/floor).write_bytes(write_glb(doc, buf))
