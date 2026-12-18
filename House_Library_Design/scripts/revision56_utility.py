"""Rebuild the kitchen corner and utility wall from the revision 55 snapshot."""
import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Matrix, Vector

root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(root / 'automation'))
import update_revision31_electrical as api
from update_revision45_services import configure

base = root / '.local-preview/pre-revision56'
out = root / '.local-preview/stage56'
(out / 'exports').mkdir(parents=True, exist_ok=True)
master = 'House_Library_Design.blend'
floor = 'House_Floor_1.glb'
bpy.ops.wm.open_mainfile(filepath=str(base / master))
scene = bpy.context.scene
assert scene['interior_revision'].startswith('LIBRARY 55.')
window = bpy.context.window
old_layer = window.view_layer
window.view_layer = scene.view_layers['Ground_Design']
window.view_layer.update()
objects = bpy.data.objects


def read(name):
    return json.loads((base / (name + '.json')).read_bytes())


def save(name, data):
    (out / (name + '.json')).write_bytes((json.dumps(data, ensure_ascii=False, indent=2)+'\n').encode())


items = {r['label']: r for r in read('placements')}
points = {r['id']: r for r in read('electrical_points')}
doc, data = api.read_glb((base / floor).read_bytes())
binary = bytearray(data)
world = doc['scenes'][doc.get('scene', 0)]
nodes = {n['name']: n for n in doc['nodes']}
retired, patch_names = set(), set()


def erase(names):
    for name in names:
        assert name in nodes, name
        retired.add(name)
        objects.remove(objects[name], do_unlink=True)


def move(label, delta):
    # Retain library textures and original mesh transforms in both representations.
    for name in items[label]['objects']:
        o = objects[name]
        assert not o.parent and 'matrix' not in nodes[name], name
        o.location += Vector(delta)
        t = nodes[name].setdefault('translation', [0,0,0])
        nodes[name]['translation'] = [t[0]+delta[0], t[1]+delta[2], t[2]-delta[1]]


def bounds(label):
    corners = [objects[k].matrix_world @ Vector(v)
               for k in items[label]['objects'] for v in objects[k].bound_box]
    return [[min(v[j] for v in corners), max(v[j] for v in corners)] for j in range(3)]


def board(group, name, x, y, z, material, radius=.002):
    # All component ranges are measured from the same finished floor datum.
    dims = [b-a for a,b in (x,y,z)]
    assert min(dims) > 0
    bpy.ops.mesh.primitive_cube_add(size=1, location=[(a+b)/2 for a,b in (x,y,z)])
    o = bpy.context.object
    o.name = name
    assert o.name == name
    o.dimensions = dims
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    owner = 'R9_Tower_Upper_Front' if group == utility else 'LIB_Kitchen_Coffee_Case'
    for c in list(o.users_collection):
        c.objects.unlink(o)
    objects[owner].users_collection[0].objects.link(o)
    o.data.materials.append(bpy.data.materials[material])
    edge = o.modifiers.new('Soft edges', 'BEVEL')
    edge.width = radius
    edge.segments = 3
    items[group]['objects'].append(name)
    patch_names.add(name)


# The 680 mm return between the window and the perpendicular wall now carries
# the existing 440 mm appliance. Do not model a flue route from a screenshot.
coffee = 'Kitchen_Coffee'
utility = 'Laundry_Linen_Station'
boiler = 'Kitchen_Gas_Boiler'
items[boiler] = items.pop('Laundry_Gas_Boiler')
items[boiler].update(label=boiler, group='Kitchen')
move(boiler, (0, 4.275-2.88, 0))
upper = [k for k in items[coffee]['objects'] if k.startswith(('LIB_Kitchen_Coffee_Upper','LIB_Kitchen_Coffee_Pull'))]
assert len(upper) == 5
erase(upper)
items[coffee]['objects'] = [k for k in items[coffee]['objects'] if k not in upper]
metal = 'R7 Brushed warm metal'
oak = 'R7 Natural vertical oak'
greige = 'R7 Warm greige cabinet'
stone = 'LIBRARY_PBR_Warm_Stone'

