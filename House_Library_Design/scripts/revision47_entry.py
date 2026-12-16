"""Apply package 1 to a snapshot of revision 46, producing only staged files."""
import json
import math
from pathlib import Path
import sys
from xml.etree import ElementTree

import bpy
from mathutils import Matrix, Vector, Quaternion
import numpy as np

root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(root / 'automation'))
import update_revision31_electrical as electrical
from update_revision45_services import configure

base = root / '.local-preview/pre-revision47'
out = root / '.local-preview/stage47'
(out / 'exports').mkdir(exist_ok=True, parents=True)
points = {r['id']:r for r in json.loads((base/'electrical_points.json').read_text('utf8'))}
items = {r['label']:r for r in json.loads((base/'placements.json').read_text('utf8'))}
bpy.ops.wm.open_mainfile(filepath=str(base/'House_Library_Design.blend'))
scene = bpy.context.scene
assert scene['electrical_revision'] == 46
old_layer = bpy.context.view_layer.name
bpy.context.window.view_layer = scene.view_layers['Ground_Design']
bpy.context.view_layer.update()
objects = bpy.data.objects
removed = ('E1_002_SOCKET', 'E1_101_SWITCH', 'E1_115_RESERVE', 'E1_116_SOCKET', 'E1_117_EV', 'L1_133')
for key in removed:
    del points[key]
for label in ('Entry_Ready_Books', 'Entry_Ready_Plant', 'EV_Future', 'Night_L1_133'):
    items.pop(label)
discard = removed + ('LIB_Entry_Ready_Plant', 'LIB_Entry_Ready_Books')
for obj in list(scene.objects):
    if obj.name.startswith(discard):
        objects.remove(obj, do_unlink=True)

# Apply identical rigid transforms to each part of a fixture, including plugs and rockers.
transforms = {}
changed = {}
def place(key, position, face, turn, purpose, **extra):
    row = points[key]
    before = (row['x_m'], row['y_m'], row['height_aff_m'])
    move = Matrix.Translation(position) @ Matrix.Rotation(math.radians(turn),4,'Z') @ Matrix.Translation(-Vector(before))
    row.update(x_m=position[0], y_m=position[1], height_aff_m=position[2],
               face=face, purpose=purpose, **extra)
    for obj in scene.objects:
        if obj.name == key or obj.name.startswith(key+'_'):
            transforms[obj.name] = move
            changed[obj.name] = key
    assert key in transforms

place('E1_001_SOCKET', (8.3347,2.25,.30), 'W',90,'Double outlet under the entry switches')
place('E1_024_SWITCH', (8.3347,2.45,1.05), 'W',180,'Laundry light from foyer, latch side',room='Entry')
place('E1_003_SWITCH', (8.3347,2.08,1.05), 'W',0,'Entry and hall together / independent porch light',
      proposed_group='GROUND_LIGHT + PORCH_LIGHT')
place('E1_099_SOCKET', (10.9435,4.78,.42), 'E',0,'Side facade outlet below the kitchen window near the porch')
place('L1_103', (8.878,1.42,2.50), 'E',0,'Porch light centered above entry')
# 90 mm enclosure in the wall. The door overlaps the rim and stands 4 mm proud.
wall_x = 8.340201
panel_y = .56
panel_z = 1.55
place('E1_106_PANEL', (wall_x+.045,panel_y,panel_z), 'W',90,
      'Recessed panel behind entry door',
      installation_detail='Center 1.55 m AFF. Proposed recess in the return wall, subject to construction review.')
for suffix in ('cover','latch'):
    key = 'E1_106_PANEL_'+suffix
    transforms[key] = Matrix.Translation((.009,0,0)) @ transforms[key]

# Mirror the whole assembly across the center of the existing 700 mm opening.
door = items['Door_L1_LAUNDRY_DOOR']
mirror = Matrix.Translation((0,5.90,0)) @ Matrix.Diagonal((1,-1,1,1))
for name in door['objects']:
    transforms[name] = mirror

def metadata(name, props):
    if name in changed:
        key = changed[name]
        row = points[key]
        props.update(point_id=key, electrical_point=True, room=row['room'], wall_face=row['face'],
                     height_above_finished_floor_m=row['height_aff_m'], purpose=row['purpose'],
                     device_type=row['type'], modules=row['modules'], level=1,
                     circuit_group_proposed=row['proposed_group'], revision=47)
    if name in door['objects']:
        if 'door_hinge_world' in props:
            props['door_hinge_world'] = list(mirror @ Vector(props['door_hinge_world']))
        if 'door_open_angle_deg' in props:
            props['door_open_angle_deg'] *= -1
        props['door_swing_description'] = 'Pull toward foyer, hinges on the left when facing laundry'
        props['revision'] = 47

