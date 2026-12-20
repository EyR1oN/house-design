"""Build the four full-height openings from the local revision 58 snapshot."""
import json
import shutil
import sys
from pathlib import Path

import bpy
import bmesh
import numpy as np

root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(root / 'automation'))
import update_revision31_electrical as api
from update_revision45_services import configure

base = root / '.local-preview/pre-revision59'
out = root / '.local-preview/stage59'
(out / 'exports').mkdir(exist_ok=True, parents=True)
master = 'House_Library_Design.blend'
bpy.ops.wm.open_mainfile(filepath=str(base / master))
scene = bpy.context.scene
assert scene['interior_revision'].startswith('LIBRARY 58.')
old_layer = bpy.context.window.view_layer
objects = bpy.data.objects
# Opening id -> facade segment, start of combined recess (including door), PDF page.
targets = {'L1_TERRACE_WINDOW': (4, 6.89, 9), 'L2_FRONT_WINDOW': (5, 5.93, 6),
           'L2_FRONT_BALCONY_WINDOW': (6, .44, 7), 'L2_REAR_BALCONY_WINDOW': (9, 7.89, 9)}
moves = {'E2_129_SWITCH': 7.44}
retired = 'E1_018_SOCKET'
offsets = {}
removed = {1: [], 2: []}
parts = {1: [], 2: []}
facades = {1: [], 2: []}


def read(name):
    return json.loads((base / (name + '.json')).read_text(encoding='utf-8-sig'))


def write(name, rows):
    (out / (name + '.json')).write_bytes((json.dumps(rows, indent=2, ensure_ascii=False) + '\n').encode())


def bounds(obj):
    points = np.array([v.co[:] for v in obj.data.vertices])
    return np.array([points.min(0), points.max(0)])


def resize(obj, axis, left, right, bottom, top, page):
    middle = bounds(obj).mean(0)
    for v in obj.data.vertices:
        v.co[axis] = right if v.co[axis] > middle[axis] else left
        v.co.z = top if v.co.z > middle[2] else bottom
    obj.data.update()
    obj['base_elevation_m'] = bottom
    obj['height_m'] = top - bottom
    obj['source_page'] = page


def facade(obj, level, axis, a, b, z, rear):
    # Extrude the perimeter, preserving the split stair window on both storeys.
    lo, hi = bounds(obj)
    left, right, top = lo[axis], hi[axis], hi[2]
    profile = [(left, z)]
    if rear and level == 2:
        profile.extend([(5.49,z), (5.49,4.5), (6.49,4.5), (6.49,z)])
    profile.extend([(a,z), (a,z+2.5), (b,z+2.5), (b,z), (right,z), (right,top)])
    if rear and level == 1:
        profile.extend([(6.49,top), (6.49,1.90), (5.49,1.90), (5.49,top)])
    profile.append((left,top))
    n = len(profile)
    vertices = [(u,d,h) if axis == 0 else (d,u,h)
                for d in (lo[1-axis], hi[1-axis]) for u,h in profile]
    faces = [list(range(n)), list(range(n,2*n))]
    for i in range(n):
        j = (i+1) % n
        faces.append([i,j,j+n,i+n])
    mesh = obj.data
    mesh.clear_geometry()
    mesh.from_pydata(vertices, [], faces)
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    facades[level].append(obj)


