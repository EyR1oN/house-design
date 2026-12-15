"""Apply the approved comfort and lighting edits once to the revision 43 master."""
import json
import math
from pathlib import Path

import bpy
from mathutils import Matrix, Vector

project = Path(__file__).resolve().parents[1]
work = project.parent / '.local-preview'
backup = work / 'pre-revision44'
bpy.ops.wm.open_mainfile(filepath=str(project / 'House_Library_Design.blend'))
scene = bpy.context.scene
assert scene['electrical_revision'] == 43
schedule = json.loads((backup / 'electrical_points.json').read_text(encoding='utf8'))
points = {p['id']: p for p in schedule}
places = {p['label']: p for p in json.loads((backup / 'placements.json').read_text(encoding='utf8'))}
patch = {1: [], 2: []}
objects = bpy.data.objects


def layer(floor):
    bpy.context.window.view_layer = scene.view_layers['Ground_Design' if floor == 1 else 'Upper_Design']
    bpy.context.view_layer.update()


def parts(key):
    return sorted((o for o in scene.objects if o.name == key or o.name.startswith(key + '_')),
                  key=lambda o: o.name)


def bounds(group):
    vs = [obj.matrix_world @ Vector(v) for obj in group for v in obj.bound_box]
    return [[min(v[i] for v in vs), max(v[i] for v in vs)] for i in range(3)]


def record(label, group, floor, room, role, source=None):
    bpy.context.view_layer.update()
    row = dict(label=label, group=room, level=floor, role=role,
               bounds=bounds(group), objects=[o.name for o in group])
    if source:
        for key in ('license', 'source_url'):
            row[key] = places[source][key]
    places[label] = row


def remove(key):
    old = parts(key)
    assert old, key
    for obj in old:
        bpy.data.objects.remove(obj, do_unlink=True)


def link(obj, collection):
    bpy.data.collections[collection].objects.link(obj)
    return obj


def stamp(obj, row):
    for k, v in dict(point_id=row['id'], electrical_point=True, device_type=row['type'],
                     level=row['level'], room=row['room'], purpose=row['purpose'],
                     modules=row['modules'], wall_face=row['face'],
                     circuit_group_proposed=row['proposed_group'],
                     height_above_finished_floor_m=row['height_aff_m']).items():
        obj[k] = v


def point(key, room, position, purpose, circuit, kind='LIGHT_POINT', face='CEILING_OR_FIXTURE'):
    floor = int(key[1])
    x, y, h = position
    row = dict(id=key, room=room, level=floor, type=kind, x_m=x, y_m=y, height_aff_m=h,
               purpose=purpose, proposed_group=circuit, face=face, modules=1,
               status='PROPOSED_NOT_AS_BUILT')
    points[key] = row
    return row


def move(key, x, y, h):
    row = points[key]
    floor = row['level']
    delta = Vector((x, y, h + (floor - 1)*3.2)) - objects[key].location
    row.update(x_m=x, y_m=y, height_aff_m=h)
    for obj in parts(key):
        obj.location += delta
        stamp(obj, row)
        patch[floor].append(obj)


def fitting(key, template, center, room, purpose, circuit, face, angle=0):
    floor = int(key[1])
    row = point(key, room, center, purpose, circuit, points[template]['type'], face)
    row['modules'] = points[template]['modules']
    dst = Vector(center) + Vector((0, 0, (floor-1)*3.2))
    transform = Matrix.Translation(dst) @ Matrix.Rotation(angle, 4, 'Z') @ Matrix.Translation(-objects[template].location)
    for obj in parts(template):
        new = link(obj.copy(), f'Electrical_L{floor}')
        new.name = key + obj.name[len(template):]
        new.matrix_world = transform @ obj.matrix_world
        stamp(new, row)
        patch[floor].append(new)


def material(name, color, metal=0):
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = (*color, 1)
    mat.metallic = metal
    mat.roughness = .43
    return mat