for name, move in transforms.items():
    obj = objects[name]
    assert not obj.parent
    obj.matrix_world = move @ obj.matrix_world
    props = dict(obj.items())
    metadata(name, props)
    for k,v in props.items():
        obj[k] = v

# Recess only the inner side of this wall. Preserve both the facade and the door opening.
wall = objects['R_L1_SOURCE_WALL_7']
bpy.ops.mesh.primitive_cube_add(size=1,location=(wall_x+.04,panel_y,panel_z))
cutter = bpy.context.object
cutter.dimensions = (.12,.402,.432)
bpy.context.view_layer.update()
mod = wall.modifiers.new('Panel recess','BOOLEAN')
mod.object, mod.operation, mod.solver = cutter, 'DIFFERENCE','EXACT'
bpy.context.view_layer.objects.active = wall
bpy.ops.object.modifier_apply(modifier=mod.name)
objects.remove(cutter,do_unlink=True)
bpy.context.view_layer.update()
hit, point, _, _ = wall.ray_cast(Vector((8,panel_y,panel_z)),Vector((1,0,0)))
assert hit and abs(point.x-wall_x-.10)<.0001, point
for label in ('Door_L1_LAUNDRY_DOOR','PORCH_LIGHT','Entry_Main_Distribution_Panel'):
    item = items[label]
    corners = [objects[n].matrix_world @ Vector(b) for n in item['objects'] for b in objects[n].bound_box]
    item['bounds'] = [[round(fn(v[i] for v in corners),6) for fn in (min,max)] for i in range(3)]
    print(label,item['bounds'])

scene['electrical_revision'] = 47
scene['interior_revision'] = 'LIBRARY 47.0 entry and porch'
bpy.context.window.view_layer = scene.view_layers[old_layer]
bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_as_mainfile(filepath=str(out/'House_Library_Design.blend'),compress=True,relative_remap=False)

# The browser combines the walls into one textured mesh. Cut only the two
# triangles behind the panel, interpolating the original plaster UVs at the rim.
def recess(doc, binary):
    wall_node = next(n for n in doc['nodes'] if n['name']=='Walls')
    prim = doc['meshes'][wall_node['mesh']]['primitives'][0]
    def array(index):
        a = doc['accessors'][index]
        view = doc['bufferViews'][a['bufferView']]
        assert 'byteStride' not in view
        size = {'VEC3':3,'VEC2':2,'SCALAR':1}[a['type']]
        offset = view.get('byteOffset',0)+a.get('byteOffset',0)
        return np.frombuffer(binary,{5126:'<f4',5123:'<u2',5125:'<u4'}[a['componentType']],
                             a['count']*size,offset).reshape(-1,size)
    data = {key:array(index) for key,index in prim['attributes'].items()}
    pos = data['POSITION']
    idx = array(prim['indices']).reshape(-1,3)
    target = (abs(pos[:,0]-wall_x)<.0001)&(pos[:,2]>-.884)&(pos[:,2]<-.2)
    mask = target[idx].all(axis=1)
    assert mask.sum()==2
    # Local coordinates along the wall: forward into screen, then upward.
    ids = np.unique(idx[mask])
    assert len(ids)==4
    a,b,c,d = sorted(ids,key=lambda i:(pos[i,1],-pos[i,2]))
    outer = [a,b,d,c]
    y0,y1 = -pos[a,2],-pos[b,2]
    assert y0 < .359 < .761 < y1
    extras = {key:[] for key in data}
    triangles = []
    def vertex(depth,y,z,normal):
        u = (y-y0)/(y1-y0)
        v = z/pos[c,1]
        for key, values in data.items():
            if key=='POSITION':
                value = [wall_x+depth,z,-y]
            elif key=='NORMAL':
                value = normal
            else:
                value = ((1-u)*values[a]+u*values[b])*(1-v)+((1-u)*values[c]+u*values[d])*v
            extras[key].append(value)
        return len(pos)+len(extras['POSITION'])-1
    def quad(i,j,k,l):
        triangles.extend([(i,k,j),(i,l,k)])
    corners = [(.359,1.334),(.761,1.334),(.761,1.766),(.359,1.766)]
    rim = [vertex(0,*p,(-1,0,0)) for p in corners]
    back = [vertex(.1,*p,(-1,0,0)) for p in corners]
    quad(*back)
    for i,normal in enumerate([(0,1,0),(0,0,1),(0,-1,0),(0,0,-1)]):
        j=(i+1)%4
        quad(outer[i],outer[j],rim[j],rim[i])
        quad(vertex(0,*corners[i],normal),vertex(0,*corners[j],normal),
             vertex(.1,*corners[j],normal),vertex(.1,*corners[i],normal))
    buf = bytearray(binary)
    def replace(index, values):
        a = doc['accessors'][index]
        view = dict(doc['bufferViews'][a['bufferView']])
        buf.extend(b'\0'*(-len(buf)%4))
        view.update(byteOffset=len(buf),byteLength=values.nbytes)
        buf.extend(values.tobytes())
        a.update(count=len(values),bufferView=len(doc['bufferViews']),byteOffset=0)
        doc['bufferViews'].append(view)
        for k,fn in [('min',np.min),('max',np.max)]:
            if k in a:
                a[k]=fn(values,axis=0).tolist()
    for key,values in data.items():
        replace(prim['attributes'][key],np.vstack([values,np.array(extras[key],dtype=values.dtype)]))
    replace(prim['indices'], np.vstack([idx[~mask],np.array(triangles,dtype=idx.dtype)]).reshape(-1,1))
    buf.extend(b'\0'*(-len(buf)%4))
    doc['buffers'][0]['byteLength'] = len(buf)
    return bytes(buf)

