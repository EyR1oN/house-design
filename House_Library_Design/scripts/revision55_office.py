"""Stage office layout from an untouched revision 54 snapshot in .local-preview/pre-revision55."""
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

base = root / '.local-preview/pre-revision55'
out = root / '.local-preview/stage55'
(out / 'exports').mkdir(exist_ok=True, parents=True)
master = 'House_Library_Design.blend'
floor = 'House_Floor_2.glb'
bpy.ops.wm.open_mainfile(filepath=str(base / master))
scene = bpy.context.scene
assert scene['interior_revision'].startswith('LIBRARY 54.')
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
# Old embedded copies in the combined mesh would remain visible after moving the named
# Ethernet ports and printer outlet. Remove the coincident fitness outlet copy as well.
shutil.copyfile(base / floor, out / floor)
remove_merged_fixtures(out / floor, {'PART_Electrical_L2': [
    (((11.38,11.41),(1.08,1.16),(-3.52,-3.44)),376),
    (((11.38,11.41),(1.08,1.16),(-4.85,-4.77)),376),
    (((8.455,8.48),(1.10,1.18),(-1.69,-1.53)),684),
    (((8.455,8.48),(.26,.34),(-2.77,-2.61)),684),
]})
doc, data = api.read_glb((out / floor).read_bytes())
binary = bytearray(data)
world = doc['scenes'][doc.get('scene', 0)]
nodes = {n['name']: n for n in doc['nodes']}
axes = Matrix(((1,0,0,0),(0,0,1,0),(0,-1,0,0),(0,0,0,1)))


def relocate(old, new, angle=0, width=1):
    return (Matrix.Translation(new) @ Matrix.Rotation(math.radians(angle), 4, 'Z')
            @ Matrix.Diagonal((1,width,1,1)) @ Matrix.Translation(-Vector(old)))


def bounds(parts):
    corners = [o.matrix_world @ Vector(p) for o in parts for p in o.bound_box]
    return [[min(v[j] for v in corners), max(v[j] for v in corners)] for j in range(3)]


def parts(label):
    return [objects[k] for k in items[label]['objects']]


def move(label, delta):
    row = items[label]
    # Library assets have a single world-space GLB mesh, PCs have separate local parts.
    for k in (['LIB_'+label] if 'LIB_'+label in nodes else row['objects']):
        node = nodes[k]
        assert 'matrix' not in node
        x,y,z,w = node.get('rotation', (0,0,0,1))
        src = Matrix.LocRotScale(Vector(node.get('translation', (0,0,0))),
                                 Quaternion((w,x,y,z)), Vector(node.get('scale', (1,1,1))))
        pos,rot,scale = (axes @ delta @ axes.transposed() @ src).decompose()
        node.update(translation=list(pos), rotation=[rot.x,rot.y,rot.z,rot.w], scale=list(scale))
    group = parts(label)
    for o in group:
        assert not o.parent
        o.matrix_world = delta @ o.matrix_world
    window.view_layer.update()
    row['bounds'] = bounds(group)


# Keep the high ledge, monitors, keyboard and chair at full scale. Narrow only the balcony desk.
for i, src, dst, angle in [(1,(11.055,3.22,0),(9.04,.545,0),-90),
                            (2,(11.055,4.52,0),(11.055,4.685,0),0)]:
    pose = relocate(src,dst,angle)
    move(f'Office_Desk_{i}', relocate(src,dst,angle,1.12/1.19 if i==1 else 1))
    for label in ('Chair_{}','Keyboard_{}'):
        move('Office_'+label.format(i),pose)
    for monitor,offset in [(1,.037),(2,.017)]:
        move(f'Office_Monitor_{i}_{monitor}',pose @ Matrix.Translation((0,offset,0)))
    move(f'Office_PC_{i}',pose @ Matrix.Translation((0,.04 if i==1 else 0,0)))
    # Keep the arm away from the screens and the lamp base on the worktop.
    lamp_pose = pose @ Matrix.Translation((-.20, -.068 if i==1 else -.09, 0))
    move(f'Office_Task_Lamp_{i}',lamp_pose)
    light = objects[f'Office_task_light_{i}']
    light.matrix_world = lamp_pose @ light.matrix_world