def box(name, center, size, mat, collection, floor, bevel=.002):
    bpy.ops.mesh.primitive_cube_add(size=1, location=center)
    obj = bpy.context.object
    obj.name = name
    obj.dimensions = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    link(obj, collection)
    obj.data.materials.append(mat)
    if bevel:
        mod = obj.modifiers.new('Edge radius', 'BEVEL')
        mod.width = bevel
        mod.segments = 3
    patch[floor].append(obj)
    return obj


def flush(key, room, x, y, width, purpose, circuit):
    floor = int(key[1])
    src = 'Ground_Flush_Kitchen' if floor == 1 else 'Upper_Bath_Flush'
    originals = parts('LIB_' + src)
    (a,b),(c,d),(e,f) = bounds(originals)
    size = width / (b-a)
    ceiling = 2.892 if floor == 1 else 5.892
    transform = Matrix.Translation((x, y, ceiling)) @ Matrix.Diagonal((size,size,min(1,size),1)) @ Matrix.Translation((-(a+b)/2,-(c+d)/2,-f))
    row = point(key, room, (x,y,round(ceiling-(floor-1)*3.2,3)), purpose, circuit)
    label = 'Flush_' + key
    new = []
    for i, obj in enumerate(originals):
        clone = link(obj.copy(), 'DESIGN_Lighting_Decor' if floor == 1 else 'DESIGN_Upper_Lighting')
        clone.name = 'LIB_' + label + '_' + str(i)
        clone.matrix_world = transform @ obj.matrix_world
        clone['viewer_fixed_light'] = True
        stamp(clone, row)
        new.append(clone)
    patch[floor].extend(new)
    record(label, new, floor, room, 'ceiling_light', src)


def export(floor):
    layer(floor)
    bpy.ops.object.select_all(action='DESELECT')
    for obj in patch[floor]:
        assert obj.visible_get(), obj.name
        obj.select_set(True)
    bpy.ops.export_scene.gltf(filepath=str(work / f'revision44_floor{floor}.glb'),
        use_selection=True, export_format='GLB', export_extras=True, export_apply=True,
        export_cameras=False, export_lights=False)
    bpy.ops.object.select_all(action='DESELECT')


layer(1)
for label in ('Entry_Bench','Entry_Ready_Plant','Entry_Ready_Books'):
    group = parts('LIB_'+label)
    for obj in group:
        obj.location.x -= .71
    patch[1].extend(group)
    bpy.context.view_layer.update()
    places[label]['bounds'] = bounds(group)
move('E1_002_SOCKET', 7.32, .20565, .66)
move('E1_106_PANEL', 7.89, .245, 1.40)
bpy.context.view_layer.update()
places['Entry_Main_Distribution_Panel']['bounds'] = bounds(parts('E1_106_PANEL'))
places['Entry_Backup_Power_Reserve']['bounds'][0] = [7.61,8.17]
remove('E1_017_SOCKET')
del points['E1_017_SOCKET']
points['E1_016_SOCKET']['purpose'] = 'Low general outlet beside the sofa and dining chair'
fitting('E1_109_SOCKET','E1_026_SOCKET',(5.4955,5.56,1.33),'Ground_WC',
        'Concealed recessed outlet behind illuminated mirror','WET_ROOM_REVIEW','E')
points['E1_109_SOCKET']['installation_detail'] = 'Allow plug recess and service access behind mirror. Verify bathroom zones.'
for label in ('Pendant_Dining1','Pendant_Dining2','Pendant_Bedroom','Pendant_Office',
              'Bedroom_Bedside_Pendant_11.2','Bedroom_Bedside_Pendant_8.82'):
    remove('LIB_' + label)
    del places[label]
for i,x in enumerate((9.10,10.10)):
    flush(f'L1_05{5+i}', 'Living', x, 7.91, .33, 'Dining ceiling light '+str(i+1), 'DINING_LIGHT')
    lamp = objects['Dining_pendant'+('.001' if i else '')]
    lamp.location.z = 2.76
    lamp.name = f'Dining_ceiling_{i+1}'
