"""Stage both floors from the local revision 57 snapshot."""
import json
import math
import shutil
import sys
from pathlib import Path

import bpy
from mathutils import Matrix, Quaternion, Vector

root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(root / 'automation'))
import update_revision31_electrical as api
from update_revision34_first_package import remove_merged_fixtures
from update_revision45_services import configure

base = root / '.local-preview/pre-revision58'
out = root / '.local-preview/stage58'
(out / 'exports').mkdir(exist_ok=True, parents=True)
master = 'House_Library_Design.blend'
bpy.ops.wm.open_mainfile(filepath=str(base / master))
scene = bpy.context.scene
assert scene['interior_revision'].startswith('LIBRARY 57.')
window = bpy.context.window
old_layer = window.view_layer
window.view_layer = scene.view_layers['Upper_Design']
window.view_layer.update()
objects = bpy.data.objects


def read(name):
    return json.loads((base / (name + '.json')).read_bytes())


def write(name, data):
    (out / (name + '.json')).write_bytes((json.dumps(data, ensure_ascii=False, indent=2)+'\n').encode())


items = {r['label']: r for r in read('placements')}
points = {r['id']: r for r in read('electrical_points')}
axes = Matrix(((1,0,0,0),(0,0,1,0),(0,-1,0,0),(0,0,0,1)))


def relocate(old, new, angle=0, width=1):
    return (Matrix.Translation(new) @ Matrix.Rotation(math.radians(angle), 4, 'Z')
            @ Matrix.Diagonal((1,width,1,1)) @ Matrix.Translation(-Vector(old)))


def bounds(parts):
    corners = [o.matrix_world @ Vector(p) for o in parts for p in o.bound_box]
    return [[min(v[j] for v in corners), max(v[j] for v in corners)] for j in range(3)]


def parts(label):
    return [objects[k] for k in items[label]['objects']]


def assembly(key):
    return [o for o in scene.objects if o.name==key or o.name.startswith(key+'_')]


# Preserve every unrelated mesh. These three obsolete plates were baked into
# combined room geometry as well as (for data) exported as separate nodes.
retired = set()
changed = {1:set(),2:set()}
copies = {}
offsets = {}
for key in [k for k,p in points.items() if p['type']=='DATA'] + ['E2_044_SOCKET','L2_095']:
    points.pop(key)
    for o in assembly(key):
        retired.add(o.name)
        objects.remove(o,do_unlink=True)
del items['Child_Reading_Sconce']


def clone(o, name):
    twin = o.copy()
    twin.name = name
    assert twin.name == name, name
    o.users_collection[0].objects.link(twin)
    return twin


def shift(label, delta, new=None):
    group = parts(label)
    if new:
        group = [clone(o, f'LIB_{new}_{i}') for i,o in enumerate(group)]
        items[new] = dict(items[label], label=new, group='Child_Room',objects=[o.name for o in group])
        copies['LIB_'+new] = 'LIB_'+label
    for o in group:
        assert not o.parent
        o.matrix_world = delta @ o.matrix_world
    window.view_layer.update()
    row=items[new or label]
    row['bounds']=bounds(group)
    if new or label.startswith('Office_Curtain'):
        row['scale']=list(group[0].scale)
    # Apply the same world transform in floor-local coordinates to the
    # existing GLB mesh, preserving UVs and the shared library materials.
    offsets['LIB_'+(new or label)] = Matrix.Translation((0,0,-3.2)) @ delta @ Matrix.Translation((0,0,3.2))


# Clear the narrow balcony switch pier and give the nightstand room by the window.
shift('Office_Curtain_0.3',relocate((10.35,.3,0),(10.35,.263,0),0,.54))
for label in ['Child_Single_Bed','Child_Plush_Toy']:
    shift(label,Matrix.Translation((0,.115,0)))
shift('Child_Desk_Chair',Matrix.Translation((.195,0,0)))
chair=items['Child_Desk_Chair']['bounds'][0]
assert chair[0]-items['Child_Single_Bed']['bounds'][0][1]>.58
assert items['Child_Desk']['bounds'][0][0]-chair[1]>.055
shift('Bedroom_Nightstand_8.78',relocate((11.05,8.78,3.2),(5.70,.425,3.2),180),'Child_Nightstand')
shift('Office_Task_Lamp_1',relocate((8.532,.61,4.001),(5.774,.425,3.681)) @
      Matrix.Translation((8.532,.61,4.001)) @ Matrix.Diagonal((.72,.72,.72,1)) @
      Matrix.Translation((-8.532,-.61,-4.001)),'Child_Task_Lamp')
