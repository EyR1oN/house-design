"""Apply lighting and electrical changes to a snapshot of revision 47, producing only staged files."""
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
from update_revision34_first_package import remove_merged_fixtures
from update_revision45_services import configure

base = root / '.local-preview/pre-revision48'
out = root / '.local-preview/stage48'
(out / 'exports').mkdir(exist_ok=True, parents=True)
points = {r['id']:r for r in json.loads((base/'electrical_points.json').read_text('utf8'))}
items = {r['label']:r for r in json.loads((base/'placements.json').read_text('utf8'))}
bpy.ops.wm.open_mainfile(filepath=str(base/'House_Library_Design.blend'))
scene = bpy.context.scene
assert scene['electrical_revision'] == 47
old_layer = bpy.context.view_layer.name
bpy.context.window.view_layer = scene.view_layers['Ground_Design']
bpy.context.view_layer.update()
objects = bpy.data.objects

guides = tuple(k for k in points if 'Night_'+k in items)
assert len(guides) == 10
removed = guides + ('E1_015_SOCKET','E1_090_SWITCH','E1_091_SWITCH','L1_055')
discard = removed + ('LIB_Flush_L1_055','Dining_ceiling_1')
for key in removed:
    del points[key]
for label in ['Flush_L1_055'] + ['Night_'+k for k in guides]:
    items.pop(label)
for obj in list(scene.objects):
    if obj.name.startswith(discard):
        objects.remove(obj, do_unlink=True)

transforms = {}
changed = {}
added = {1:[], 2:[]}

def parts(key):
    return [o for o in scene.objects if o.name == key or o.name.startswith(key+'_')]

def clone(source, key, room, group):
    floor = int(key[1])
    row = points[key] = dict(points[source], id=key, level=floor, room=room, proposed_group=group)
    dz = 3.2*(floor-points[source]['level'])
    for src in parts(source):
        obj = src.copy()
        obj.name = key+src.name[len(source):]
        collection = bpy.data.collections['Electrical_L'+str(floor)]
        collection.objects.link(obj)
        obj.matrix_world = Matrix.Translation((0,0,dz)) @ src.matrix_world
    added[floor].append(key)
    return row

wall_x, panel_y, panel_z = 8.3399, 7.92, 1.55
clone('E1_106_PANEL','E2_146_PANEL','Upper_Hall','UPPER_PANEL')
clone('E1_021_SOCKET','E1_144_SOCKET','Living','AC_LIVING')
clone('E1_021_SOCKET','E2_145_SOCKET','Office','AC_OFFICE')
bpy.context.view_layer.update()

def place(key, x=None, y=None, height=None, turn=0, **extra):
    row = points[key]
    before = (row['x_m'],row['y_m'],row['height_aff_m'])
    after = tuple(a if b is None else b for a,b in zip(before,(x,y,height)))
    row.update(x_m=after[0],y_m=after[1],height_aff_m=after[2],**extra)
    move = Matrix.Translation(after) @ Matrix.Rotation(math.radians(turn),4,'Z') @ Matrix.Translation(-Vector(before))
    for obj in parts(key):
        transforms[obj.name] = move
        changed[obj.name] = key
    assert key in transforms

living = dict(purpose='Living ceiling and LED strips', proposed_group='LIVING_CEILING + LIVING_LED',
              control_type='PROPOSED_MULTI_WAY_SECOND_LOCATION')