for i,y in enumerate((4.94,5.82)):
    flush(f'L1_11{i}', 'Kitchen', 9.91, y, .18, 'Worktop light '+str(i+1), 'KITCHEN_TASK')
    task = objects['Warm_downlight.005'].copy()
    task.data = task.data.copy()
    task.data.energy *= .32
    task.location = (9.91,y,2.79)
    task.name = f'Kitchen_worktop_{i+1}'
    link(task,'DESIGN_Lighting_Decor')
points['E1_004_SWITCH']['proposed_group'] = 'KITCHEN_CEILING + KITCHEN_TASK'
for key in ('E1_019_SWITCH','E1_091_SWITCH'):
    points[key].update(purpose='Living ceiling and dining ceiling pair',proposed_group='LIVING_CEILING + DINING_LIGHT')
for key,label,circuit in [('L1_051','Ground_Flush_Entry','GROUND_LIGHT'),
                          ('L1_052','Ground_Flush_Kitchen','KITCHEN_CEILING'),
                          ('L1_054','Ground_Flush_Living_Dining','LIVING_CEILING'),
                          ('L1_057','Ground_Flush_WC','GROUND_SHOWER_LIGHT'),
                          ('L1_058','Ground_Flush_Laundry','GROUND_LIGHT'),
                          ('L2_066','Upper_Bath_Flush','UPPER_LIGHT'),
                          ('L2_068','Closet_Flush','WARDROBE_LIGHT'),
                          ('L2_069','Upper_Hall_Flush','UPPER_HALL_LIGHT')]:
    (x0,x1),(y0,y1),(_,z) = places[label]['bounds']
    points[key].update(x_m=round((x0+x1)/2,4),y_m=round((y0+y1)/2,4),
                       height_aff_m=round(z-3.2*(int(key[1])-1),4),proposed_group=circuit)
for key in ('L2_064','L2_065'):
    del points[key]  # Portable desk lamps use the office sockets.

# A continuous wall rail follows the long side of both turns and the straight flight.
oak = material('R44 Natural oak',(.41,.235,.115))
metal = material('R44 Satin bronze',(.16,.10,.065),.55)
rail_path = [(6.35,11.755,1.11),(5.68,11.755,1.30),(5.565,11.64,1.34),
             (5.565,10.83,1.61),(5.565,8.38,3.74),(5.565,7.62,3.95),
             (5.675,7.515,3.99),(6.38,7.515,4.10)]
rail_parts = []


def tube(name, coords, radius, mat):
    curve = bpy.data.curves.new(name,'CURVE')
    curve.dimensions = '3D'
    curve.bevel_depth = radius
    curve.bevel_resolution = 4
    curve.use_fill_caps = True
    spline = curve.splines.new('POLY')
    spline.points.add(len(coords)-1)
    for p, co in zip(spline.points,coords):
        p.co = (*co,1)
    curve.materials.append(mat)
    obj = link(objects.new(name,curve),'R_STAIRS')
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.convert(target='MESH')
    obj['viewer_fixed_finish'] = True
    rail_parts.append(obj)


tube('R_STAIR_Oak_grip',rail_path,.022,oak)
for i, (a,b) in enumerate(zip(rail_path,rail_path[1:])):
    if i in (1,5):
        continue
    for j,fraction in enumerate((.08,.4,.7,.95) if i==3 else (.22,.8)):
        p = Vector(a).lerp(Vector(b),fraction)
        base = p - Vector((0,0,.075))
        normal = Vector((0,1,0)) if i==0 else Vector((0,-1,0)) if i==6 else Vector((-1,0,0))
        tube(f'R_STAIR_Rail_bracket_{i}_{j}',[base + normal*.075,base,p],.009,metal)
patch[1].extend(rail_parts)
record('Stair_Oak_Rail',rail_parts,1,'Stairs','wall_rail')
export(1)
# The viewer also displays the stair flight in the upper-floor overview.
layer(2)
patch[2].extend(rail_parts)
move('E2_038_SOCKET',11.3945,3.87,.55)
remove('E2_036_SOCKET')
fitting('E2_036_SOCKET','E2_107_SOCKET',(8.11,8.5255,.30),'Bedroom',
        'General use beside bedroom entrance','BEDROOM_GENERAL','N')