def glazing(row):
    key = row['id']
    segment, start, page = targets[key]
    level = int(key[1])
    z = (level-1)*3.2
    axis = int(row['axis'] == 'Y')
    a, b = row['a'], row['b']
    prefix = 'R_' + key + '_'
    child = key == 'L2_FRONT_WINDOW'
    centre = (a+b)/2
    assert row['bottom'] > 0 and row['top'] == 2.5
    row.update(bottom=0.0, absolute_bottom_m=z)
    for obj in list(objects):
        if not obj.name.startswith(prefix):
            continue
        suffix = obj.name[len(prefix):]
        if suffix == 'HEAD':
            continue
        group = {'BELOW':'wall', 'SILL':'sill', 'GLASS_0':'glass', 'GLASS_1':'glass'}.get(suffix,'frame')
        removed[level].append((group, bounds(obj), suffix))
        if suffix == 'BELOW' or (not child and suffix in ('MULLION', 'GLASS_1')):
            objects.remove(obj, do_unlink=True)
            continue
        if suffix == 'SILL':
            obj.name = prefix + 'THRESHOLD'
            obj.data.name = obj.name
            resize(obj, 1-axis, row['c0'], row['c1'], z-.020, z, page)
            limits = a,b,z-.020,z
        elif suffix in ('JAMB_A', 'JAMB_B'):
            limits = (a,a+.055,z,z+2.5) if suffix == 'JAMB_A' else (b-.055,b,z,z+2.5)
        elif suffix in ('FRAME_TOP', 'FRAME_BOTTOM'):
            h = z if suffix == 'FRAME_BOTTOM' else z+2.445
            limits = a+.055,b-.055,h,h+.055
        elif suffix == 'MULLION':
            limits = centre-.023,centre+.023,z+.055,z+2.445
        elif suffix == 'GLASS_0':
            limits = a+.055,centre-.023 if child else b-.055,z+.055,z+2.445
        else:
            assert suffix == 'GLASS_1'
            limits = centre+.023,b-.055,z+.055,z+2.445
        resize(obj, axis, *limits, page)
        parts[level].append((group,obj))
    for finish in ('INSULATION', 'RENDER'):
        facade(objects[f'R_L{level}_FACADE_{segment}_{finish}'], level, axis,
               start, b, z, segment in (4,9))


schedule = read('openings_schedule')
rows = read('electrical_points')
assert sum(row['id'] == retired for row in rows) == 1
rows = [row for row in rows if row['id'] != retired]
removed_nodes = {obj.name for obj in objects
                 if obj.name == retired or obj.name.startswith(retired + '_')}
assert len(removed_nodes) == 5  # plate and four socket holes
for name in removed_nodes:
    objects.remove(objects[name], do_unlink=True)
for level, layer in enumerate(('Ground_Design', 'Upper_Design'), 1):
    bpy.context.window.view_layer = scene.view_layers[layer]
    bpy.context.view_layer.update()
    for row in schedule:
        if row['section'] == 'R' and row['id'] in targets and row['id'].startswith(f'L{level}_'):
            glazing(row)
    for row in rows:
        key = row['id']
        if key in moves and row['level'] == level:
            dx = moves[key] - row['x_m']
            row['x_m'] = moves[key]
            for obj in objects:
                if obj.name == key or obj.name.startswith(key+'_'):
                    assert not obj.parent
                    obj.location.x += dx
                    offsets[obj.name] = dx
    bpy.context.view_layer.update()
assert len(offsets) == 2 and sum(map(len,facades.values())) == 8
bpy.context.window.view_layer = old_layer
scene['interior_revision'] = 'LIBRARY 59.0 | Full-height glazing and adjacent electrical points'
scene['electrical_revision'] = 59
bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_as_mainfile(filepath=str(out/master), compress=True, relative_remap=False)
write('openings_schedule', schedule)
write('electrical_points', rows)

