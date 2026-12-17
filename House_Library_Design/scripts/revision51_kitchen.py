"""Stage the kitchen update from a read-only r50 snapshot, dimensions in metres."""
import json, sys, struct
from pathlib import Path
from xml.etree import ElementTree
import bpy

root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(root/'automation'))
import update_revision31_electrical as api
from update_revision45_services import configure

base = root/'.local-preview/pre-revision51'
out = root/'.local-preview/stage51'
(out/'exports').mkdir(exist_ok=True, parents=True)
removed = ('E1_005_SOCKET', 'E1_006_SOCKET')
heights = {
    'E1_008_SOCKET': (.40, 'Oven', 'lower cabinet below oven'),
    'E1_009_SOCKET': (2.02, 'Microwave', 'upper cabinet above microwave'),
}
name = 'electrical_points.json'
rows = json.loads((base/name).read_bytes())
points = {p['id']: p for p in rows if p['id'] not in removed}
assert len(points) == len(rows)-2
meta = {}
for key, (height, device, compartment) in heights.items():
    assert points[key]['height_aff_m'] == 2.22
    purpose = f'{device} outlet in {compartment}'
    detail = f'Proposed access through {compartment}. Verify against final cabinetry and appliance.'
    points[key].update(height_aff_m=height, purpose=purpose, installation_detail=detail)
    meta[key] = dict(height_above_finished_floor_m=height, purpose=purpose,
                     installation_detail=detail, revision=51)
rows = list(points.values())
(out/name).write_bytes((json.dumps(rows, ensure_ascii=False, indent=2)+'\n').encode())

api.PROJECT = out
configure()
api.PURPOSE_LABELS_UK.update(E1_004_SWITCH='Стеля та резерв',
    E1_013_SOCKET='Під телевізором',E2_032_SOCKET='Під телевізором',
    E1_001_SOCKET='Під вимикачами',E1_024_SWITCH='Пральня',E1_099_SOCKET='Бічний фасад',
    L1_103='Над входом',E1_106_PANEL='Вбудований',E2_146_PANEL='Вбудований',
    E1_019_SWITCH='Стеля та LED',E1_092_SWITCH='Стеля та LED',
    E1_144_SOCKET='Живлення кондиціонера',E2_145_SOCKET='Живлення кондиціонера',
    E2_047_SWITCH='Гардеробна',E1_021_SOCKET='Над базою робота',E1_102_SWITCH='Тераса',
    E1_026_SOCKET='Біля дзеркала',E2_098_SOCKET='Біля дзеркала',E1_147_SWITCH='Бра',
    E2_149_SWITCH='Бра',L1_148='Бра над дзеркалом',L2_150='Бра над дзеркалом')

api.PURPOSE_LABELS_UK.update(E1_007_SOCKET='Холодильник', E1_008_SOCKET='Духовка',
    E1_009_SOCKET='Мікрохвильовка', E1_010_SOCKET='Посудомийка (тимчасово)')
svg = out/'exports/Electrical_Points_Floor_1.svg'
svg.write_bytes((base/svg.name).read_bytes())
report = api.rewrite_electrical_svg(1, rows)
print(report)
assert not report['labels_without_collision_slot']
titles = ElementTree.parse(svg).findall('.//{*}circle/{*}title')
assert {t.text.split(' / ')[0] for t in titles} == {k for k, p in points.items() if p['level']==1}

# Both rear panels have matching rectangular service cutouts. Keep their
# shared triangulation level as the access row moves down with the socket.
cabinet = 'LIB_Kitchen_Oven_Upper_Storage'
drop = 2.22 - heights['E1_009_SOCKET'][0]
def opening(x, y, z):
    return 8.77 < x < 9.25 and 3.94 < y < 4.01 and 2.149 < z < 2.291

name = 'House_Floor_1.glb'
doc, binary = api.read_glb((base/name).read_bytes())
binary = bytearray(binary)
world = doc['scenes'][doc.get('scene', 0)]
world['extras']['electrical_revision'] = 51
before = len(world['nodes'])
world['nodes'] = [i for i in world['nodes'] if not doc['nodes'][i]['name'].startswith(removed)]
assert before-len(world['nodes']) == 10
parts = {}
for node in doc['nodes']:
    key = node['name'].split('_hole')[0]
    if key in heights:
        assert abs(node['translation'][1]-2.22) < .00001
        node['translation'][1] = heights[key][0]
        node.setdefault('extras',{}).update(meta[key])
        parts[node['name']] = key
assert len(parts) == 6
housing = next(n for n in doc['nodes'] if n['name']==cabinet)
assert 'translation' not in housing
moved = set()
for prim in doc['meshes'][housing['mesh']]['primitives']:
    access = doc['accessors'][prim['attributes']['POSITION']]
    view = doc['bufferViews'][access['bufferView']]
    assert access['componentType']==5126 and access['type']=='VEC3'
    start = view.get('byteOffset',0) + access.get('byteOffset',0)
    for i in range(access['count']):
        offset = start + view.get('byteStride',12)*i
        x, z, minus_y = struct.unpack_from('<fff',binary,offset)
        if opening(x,-minus_y,z):
            moved.add((round(x,4),round(-minus_y,4),round(z,4)))
            struct.pack_into('<f',binary,offset+4,z-drop)
assert len(moved)>=32
doc, binary, _ = api.compact(doc, binary, expected_pivots=20)
assert not any(n['name'].startswith(removed) for n in doc['nodes'])
(out/name).write_bytes(api.write_glb(doc,binary))
del doc, binary

name = 'House_Library_Design.blend'
bpy.ops.wm.open_mainfile(filepath=str(base/name))
scene = bpy.context.scene
previous = bpy.context.view_layer.name
bpy.context.window.view_layer = scene.view_layers['Ground_Design']
bpy.context.view_layer.update()
objects = bpy.data.objects
discard = [o for o in objects if o.name.startswith(removed)]
assert len(discard)==10
for obj in discard:
    objects.remove(obj,do_unlink=True)
for part,key in parts.items():
    obj = objects[part]
    assert not obj.parent and abs(obj.location.z-2.22)<.00001
    obj.location.z = heights[key][0]
    for k,v in meta[key].items():
        obj[k] = v
changed = set()
for obj in objects:
    if obj.type!='MESH' or not obj.name.startswith(cabinet):
        continue
    mat = obj.matrix_world
    inv = mat.inverted()
    for vertex in obj.data.vertices:
        pos = mat @ vertex.co
        if opening(*pos):
            assert obj.data.users==1
            changed.add(tuple(round(v,4) for v in pos))
            pos.z -= drop
            vertex.co = inv @ pos
    obj.data.update()
print('Service openings',len(moved),len(changed),moved^changed)
assert moved == changed
scene['electrical_revision'] = 51
scene['interior_revision'] = 'LIBRARY 51.0 kitchen appliance outlets'
bpy.context.window.view_layer = scene.view_layers[previous]
bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_as_mainfile(filepath=str(out/name),compress=True,relative_remap=False)
bpy.ops.wm.open_mainfile(filepath=str(out/name))
assert all(abs(bpy.data.objects[n].location.z-heights[key][0])<.00001 for n,key in parts.items())
assert not any(o.name.startswith(removed) for o in bpy.data.objects)
print('VERIFIED', len(rows), 'points')
