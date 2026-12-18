"""Stage the boiler cover and left-hand laundry stack from a revision 56 snapshot."""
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

base = root / '.local-preview/pre-revision57'
out = root / '.local-preview/stage57'
(out / 'exports').mkdir(parents=True, exist_ok=True)
master = 'House_Library_Design.blend'
floor = 'House_Floor_1.glb'
bpy.ops.wm.open_mainfile(filepath=str(base / master))
scene = bpy.context.scene
assert scene['interior_revision'].startswith('LIBRARY 56.')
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
    owner = 'LIB_Kitchen_Coffee_Case'
    for c in list(o.users_collection):
        c.objects.unlink(o)
    objects[owner].users_collection[0].objects.link(o)
    o.data.materials.append(bpy.data.materials[material])
    edge = o.modifiers.new('Soft edges', 'BEVEL')
    edge.width = radius
    edge.segments = 3
    items[group]['objects'].append(name)
    patch_names.add(name)


# Two front-facing leaves on the same run as the appliance column. The
# shallow racks swing away with the right leaf, leaving the boiler bay clear.
cover = 'Kitchen_Boiler_Cabinet'
items[cover] = dict(label=cover, group='Kitchen', level=1, role='hinged_boiler_fronts_with_door_racks',
                    source_url='', license='PROJECT_CUSTOM', objects=[])
finish = 'Main_Slot.001'
metal = 'R7 Brushed warm metal'
hinges = {}


def cabinet(name, x, y, z, material=finish, leaf=None):
    name = 'LIB_Kitchen_Boiler_' + name
    board(cover, name, x, y, z, material)
    if leaf is not None:
        # Pivot in glTF coordinates, signed opening angle in radians.
        hinge = [9.365 if leaf == 0 else 10.36, 0, -4.585,
                 math.pi/2 if leaf == 0 else -math.pi/2]
        hinges[name] = hinge
        objects[name]['boiler_hinge'] = hinge


for i, (edge, span, handle) in enumerate([
        ((9.354,9.372),(9.365,9.859),9.808),
        (None,(9.866,10.36),9.917)]):
    if i == 0:
        cabinet('Side_0',edge,(3.945,4.582),(1.356,2.872))
    else:
        # The outside wall closes this side. Only a narrow front filler is needed.
        cabinet('Jamb', (10.358,10.397), (4.526,4.582), (1.356,2.872))
    cabinet(f'Front_{i}',span,(4.585,4.606),(1.356,2.872),leaf=i)
    cabinet(f'Pull_{i}',(handle-.007,handle+.007),(4.606,4.63),(1.532,1.709),metal,i)

for i,h in enumerate((1.466,1.771,2.076)):
    cabinet(f'Rack_{i}',(9.408,9.807),(4.445,4.585),(h,h+.016),finish,0)
    for j,x in enumerate(((9.408,9.422),(9.793,9.807))):
        cabinet(f'Rack_End_{i}_{j}',x,(4.445,4.585),(h+.016,h+.107),finish,0)
    cabinet(f'Rack_Rail_{i}',(9.422,9.793),(4.45,4.461),(h+.078,h+.098),metal,0)

window.view_layer.update()
items[cover]['bounds'] = bounds(cover)
bx,by,bz = bounds('Kitchen_Gas_Boiler')
assert 9.807 < bx[0] and bx[1] < 10.40 and by[1] < 4.585
assert 1.356 < bz[0] < bz[1] < 2.872
# The window-side return must stop short of the boiler's outer casing.
assert by[1] < 4.51

# Restore the original stacked pair and relocate the entire linen station.
# No meter geometry is inferred from the approximate location.
stack = ['Laundry_Washer','Laundry_Stacking_Kit','Laundry_Dryer','Laundry_Aligned_Tower']
linen = ['Laundry_Linen_Station','Laundry_Towels']
for label in stack:
    move(label, (0,.48,0))
for label in linen:
    move(label, (0,-.679,0))
window.view_layer.update()
for label in stack+linen:
    items[label]['bounds'] = bounds(label)
tower = bounds(stack[-1])
pantry = bounds('Laundry_Shallow_Pantry')
assert 2.6002 < bounds(linen[0])[1][0] < bounds(linen[0])[1][1] < tower[1][0] < tower[1][1] < 3.7996
assert tower[0][0]-pantry[0][1] > .59

# Expose the real rear wall above the towel shelf so the two socket plates
# sit on masonry in both normal and electrical views.
back = 'LIB_Laundry_Linen_Niche_Back'
items[linen[0]]['objects'].remove(back)
retired.add(back)
objects.remove(objects[back], do_unlink=True)
board(linen[0], 'LIB_Laundry_Linen_Lower_Back', (10.351,10.369),
      (2.626,3.101), (.906,1.392), 'R7 Natural vertical oak')
window.view_layer.update()
items[linen[0]]['bounds'] = bounds(linen[0])
targets = {
    'E1_022_SOCKET': (10.394603, 2.945, 1.635),
    'E1_023_SOCKET': (10.394603, 2.785, 1.635),
    'E1_093_SOCKET': (9.80, 3.925392, 1.68),
}
assert bounds('Laundry_Towels')[2][1] + .1 < targets['E1_022_SOCKET'][2] < 1.801-.10
changed = list(targets)
for key, appliance in [('E1_022_SOCKET','Washer'),('E1_023_SOCKET','Dryer')]:
    points[key].update(purpose=appliance+' outlet on rear wall above towel shelf',
        installation_detail='Proposed in the open recess. Verify original cord reach and routing with the installer.')
    assert 2.626+.08 < targets[key][1] < 3.101-.08
for key, position in targets.items():
    row = points[key]
    target = Vector(position)
    assert row['face']=='N'
    kitchen = key == 'E1_093_SOCKET'
    angle = 0 if kitchen else math.pi/2
    delta = Matrix.Translation(target) @ Matrix.Rotation(angle,4,'Z') @ Matrix.Translation(-objects[key].location)
    row.update(x_m=position[0],y_m=position[1],height_aff_m=position[2],face='N' if kitchen else 'W')
    normal = Vector((0,1,0) if kitchen else (-1,0,0))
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
scene['interior_revision']='LIBRARY 57.0 Boiler enclosure and left-hand laundry stack'
scene['electrical_revision']=57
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
api.append_patch(doc,binary,patch,1,rows,changed,revision=57)
for n in doc['nodes']:
    if n['name'] in patch_names and n['name'].startswith('LIB_'):
        n['extras'] = dict(floor=1,level=1,revision=57,viewer_walls=False)
        if n['name'] in hinges:
            n['extras']['boiler_hinge'] = hinges[n['name']]
world['extras']['interior_revision']=57
doc['buffers'][0]['byteLength']=len(binary)
doc,binary,_=api.compact(doc,binary,expected_pivots=0)
assert len({n['name'] for n in doc['nodes']})==len(doc['nodes'])
(out/floor).write_bytes(api.write_glb(doc,binary))
save('placements', list(items.values()))
save('electrical_points', rows)
titles={'Kitchen':'Кухня · шафа для котла біля вікна','Laundry':'Пральня · техніка ліворуч і кошик праворуч'}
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
    E1_022_SOCKET='Пральна машина · ніша', E1_023_SOCKET='Сушарка · ніша')
svg = out/'exports/Electrical_Points_Floor_1.svg'
svg.write_bytes((base/svg.name).read_bytes())
report = api.rewrite_electrical_svg(1, rows)
print(report)
assert not report['labels_without_collision_slot']