items['Office_Desk_1']['scale'] = list(parts('Office_Desk_1')[0].scale)
printer = relocate((8.77,1.4,0),(11.09,3.33,0),180)
for name in ('Office_Printer_Sideboard','Office_3D_Printer'):
    move(name,printer)

# Preserve the books and plant on two floating shelves above the balcony workstation.
retired = {'LIB_Office_Bookcase'}
for o in parts('Office_Bookcase'):
    objects.remove(o, do_unlink=True)
del items['Office_Bookcase']
shelves = []
for i,z in enumerate((4.84,5.25)):
    bpy.ops.mesh.primitive_cube_add(size=1, location=(9.04,.346,z-.015))
    board = bpy.context.object
    board.name = f'LIB_Office_Wall_Shelf_{i+1}'
    board.dimensions = (1.08,.29,.03)
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    for col in list(board.users_collection):
        col.objects.unlink(board)
    parts('Office_Desk_1')[0].users_collection[0].objects.link(board)
    board.data.materials.append(bpy.data.materials['INTERIOR4_WarmWhite'])
    bevel = board.modifiers.new('Rounded edge','BEVEL')
    bevel.width = .004
    bevel.segments = 3
    shelves.append(board)
window.view_layer.update()
items['Office_Wall_Shelves'] = dict(label='Office_Wall_Shelves',role='built_in_shelves',
    group='Office',level=2,bounds=bounds(shelves),objects=[o.name for o in shelves])
for label,x,z in [('Office_Books_0',8.79,4.84),('Office_Books_2',9.28,5.25),('Office_Shelf_Plant',9.36,4.84)]:
    bx,by,bz = bounds(parts(label))
    move(label,Matrix.Translation((x-sum(bx)/2,.346-sum(by)/2,z-bz[0])))

# Replace only the affected electrical assemblies. The two blocks share the original circuit proposal.
def assembly(key):
    return [o for o in scene.objects if o.name==key or o.name.startswith(key+'_')]


source = 'E2_038_SOCKET'
new = 'E2_039_SOCKET'
assert new not in points and new not in objects
plate = objects[source]
holes = sorted([o for o in assembly(source) if o != plate],key=lambda o:o.location.y)
assert len(holes)==12
for o in holes[:2]+holes[-2:]:
    objects.remove(o,do_unlink=True)
plate.dimensions.y = .30
window.view_layer.update()
points[source]['modules'] = 4
points[new] = dict(points[source],id=new)
for o in assembly(source):
    twin = o.copy()
    twin.name = o.name.replace(source,new)
    o.users_collection[0].objects.link(twin)
window.view_layer.update()
changed = {}
faces = {'N':(0,1,0),'E':(1,0,0),'W':(-1,0,0)}


def place(key,x,y,h,face,angle,purpose):
    row = points[key]
    target = Vector((x,y,3.2+h))
    delta = relocate(objects[key].location,target,angle)
    row.update(x_m=x,y_m=y,height_aff_m=h,face=face,purpose=purpose)
    changed[key] = assembly(key)
    for o in changed[key]:
        retired.add(o.name)
        o.matrix_world = delta @ o.matrix_world
        o['point_id'],o['wall_face'],o['purpose'] = key,face,purpose
        o['height_above_finished_floor_m'],o['modules'] = h,row['modules']
    window.view_layer.update()
    normal = Vector(faces[face])
    assert all((o.location-target).dot(normal) > .005 for o in changed[key] if o.name!=key)
    # Check back contact at four corners and centre against the architectural mesh itself.
    across = Vector((-normal.y,normal.x,0))
    walls = [o for o in window.view_layer.objects if o.name.startswith('R_L2_SOURCE_WALL')]
    for dx,dz in [(0,0)]+[(a,b) for a in (-1,1) for b in (-1,1)]:
        pt = target + across*(.0375*row['modules']*dx) + Vector((0,0,.037*dz))
        hits = []
        for wall in walls:
            inv = wall.matrix_world.inverted()
            hit,pos,_,_ = wall.ray_cast(inv @ (pt+normal*.05),inv.to_3x3() @ -normal)
            if hit:
                hits.append((pt-wall.matrix_world @ pos).dot(normal))
        assert any(abs(d-.0055)<.0006 for d in hits),(key,pt,hits)