# Face the stack toward the doorway, across the clear strip beside the pantry.
stack = ['Laundry_Washer','Laundry_Stacking_Kit','Laundry_Dryer','Laundry_Aligned_Tower']
for label in stack:
    move(label, (0,-.48,0))
erase(items.pop('Laundry_Boiler_Low_Storage')['objects'])
items[utility] = dict(label=utility, group='Laundry', level=1, role='pullout_hamper_counter_and_linen_storage',
                      source_url='', license='PROJECT_CUSTOM', objects=[])


def unit(name,x,y,z,mat=greige,edge=.002):
    board(utility,'LIB_Laundry_Linen_'+name,x,y,z,mat,edge)


width = (3.305,3.78)
unit('Toe',(9.835,10.33),(3.32,3.766),(.002,.097),'R7 Graphite details')
unit('Deck',(9.774,10.365),width,(.097,.115))
unit('Back',(10.347,10.365),width,(.115,.87))
for i,y in enumerate([(3.305,3.323),(3.762,3.78)]):
    unit('Side'+str(i),(9.774,10.347),y,(.115,.87))
unit('Worktop',(9.737,10.38),(3.302,3.783),(.87,.905),stone,.005)
# Ventilated oak front and open-top bin. The pull does not project past the washer.
unit('Bin_Base',(9.776,10.255),(3.337,3.748),(.13,.148),oak)
unit('Bin_Back',(10.237,10.255),(3.337,3.748),(.148,.716),oak)
for i,y in enumerate([(3.337,3.355),(3.73,3.748)]):
    unit('Bin_Wall'+str(i),(9.776,10.237),y,(.148,.716),oak)
for i in range(9):
    h=.117+i*.083
    unit('Slat'+str(i),(9.753,9.776),(3.31,3.775),(h,h+.076),oak,.003)
unit('Handle',(9.729,9.753),(3.442,3.642),(.804,.82),metal,.004)
unit('Niche_Back',(10.351,10.369),width,(.906,1.801),oak)
unit('Shelf',(10.021,10.351),width,(1.368,1.392),oak)
move('Laundry_Towels',(.176,.0925,1.392-1.819))
unit('Upper',(9.91,10.369),width,(1.801,2.619))
unit('Upper_Door',(9.891,9.91),(3.309,3.776),(1.807,2.613))
unit('Upper_Pull',(9.87,9.891),(3.442,3.642),(1.852,1.868),metal,.004)
window.view_layer.update()
for label in [boiler, coffee, utility, 'Laundry_Towels', *stack]:
    items[label]['bounds'] = bounds(label)
assert bounds(boiler)[1][1] < 4.56 and bounds(boiler)[0][0] - bounds('Kitchen_Oven_Housing')[0][1] > .65
assert bounds(coffee)[2][1] < 1.56
assert bounds(stack[-1])[1][0] > 2.601 and bounds(stack[-1])[1][1] < bounds(utility)[1][0]
assert bounds('Laundry_Shallow_Pantry')[1][0] > bounds(stack[-1])[1][1]
assert bounds(utility)[0][0] - bounds('Laundry_Shallow_Pantry')[0][1] > .65

# Reuse point IDs so the legend, glTF metadata and circuit proposals remain consistent.
targets = {
    'E1_022_SOCKET': (9.49, 2.6057, .85),
    'E1_023_SOCKET': (9.49, 2.6057, 1.30),
    'E1_093_SOCKET': (9.86, 3.925392, 1.68),
}
changed = list(targets)
points['E1_093_SOCKET'].update(room='Kitchen', purpose='Kitchen boiler on window return',
    installation_detail='Proposed on the adjacent kitchen wall. Confirm exact position and supply with the installed boiler manual and installer.')
for key, appliance in [('E1_022_SOCKET','Washer'),('E1_023_SOCKET','Dryer')]:
    points[key].update(purpose=appliance+' plug on right wall in front of stack',
        installation_detail='Accessible from the aisle. Verify original cord reach and routing alongside the stack with the installer.')
    assert targets[key][0]+.0375 < bounds(stack[-1])[0][0]-.13