name = 'House_Floor_1.glb'
doc, binary = electrical.read_glb((base/name).read_bytes())
binary = recess(doc,binary)
world = doc['scenes'][doc.get('scene',0)]
world['extras']['electrical_revision'] = 47
world['nodes'] = [i for i in world['nodes'] if not doc['nodes'][i]['name'].startswith(discard)]
axes = Matrix(((1,0,0,0),(0,0,1,0),(0,-1,0,0),(0,0,0,1)))
seen = set()
for n in doc['nodes']:
    key = n['name']
    if key not in transforms:
        continue
    seen.add(key)
    # Transform the original export, retaining any axis/scale conversion already baked into the mesh.
    matrix = axes @ transforms[key] @ axes.transposed()
    x,y,z,w = n.get('rotation',[0,0,0,1])
    original = Matrix.LocRotScale(Vector(n['translation']), Quaternion((w,x,y,z)), Vector(n.get('scale',[1,1,1])))
    pos,rot,scale = (matrix @ original).decompose()
    n.update(translation=list(pos), rotation=[rot.x,rot.y,rot.z,rot.w],scale=list(scale))
    metadata(key,n['extras'])
assert seen==set(transforms), set(transforms)-seen
doc,binary,_ = electrical.compact(doc,binary,expected_pivots=20)
assert not any(n['name'].startswith(discard) for n in doc['nodes'])
(out/name).write_bytes(electrical.write_glb(doc,binary))

svg = out/'exports/Electrical_Points_Floor_1.svg'
lines = (base/svg.name).read_text(encoding='utf8').splitlines()
svg.write_text('\n'.join(line for line in lines if '115 та 117' not in line)+'\n',encoding='utf8')
electrical.PROJECT = out
configure()
electrical.PURPOSE_LABELS_UK.update(L1_055='По центру стола', E1_004_SWITCH='Стеля та резерв',
    E1_001_SOCKET='Під вимикачами',E1_024_SWITCH='Пральня',E1_099_SOCKET='Збоку під вікном кухні',
    E1_003_SWITCH='Вхід і хол / ґанок',
    L1_103='Над входом',E1_106_PANEL='Вбудований')
report = electrical.rewrite_electrical_svg(1,list(points.values()))
assert not report['labels_without_collision_slot'], report
titles = ElementTree.parse(svg).findall('.//{*}circle/{*}title')
assert {t.text.split(' / ')[0] for t in titles} == {k for k,r in points.items() if r['level']==1}
for label, records in [('placements', items), ('electrical_points', points)]:
    (out / (label + '.json')).write_bytes((json.dumps(list(records.values()), ensure_ascii=False, indent=2)+'\n').encode('utf8'))
print('Entry package staged',len(points),len(titles))