task=clone(objects['Office_task_light_1'],'Child_task_light')
task.location=(5.774,.57,3.91)
assert bounds(parts('Child_Nightstand'))[1][1] < bounds(parts('Child_Single_Bed'))[1][0]
assert bounds(parts('Child_Single_Bed'))[1][1]+.85 < bounds(parts('Child_Wardrobe'))[1][0]

# Two library flush fittings, each centered on its own work area.
for key,x,y,purpose in [('L2_063',9.28,1.39,'Balcony desk ceiling light'),
                         ('L2_153',10.08,4.03,'Entrance desk ceiling light')]:
    label = 'Flush_'+key
    group = parts('Flush_L2_063')
    if key!='L2_063':
        group=[clone(o,o.name.replace('L2_063',key)) for o in group]
        items[label]=dict(items['Flush_L2_063'],label=label,objects=[o.name for o in group])
    src=points['L2_063']
    delta=Vector((x-src['x_m'],y-src['y_m'],0))
    points[key]=dict(src,id=key,x_m=x,y_m=y,purpose=purpose)
    for o in group:
        o.location+=delta
        o['point_id'],o['purpose']=key,purpose
        retired.add(o.name)
        changed[2].add(o.name)
    light=objects['Office_ceiling']
    if key!='L2_063':
        light=clone(light,'Office_ceiling_entrance')
    light.location.x=x
    light.location.y=y
    window.view_layer.update()
    items[label]['bounds']=bounds(group)


def metadata(o,key):
    p=points[key]
    o['point_id'],o['wall_face'],o['purpose']=key,p['face'],p['purpose']
    o['height_above_finished_floor_m'],o['modules']=p['height_aff_m'],p['modules']
    o['room'],o['circuit_group_proposed']=p['room'],p['proposed_group']
    o['revision']=58
    changed[p['level']].add(o.name)
    retired.add(o.name)


def install(key,x,y,h,purpose,face=None,angle=0):
    row=points[key]
    level=row['level']
    target=Vector((x,y,h+(level-1)*3.2))
    delta=relocate(objects[key].location,target,angle)
    row.update(x_m=x,y_m=y,height_aff_m=h,face=face or row['face'],purpose=purpose)
    normal=Vector(dict(N=(0,1,0),S=(0,-1,0),W=(-1,0,0),E=(1,0,0))[row['face']])
    for o in assembly(key):
        o.matrix_world=delta @ o.matrix_world
        metadata(o,key)
        if o.name!=key and row['type']!='AC':
            assert (o.location-target).dot(normal)>.005,(key,o.name)
    window.view_layer.update()
    across=Vector((-normal.y,normal.x,0))
    walls=[o for o in window.view_layer.objects if o.name.startswith(f'R_L{level}_SOURCE_WALL')]
    w,b,gap=(.43,.135,.102) if row['type']=='AC' else (.0375*row['modules'],.037,.0055)
    for dx,dz in [(0,0)]+[(i*w,j*b) for i in (-1,1) for j in (-1,1)]:
        pt=target+across*dx+Vector((0,0,dz))
        gaps=[]
        for wall in walls:
            inv=wall.matrix_world.inverted()
            hit,pos,_,_=wall.ray_cast(inv@(pt+normal*.05),inv.to_3x3()@-normal)
            if hit:
                gaps.append((pt-wall.matrix_world@pos).dot(normal))
        assert any(abs(d-gap)<.00065 for d in gaps),(key,pt,gaps)


def widen(key,modules):
    plate=objects[key]
    children=sorted([o for o in assembly(key) if o!=plate],key=lambda o:o.location.y)
    count=len(children)//points[key]['modules']
    for i,o in enumerate(children[:count]):
        twin=clone(o,key+('_rocker.001' if count==1 else f'_hole.{4+i:03d}'))
        twin.location.y-=.075
    for o in assembly(key):
        if o!=plate:
            o.location.y+=.0375
    plate.dimensions.y=.075*modules
    points[key]['modules']=modules
    window.view_layer.update()