place(source,9.04,.2055,.55,'N',-90,'Balcony desk 1 PC, displays and task lamp')
place(new,11.3945,4.685,.55,'W',0,'Entrance desk 2 PC, displays and task lamp')
place('E2_040_DATA',9.32,.2055,.55,'N',-90,'Balcony desk 1 Ethernet')
place('E2_041_DATA',11.3945,4.405,.55,'W',0,'Entrance desk 2 Ethernet')
place('E2_107_SOCKET',8.4655,.545,1.09,'E',-90,'Balcony desk 1 accessible side outlets')
place('E2_042_SOCKET',11.3945,3.12,1.14,'W',180,'3D printer workbench')
retired.update(k for k in nodes if k.startswith(source))
assert len(changed[source]) == len(changed[new]) == 9
world['nodes'] = [i for i in world['nodes'] if doc['nodes'][i]['name'] not in retired]

scene['interior_revision']='LIBRARY 55.0 Office with separated desks'
scene['electrical_revision']=55
window.view_layer=old_layer
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(out/master), compress=True,relative_remap=False)
window.view_layer=scene.view_layers['Upper_Design']
bpy.ops.object.select_all(action='DESELECT')
for o in shelves+[part for group in changed.values() for part in group]:
    assert o.visible_get(),o.name
    o.select_set(True)
patch=out/'office.glb'
bpy.ops.export_scene.gltf(filepath=str(patch),use_selection=True,export_format='GLB',
    export_apply=True,export_extras=True,export_cameras=False,export_lights=False)
rows=list(points.values())
api.append_patch(doc,binary,patch,2,rows,list(changed),revision=55)
for n in doc['nodes']:
    if n['name'] in {o.name for o in shelves}:
        n['extras']=dict(floor=2,level=2,revision=55,viewer_walls=False)
world['extras']['interior_revision']=55
doc['buffers'][0]['byteLength']=len(binary)
doc,binary,_=api.compact(doc,binary,expected_pivots=0)
assert len({n['name'] for n in doc['nodes']})==len(doc['nodes'])
(out/floor).write_bytes(api.write_glb(doc,binary))
write('placements',list(items.values()))
write('electrical_points',rows)
titles={'Office':'Кабінет · місце біля балкона','Office_Reverse':'Кабінет · другий стіл і 3D-принтер'}
write('gallery_views',[[k,titles.get(k,v)] for k,v in read('gallery_views')])
api.PROJECT=out
configure()
api.PURPOSE_LABELS_UK.update(E2_032_SOCKET='Під телевізором',E2_145_SOCKET='Живлення кондиціонера',
    E2_146_PANEL='Вбудований',E2_047_SWITCH='Гардеробна',E2_149_SWITCH='Бра',L2_150='Бра над дзеркалом',
    E2_098_SOCKET='Біля дзеркала',
    E2_038_SOCKET='Стіл біля балкона',E2_039_SOCKET='Стіл біля входу',
    E2_040_DATA='Стіл біля балкона',E2_041_DATA='Стіл біля входу',
    E2_107_SOCKET='Збоку · стіл біля балкона',E2_108_SOCKET='Збоку · стіл біля входу')
svg=out/'exports/Electrical_Points_Floor_2.svg'
shutil.copyfile(base/svg.name,svg)
print(api.rewrite_electrical_svg(2,rows))
print('Staged',len(doc['nodes']),'nodes and',len(rows),'points')