remove('E2_037_SWITCH')
fitting('E2_037_SWITCH','E1_024_SWITCH',(8.4655,4.08,1.05),'Office',
        'Office ceiling light','OFFICE_CEILING','E')
fitting('E2_112_SWITCH','E1_024_SWITCH',(7.165,4.3055,1.05),'Upper_Hall',
        'Two-way hall control by child room and office','UPPER_HALL_LIGHT','N',math.pi/2)
points['E2_050_SWITCH']['purpose']='Stair two-way control and two-way hall control'
points['E2_047_SWITCH'].update(purpose='Ceiling and shelf lighting',proposed_group='WARDROBE_LIGHT')
points['E2_083_SWITCH']['proposed_group']='CHILD_CEILING'
flush('L2_113','Child_Room',6.94,2.12,.43,'Child room ceiling light','CHILD_CEILING')
child_light = objects['Upper_hall_ceiling'].copy()
child_light.data = child_light.data.copy()
child_light.location = (6.94,2.12,5.74)
child_light.name = 'Child_ceiling'
link(child_light,'DESIGN_Child_Room')
flush('L2_060','Bedroom',9.72,9.62,.48,'Bedroom ceiling light','BEDROOM_CEILING')
flush('L2_063','Office',9.75,3.10,.43,'Office ceiling light','OFFICE_CEILING')
for i,(side,y) in enumerate([('LEFT',11.32),('RIGHT',8.78)]):
    key = f'L2_06{i+1}'
    row = point(key,'Bedroom',(11.40,y,1.30),'Bedside wall light '+side.lower(),'BEDROOM_READING_'+side,face='W')
    transform = Matrix.Translation((11.40,y,4.50)) @ Matrix.Rotation(math.pi,4,'Z') @ Matrix.Translation((-5.49,-2.54,-4.44))
    group = []
    for source in parts('L2_095'):
        obj = link(source.copy(),'DESIGN_Bedroom')
        obj.matrix_world = transform @ source.matrix_world
        obj.name = key + source.name[len('L2_095'):]
        stamp(obj,row)
        obj['viewer_fixed_light'] = True
        group.append(obj)
    patch[2].extend(group)
    record('Bedroom_Reading_'+side,group,2,'Bedroom','sconce','Child_Reading_Sconce')
    points[f'E2_03{i}_SWITCH']['purpose'] = side.title()+' wall light and shared bedroom ceiling control'
    lamp = objects['Bedside_pendant'+('.001' if i else '')]
    lamp.location = (11.20,y,4.48)
    lamp.name = 'Reading_wall_'+side

# Recess the library cabinet bodies to retain the original aisle width.
cream = material('R44 Warm linen',(.68,.62,.53))
trim = material('R44 Champagne profile',(.32,.258,.18),.63)
front = []
for label in ('Bedroom_Wardrobe_9.205','Bedroom_Wardrobe_10.655'):
    group = parts('LIB_'+label)
    for obj in group:
        obj.matrix_world = Matrix.Translation((0,7.51,0)) @ Matrix.Diagonal((1,.88,1,1)) @ Matrix.Translation((0,-7.51,0)) @ obj.matrix_world
    bpy.context.view_layer.update()
    places[label]['bounds'] = bounds(group)
    patch[2].extend(group)
for i in range(4):
    x = 8.85 + i*.72
    y = 8.041 if i in (0,3) else 8.071
    front.append(box(f'Wardrobe_Slider_{i}',(x,y,4.54),(.737,.024,2.596),cream,'DESIGN_Bedroom',2,.003))
    for j,offset in enumerate((-.359,.359)):
        front.append(box(f'Slider_Profile_{i}_{j}',(x+offset,y+.013,4.54),(.014,.006,2.596),trim,'DESIGN_Bedroom',2))
    front.append(box(f'Slider_Pull_{i}',(x+(.323 if i in (0,2) else -.323),y+.014,4.26),
                     (.016,.005,.39),metal,'DESIGN_Bedroom',2))