def update_viewer(level):
    """Replace the affected triangles in merged meshes, preserving other nodes and materials."""
    floor = f'House_Floor_{level}.glb'
    doc, data = api.read_glb((base/floor).read_bytes())
    binary = bytearray(data)
    nodes = {n['name']:n for n in doc['nodes']}
    elevation = (level-1)*3.2

    def primitives(name):
        return doc['meshes'][nodes[name]['mesh']]['primitives']

    def array(index):
        acc = doc['accessors'][index]
        view = doc['bufferViews'][acc['bufferView']]
        dtype = {5123:'<u2',5125:'<u4',5126:'<f4'}[acc['componentType']]
        assert 'byteStride' not in view
        start = view.get('byteOffset',0) + acc.get('byteOffset',0)
        count = acc['count'] * (3 if acc['type']=='VEC3' else 1)
        return np.frombuffer(data, dtype, count, start).reshape(-1,3)

    def put(values, indices=False):
        values = np.asarray(values, dtype='<u2' if indices else '<f4')
        if indices:
            values = values.reshape(-1,1)
        binary.extend(bytes(-len(binary)%4))
        view = dict(buffer=0, byteOffset=len(binary), byteLength=values.nbytes,
                    target=34963 if indices else 34962)
        binary.extend(values.tobytes())
        doc['bufferViews'].append(view)
        doc['accessors'].append(dict(bufferView=len(doc['bufferViews'])-1, count=len(values),
            type='SCALAR' if indices else 'VEC3', componentType=5123 if indices else 5126,
            min=values.min(0).tolist(), max=values.max(0).tolist()))
        return len(doc['accessors'])-1

    def unaffected(prim, group):
        pos = array(prim['attributes']['POSITION'])
        faces = array(prim['indices'])
        xyz = pos[:,[0,2,1]] * [1,-1,1] + [0,0,elevation]
        keep = np.ones(len(faces),dtype=bool)
        for material, (lo,hi), suffix in removed[level]:
            if material != group:
                continue
            corner = (np.minimum(abs(xyz-lo),abs(xyz-hi)) < .00002).all(1)
            selected = corner[faces].all(1)
            assert selected.sum()==12, (level,group,suffix,lo,hi,selected.sum())
            keep &= ~selected
        return pos, faces[keep]

    def triangles(obj, offset):
        obj.data.calc_loop_triangles()
        pos = np.array([(v.co.x,v.co.z-offset,-v.co.y) for v in obj.data.vertices])
        return pos[[list(tri.vertices) for tri in obj.data.loop_triangles]]

    def replace(prim, faces):
        assert set(prim['attributes']) == {'POSITION','NORMAL'}
        normals = np.cross(faces[:,1]-faces[:,0], faces[:,2]-faces[:,0])
        normals /= np.linalg.norm(normals,axis=1)[:,None]
        assert np.isfinite(normals).all() and faces.size//3 < 65536
        prim['attributes'] = dict(POSITION=put(faces.reshape(-1,3)), NORMAL=put(normals.repeat(3,axis=0)))
        prim['indices'] = put(np.arange(faces.size//3), True)

    wall, = primitives('Walls')
    _, remaining = unaffected(wall,'wall')
    wall['indices'] = put(remaining, True)
    groups = {'WEB_DESIGN_Black' if level==1 else 'WEB_frame':'frame',
              'WEB_sill':'sill', 'WEB_glass':'glass'}
    for prim in primitives(f'PART_R_L{level}_WINDOWS'):
        group = groups.pop(doc['materials'][prim['material']]['name'], None)
        if group:
            pos, remaining = unaffected(prim,group)
            new = [triangles(obj,elevation) for kind,obj in parts[level] if kind==group]
            replace(prim, np.concatenate([pos[remaining]] + new))
    assert not groups
    for obj in facades[level]:
        prim, = primitives(obj.name)
        replace(prim,triangles(obj,0))
    for name,dx in offsets.items():
        if name.startswith(f'E{level}_'):
            nodes[name]['translation'][0] += dx
    world = doc['scenes'][0]
    if level == 1:
        assert removed_nodes <= nodes.keys()
        world['nodes'] = [i for i in world['nodes'] if doc['nodes'][i]['name'] not in removed_nodes]
    world['extras']['interior_revision'] = 59
    doc['buffers'][0]['byteLength'] = len(binary)
    doc,binary,_ = api.compact(doc,binary,expected_pivots=0)
    assert removed_nodes.isdisjoint(n['name'] for n in doc['nodes'])
    (out/floor).write_bytes(api.write_glb(doc,binary))


for level in (1,2):
    update_viewer(level)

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
api.PURPOSE_LABELS_UK.update(E1_093_SOCKET='Котел біля вікна', E1_151_SOCKET='Кавова зона',
    E1_022_SOCKET='Пральна машина · ніша', E1_023_SOCKET='Сушарка · ніша')
api.PURPOSE_LABELS_UK.update(E1_152_SOCKET='Перегородка · 3 гнізда', E2_037_SWITCH='Дві зони кабінету',
    E2_038_SOCKET='Стіл біля балкона', E2_039_SOCKET='Стіл біля входу',
    E2_107_SOCKET='Збоку · стіл біля балкона', E2_108_SOCKET='Збоку · стіл біля входу',
    E2_082_SOCKET='Над тумбочкою', E2_084_SOCKET='Біля столу',
    L2_063='Стіл біля балкона', L2_153='Стіл біля входу')
for level in (1,2):
    svg=out/f'exports/Electrical_Points_Floor_{level}.svg'
    shutil.copyfile(base/svg.name,svg)
    report=api.rewrite_electrical_svg(level,rows)
    print(report)
    assert not report['labels_without_collision_slot']