place('E1_019_SWITCH',7.8245,4.38,control_pair_with='E1_092_SWITCH',**living)
place('E1_092_SWITCH',control_pair_with='E1_019_SWITCH',**living)
place('E1_094_SWITCH',6.542)
place('E1_102_SWITCH',6.618, height=1.05, purpose='Terrace light beside stair control')
place('E1_013_SOCKET',height=.80, purpose='Visible double outlet below the living room TV')
place('E2_032_SOCKET',height=.96, purpose='Visible double outlet below the bedroom TV')
place('E1_021_SOCKET',y=8.33,height=.24,purpose='Robot charging directly above the dock')
place('E2_047_SWITCH',7.0355,6.04,turn=180,face='E',room='Upper_Hall',purpose='Wardrobe light from hall')
place('L1_097',height=2.67)
place('L2_096',height=2.00)
place('E1_144_SOCKET',10.3946,7.65,2.35,180,face='W',purpose='Living AC power provision')
place('E2_145_SOCKET',10.065,5.3546,2.27,-90,face='S',purpose='Office AC power provision')
place('E2_146_PANEL',wall_x+.045,panel_y,panel_z,purpose='Recessed upper hall panel',
      installation_detail='Center 1.55 m AFF. Proposed recess only, wall and services subject to construction review.')

def metadata(name, props):
    key = changed[name]
    row = points[key]
    props.update(point_id=key, electrical_point=True, room=row['room'], wall_face=row['face'],
                 height_above_finished_floor_m=row['height_aff_m'], purpose=row['purpose'],
                 device_type=row['type'], modules=row['modules'], level=row['level'],
                 circuit_group_proposed=row['proposed_group'], revision=48)
    for prop in ('control_pair_with','control_type'):
        if prop in row:
            props[prop] = row[prop]

for name, move in transforms.items():
    obj = objects[name]
    assert not obj.parent
    obj.matrix_world = move @ obj.matrix_world
    props = dict(obj.items())
    metadata(name, props)
    for k,v in props.items():
        obj[k] = v

bpy.context.window.view_layer = scene.view_layers['Upper_Design']
bpy.context.view_layer.update()
# Cut the hall face only, leaving the opposite surface intact.
wall = objects['R_L2_SOURCE_WALL_5']
bpy.ops.mesh.primitive_cube_add(size=1,location=(wall_x+.04,panel_y,panel_z+3.2))
cutter = bpy.context.object
cutter.dimensions = (.12,.402,.432)
bpy.context.view_layer.update()
mod = wall.modifiers.new('Panel recess','BOOLEAN')
mod.object, mod.operation, mod.solver = cutter, 'DIFFERENCE','EXACT'
bpy.context.view_layer.objects.active = wall
bpy.ops.object.modifier_apply(modifier=mod.name)
objects.remove(cutter,do_unlink=True)
bpy.context.view_layer.update()
hit, point, _, _ = wall.ray_cast(Vector((8,panel_y,panel_z+3.2)),Vector((1,0,0)))
assert hit and abs(point.x-wall_x-.10)<.0001, point

label = 'Upper_Hall_Distribution_Panel'
items[label] = dict(items['Entry_Main_Distribution_Panel'], label=label, group='Upper_Hall', level=2,
                    objects=[o.name for o in parts('E2_146_PANEL')])
for label in (label, 'Stairs_Lower_Wall_Sconce','Stairs_Wall_Sconce'):
    item = items[label]
    corners = [objects[n].matrix_world @ Vector(b) for n in item['objects'] for b in objects[n].bound_box]
    item['bounds'] = [[round(fn(v[i] for v in corners),6) for fn in (min,max)] for i in range(3)]
    print(label,item['bounds'])

scene['electrical_revision'] = 48
scene['interior_revision'] = 'LIBRARY 48.0 lighting and electrical layout'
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
    target = (abs(pos[:,0]-wall_x)<.0001)&(pos[:,2]>-8.401)&(pos[:,2]<-6.47)
    mask = target[idx].all(axis=1)
    assert mask.sum()==2
    # Local coordinates along the wall: forward into screen, then upward.
    ids = np.unique(idx[mask])
    assert len(ids)==4
    a,b,c,d = sorted(ids,key=lambda i:(pos[i,1],-pos[i,2]))
    outer = [a,b,d,c]
    y0,y1 = -pos[a,2],-pos[b,2]
    assert y0 < 7.719 < 8.121 < y1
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
    corners = [(7.719,1.334),(8.121,1.334),(8.121,1.766),(7.719,1.766)]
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