widen('E2_037_SWITCH',2)
install('E2_037_SWITCH',8.4655,4.043,1.05,'Two keys for balcony and entrance desk lights')
install('E2_132_SWITCH',10.4445,.376,1.05,'Balcony light on hinge-side pier')
install('E2_119_AC',11.298,4.50,2.39,'Office indoor unit above the entrance desk','W',-90)
install('E2_145_SOCKET',11.3945,5.075,2.33,'Office AC power provision','W',-90)
items['AirConditioner_Office']['bounds']=bounds(parts('AirConditioner_Office'))
assert abs(items['AirConditioner_Office']['bounds'][0][1]-11.4)<.001
install('E2_084_SOCKET',8.3344,2.46,.30,'General outlet near child desk clear of door')
# Keep the original double socket intact, centered over the nightstand.
install('E2_082_SOCKET',5.49555,.425,.68,'Double outlet above the child nightstand')
assert points['E2_082_SOCKET']['modules']==2 and len(assembly('E2_082_SOCKET'))==5

window.view_layer=scene.view_layers['Ground_Design']
widen('E1_152_SOCKET',3)
install('E1_152_SOCKET',9.4846,7.30,1.14,'Triple outlet on fixed kitchen divider')

scene['interior_revision']='LIBRARY 58.0 Office lights, child bedside and power points'
scene['electrical_revision']=58
window.view_layer=old_layer
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(out/master),compress=True,relative_remap=False)
rows=list(points.values())
for level,layer in [(1,'Ground_Design'),(2,'Upper_Design')]:
    floor=f'House_Floor_{level}.glb'
    window.view_layer=scene.view_layers[layer]
    bpy.ops.object.select_all(action='DESELECT')
    for k in sorted(changed[level]):
        assert objects[k].visible_get(),k
        objects[k].select_set(True)
    patch=out/f'changes{level}.glb'
    bpy.ops.export_scene.gltf(filepath=str(patch),use_selection=True,export_format='GLB',
        export_apply=True,export_extras=True,export_cameras=False,export_lights=False)
    shutil.copyfile(base/floor,out/floor)
    if level==2:
        remove_merged_fixtures(out/floor,{
            'PART_DESIGN_Child_Room':[
                (((8.31,8.35),(.25,.35),(-3.51,-3.35)),684),
                (((8.30,8.33),(1.06,1.14),(-1.64,-1.56)),376)],
            'PART_Electrical_L2':[
                (((6.60,6.63),(1.39,1.47),(-10.07,-9.99)),376)]})
    doc,data=api.read_glb((out/floor).read_bytes())
    binary=bytearray(data)
    world=doc['scenes'][doc.get('scene',0)]
    nodes={n['name']:n for n in doc['nodes']}
    world['nodes']=[i for i in world['nodes'] if doc['nodes'][i]['name'] not in retired]
    if level==2:
        for name,source in copies.items():
            node=dict(nodes[source],name=name)
            nodes[name]=node
            world['nodes'].append(len(doc['nodes']))
            doc['nodes'].append(node)
        for name,delta in offsets.items():
            node=nodes[name]
            assert 'matrix' not in node
            x,y,z,w=node.get('rotation',(0,0,0,1))
            src=Matrix.LocRotScale(Vector(node.get('translation',(0,0,0))),
                                    Quaternion((w,x,y,z)),Vector(node.get('scale',(1,1,1))))
            pos,rot,scale=(axes @ delta @ axes.transposed() @ src).decompose()
            node.update(translation=list(pos),rotation=[rot.x,rot.y,rot.z,rot.w],scale=list(scale))
    api.append_patch(doc,binary,patch,level,rows,[k for k in points if k in changed[level]],revision=58)
    world['extras']['interior_revision']=58
    doc['buffers'][0]['byteLength']=len(binary)
    doc,binary,_=api.compact(doc,binary,expected_pivots=0)
    assert len({n['name'] for n in doc['nodes']})==len(doc['nodes'])
    assert not any('_DATA' in n['name'] or n['name'].startswith(('L2_095','E2_044')) for n in doc['nodes'])
    (out/floor).write_bytes(api.write_glb(doc,binary))

write('placements',list(items.values()))
write('electrical_points',rows)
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