for i,z in enumerate((3.22,5.854)):
    front.append(box(f'Slider_Track_{i}',(9.93,8.054,z),(2.90,.069,.025),trim,'DESIGN_Bedroom',2))
record('Bedroom_Sliding_Facades',front,2,'Bedroom','sliding_fronts')

diffuser = objects['R3_LED_Living_East'].data.materials[0]
strips = []
for i,y in enumerate((4.90,5.215,6.115,6.44)):
    strips.append(box(f'R3_LED_Closet_West_{i}',(6.043,y,4.80),(.009,.014,1.94),diffuser,'DESIGN_Wardrobe',2))
for i,y in enumerate((4.873,6.457)):
    for j,x in enumerate((6.06,6.89)):
        strips.append(box(f'R3_LED_Closet_End_{i}_{j}',(x,y,4.80),(.014,.009,1.94),diffuser,'DESIGN_Wardrobe',2))
for obj in strips:
    obj['viewer_fixed_light'] = True
    obj['circuit_group_proposed'] = 'WARDROBE_LIGHT'
record('Closet_LED',strips,2,'Wardrobe','shelf_lighting')
point('L2_114','Wardrobe',(6.045,5.665,2.59),'Shelf LED supply with ceiling light','WARDROBE_LIGHT')

# Adapt a CC0 Kenney Furniture Kit enclosure for the two tower footprints.
# Use the source speaker.glb from Models/GLTF format in the kit.
bpy.ops.object.select_all(action='DESELECT')
bpy.ops.import_scene.gltf(filepath=str(project/'assets/kenney_furniture_speaker.glb'))
shell = next(o for o in bpy.context.selected_objects if o.type=='MESH')
graphite = material('R44 Graphite case',(.042,.048,.054),.34)
screen = material('R44 Mesh',(.012,.014,.016),.15)
shell.data.materials.clear()
shell.data.materials.append(graphite)
shell.rotation_euler = (0,0,math.pi/2)
bpy.context.view_layer.update()
shell.dimensions = (.437,.204,.436)
bpy.context.view_layer.update()
center = Vector([(a+b)/2 for a,b in bounds([shell])])
for i,y in enumerate((2.82,4.92),1):
    obj = link(shell.copy(),'DESIGN_Office')
    obj.name = f'PC_{i}_Enclosure'
    obj.location += Vector((11.034,y,3.436))-center
    patch[2].append(obj)
    pc = [obj]
    def detail(name,xyz,dims,mat):
        pc.append(box(f'PC_{i}_'+name,xyz,dims,mat,'DESIGN_Office',2,.001))
    detail('Front',(10.81,y,3.444),(.014,.204,.422),graphite)
    detail('Vent',(10.802,y,3.422),(.003,.18,.35),screen)
    for j in range(19):
        detail(f'Fin_{j}',(10.799,y-.081+j*.009,3.422),(.004,.004,.345),graphite)
    detail('Power',(10.801,y-.066,3.624),(.005,.017,.017),trim)
    for j in range(2):
        detail(f'USB_{j}',(10.801,y+.041+.024*j,3.624),(.005,.014,.006),screen)
        detail(f'Foot_{j}',(10.86+.335*j,y,3.21),(.043,.181,.02),screen)
    label = f'Office_PC_{i}'
    record(label,pc,2,'Office','desktop_tower')
    places[label].update(source_url='https://kenney.nl/assets/furniture-kit',license='CC0',
                         note='Adapted enclosure for clearance planning. Approx. 45 x 20 x 46 cm.')
bpy.data.objects.remove(shell,do_unlink=True)
for key,row in points.items():
    if key in objects:
        stamp(objects[key], row)
export(2)
scene['electrical_revision'] = 44
scene['interior_revision'] = 'LIBRARY 44.0 fixed lighting and home layout'
bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_as_mainfile(filepath=str(project/'House_Library_Design.blend'),compress=True)
for name,data in [('placements',places),('electrical_points',points)]:
    (project/'data'/f'{name}.json').write_text(json.dumps(list(data.values()),ensure_ascii=False,indent=2)+'\n',encoding='utf8')