for key, position in targets.items():
    row = points[key]
    target = Vector(position)
    angle = {'W':-math.pi/2,'N':0}[row['face']]
    delta = Matrix.Translation(target) @ Matrix.Rotation(angle,4,'Z') @ Matrix.Translation(-objects[key].location)
    row.update(x_m=position[0],y_m=position[1],height_aff_m=position[2],face='N')
    normal = Vector((0,1,0))
    assembly = [o for o in scene.objects if o.name==key or o.name.startswith(key+'_')]
    assert len(assembly)==3
    for o in assembly:
        retired.add(o.name)
        patch_names.add(o.name)
        o.matrix_world = delta @ o.matrix_world
        o['wall_face'] = row['face']
        o['room'],o['purpose'],o['height_above_finished_floor_m'] = row['room'],row['purpose'],row['height_aff_m']
        if o.name!=key:
            assert (o.location-target).dot(normal) > .005
    wall = objects['R_L1_SOURCE_WALL_6']
    inv = wall.matrix_world.inverted()
    for dx,dz in [(0,0)] + [(x,z) for x in (-.0375,.0375) for z in (-.0375,.0375)]:
        pt = target + Vector((-normal.y*dx, normal.x*dx, dz))
        hit,pos,_,_ = wall.ray_cast(inv @ (pt+normal*.05),inv.to_3x3() @ -normal)
        gap = (pt-wall.matrix_world @ pos).dot(normal)
        assert hit and abs(gap-.0055)<.0006,(key,pt,gap)
window.view_layer.update()
scene['interior_revision']='LIBRARY 56.0 Kitchen boiler and utility room'
scene['electrical_revision']=56
window.view_layer=old_layer
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(out/master), compress=True,relative_remap=False)
window.view_layer=scene.view_layers['Ground_Design']
bpy.ops.object.select_all(action='DESELECT')
for k in sorted(patch_names):
    assert objects[k].visible_get(), k
    objects[k].select_set(True)
patch = out/'utility.glb'
bpy.ops.export_scene.gltf(filepath=str(patch),use_selection=True,export_format='GLB',
    export_apply=True,export_extras=True,export_cameras=False,export_lights=False)
rows = list(points.values())
world['nodes'] = [i for i in world['nodes'] if doc['nodes'][i]['name'] not in retired]
api.append_patch(doc,binary,patch,1,rows,changed,revision=56)
for n in doc['nodes']:
    if n['name'] in patch_names and n['name'].startswith('LIB_'):
        n['extras'] = dict(floor=1,level=1,revision=56,viewer_walls=False)
world['extras']['interior_revision']=56
# Reuse the kitchen stone material so the small counter adds no extra texture downloads.
tops = {n['name']: doc['meshes'][n['mesh']]['primitives'][0] for n in doc['nodes']
        if n['name'] in ('LIB_Kitchen_Coffee_Top','LIB_Laundry_Linen_Worktop')}
assert len(tops)==2 and all(doc['materials'][p['material']]['name']==stone for p in tops.values())
tops['LIB_Laundry_Linen_Worktop']['material'] = tops['LIB_Kitchen_Coffee_Top']['material']
doc['buffers'][0]['byteLength']=len(binary)
doc,binary,_=api.compact(doc,binary,expected_pivots=0)
assert len({n['name'] for n in doc['nodes']})==len(doc['nodes'])
(out/floor).write_bytes(api.write_glb(doc,binary))
save('placements', list(items.values()))
save('electrical_points', rows)
titles={'Kitchen':'Кухня · котел біля вікна та кавова зона','Laundry':'Пральня · колона техніки та кошик для білизни'}
save('gallery_views',[[k,titles.get(k,v)] for k,v in read('gallery_views')])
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
api.PURPOSE_LABELS_UK.update(E1_093_SOCKET='Котел біля вікна', E1_151_SOCKET='Кавова зона', E1_152_SOCKET='Півострів',
    E1_022_SOCKET='Пральна машина · праворуч', E1_023_SOCKET='Сушарка · праворуч')
svg = out/'exports/Electrical_Points_Floor_1.svg'
svg.write_bytes((base/svg.name).read_bytes())
report = api.rewrite_electrical_svg(1, rows)
print(report)
assert not report['labels_without_collision_slot']