electrical.PROJECT = out
configure()
electrical.PURPOSE_LABELS_UK.update(E1_004_SWITCH='Стеля та резерв',
    E1_013_SOCKET='Під телевізором',E2_032_SOCKET='Під телевізором',
    E1_001_SOCKET='Під вимикачами',E1_024_SWITCH='Пральня',E1_099_SOCKET='Бічний фасад',
    L1_103='Над входом',E1_106_PANEL='Вбудований',E2_146_PANEL='Вбудований',
    E1_019_SWITCH='Стеля та LED',E1_092_SWITCH='Стеля та LED',
    E1_144_SOCKET='Живлення кондиціонера',E2_145_SOCKET='Живлення кондиціонера',
    E2_047_SWITCH='Гардеробна',E1_021_SOCKET='Над базою робота',E1_102_SWITCH='Тераса')
seen = set()
for floor in (1,2):
    bpy.context.window.view_layer = scene.view_layers[['Ground_Design','Upper_Design'][floor-1]]
    bpy.context.view_layer.update()
    bpy.ops.object.select_all(action='DESELECT')
    patch = out / f'new{floor}.glb'
    for point_id in added[floor]:
        for obj in parts(point_id):
            assert obj.visible_get(),obj.name
            obj.select_set(True)
            seen.add(obj.name)
    bpy.ops.export_scene.gltf(filepath=str(patch), use_selection=True, export_format='GLB',
        export_extras=True, export_apply=True, export_cameras=False, export_lights=False)
    name = f'House_Floor_{floor}.glb'
    path = out/name
    path.write_bytes((base/name).read_bytes())
    if floor == 2:
        # An orphan socket by the WC and a duplicate TV socket survive in the old combined mesh.
        remove_merged_fixtures(path,{'PART_Electrical_L2': [
            (((8.44,8.49),(1.08,1.16),(-6.71,-6.63)),436),
            (((6.60,6.63),(1.39,1.47),(-9.83,-9.67)),684)]})
    doc,binary = electrical.read_glb(path.read_bytes())
    if floor == 2:
        binary = recess(doc,binary)
    world = doc['scenes'][doc.get('scene',0)]
    world['extras']['electrical_revision'] = 48
    world['nodes'] = [i for i in world['nodes'] if not doc['nodes'][i]['name'].startswith(discard)]
    axes = Matrix(((1,0,0,0),(0,0,1,0),(0,-1,0,0),(0,0,0,1)))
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
        metadata(key,n.setdefault('extras',{}))
    binary = bytearray(binary)
    electrical.append_patch(doc,binary,patch,floor,list(points.values()),added[floor],revision=48)
    doc['buffers'][0]['byteLength'] = len(binary)
    doc,binary,_ = electrical.compact(doc,binary,expected_pivots=20 if floor==1 else 0)
    assert not any(n['name'].startswith(discard) for n in doc['nodes'])
    path.write_bytes(electrical.write_glb(doc,binary))
    svg = out/f'exports/Electrical_Points_Floor_{floor}.svg'
    lines = (base/svg.name).read_text(encoding='utf8').splitlines()
    svg.write_text('\n'.join(line for line in lines if 'локальні датчики руху' not in line)+'\n',encoding='utf8')
    report = electrical.rewrite_electrical_svg(floor,list(points.values()))
    print(report)
    titles = ElementTree.parse(svg).findall('.//{*}circle/{*}title')
    assert {t.text.split(' / ')[0] for t in titles} == {k for k,r in points.items() if r['level']==floor}

assert seen==set(transforms), set(transforms)-seen
for label, records in [('placements', items), ('electrical_points', points)]:
    (out / (label + '.json')).write_bytes((json.dumps(list(records.values()), ensure_ascii=False, indent=2)+'\n').encode('utf8'))
print('Electrical package staged',len(points))
