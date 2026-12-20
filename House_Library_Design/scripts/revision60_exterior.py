"""Rebuild only the entrance, terrace and rear balcony from the R59 snapshot.

Run in Blender on .local-preview/pre-revision60 (master, floor GLBs and JSON).
The Y axis points to the garden. All dimensions in metres. See sheets 2–4, 6–9.
"""
import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Matrix, Vector

root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(root / 'automation'))
from update_revision30_exterior import append_exterior
from update_revision31_electrical import compact, read_glb, write_glb

base = root / '.local-preview/pre-revision60'
out = root / '.local-preview/stage60'
out.mkdir(exist_ok=True)
master = 'House_Library_Design.blend'
bpy.ops.wm.open_mainfile(filepath=str(base/master))
scene = bpy.context.scene
assert scene['interior_revision'].startswith('LIBRARY 59.')
window = bpy.context.window
previous = window.view_layer
window.view_layer = scene.view_layers['Ground_Design']
window.view_layer.update()
objects = bpy.data.objects
entry = bpy.data.collections['R30_ENTRY_EXTERIOR']
upper = bpy.data.collections['R30_BALCONIES']
door_name = 'LIB_Door_L1_ENTRY_DOOR'
door = bpy.data.collections[door_name]
patches = {1: [], 2: []}


def load(key):
    return json.loads((base/(key+'.json')).read_bytes())


def save(key, data):
    (out/(key+'.json')).write_bytes((json.dumps(data, ensure_ascii=False, indent=2)+'\n').encode())


def metal(name, colour, metallic=.55, rough=.38):
    material = bpy.data.materials.new(name)
    material.diffuse_color = (*colour, 1)
    material.use_nodes = True
    shader = material.node_tree.nodes.get('Principled BSDF')
    shader.inputs['Base Color'].default_value = material.diffuse_color
    shader.inputs['Roughness'].default_value = rough
    shader.inputs['Metallic'].default_value = metallic
    return material


paver = bpy.data.materials['Exterior • flamed greige paving']
grout = bpy.data.materials['Exterior • paving joints']
base_stone = bpy.data.materials['Exterior • charcoal plinth']
rail = bpy.data.materials['Exterior • graphite railing and flashing']
brown = metal('Entry | coated steel umber', (.105,.054,.032), .38, .44)
trim = metal('Entry | espresso edge', (.043,.024,.016))
steel = metal('Entry | satin nickel', (.49,.46,.4), .78, .29)
shadow = metal('Entry | seals', (.012,.012,.011), .02, .67)


def register(obj, nav):
    obj['viewer_fixed_finish'] = True
    obj['viewer_exterior_navigation'] = nav
    patches[2 if obj.users_collection[0] == upper else 1].append(obj)
    return obj


# Batch repeated non-colliding parts such as balusters into one mesh per finish.
class Parts:
    def __init__(self):
        self.verts = []
        self.faces = []

    def block(self, x0,x1,y0,y1,z0,z1, slope=0):
        assert x1>x0 and y1>y0 and z1>z0
        start = len(self.verts)
        for z in (z0,z1):
            self.verts.extend([(x0,y0,z),(x1,y0,z+slope),(x1,y1,z+slope),(x0,y1,z)])
        for face in ((3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)):
            self.faces.append(tuple(start+i for i in face))
        return self

    def make(self, col, name, mat, nav='ignore', bevel=0):
        data = bpy.data.meshes.new(name)
        data.from_pydata(self.verts, [], self.faces)
        data.update()
        obj = bpy.data.objects.new(name, data)
        col.objects.link(obj)
        data.materials.append(mat)
        if bevel:
            edge = obj.modifiers.new('Edge radius','BEVEL')
            edge.width, edge.segments, edge.harden_normals = bevel, 2, True
        return register(obj, nav)


def solid(name, mat, coords, nav='surface', col=entry, bevel=0):
    return Parts().block(*coords).make(col,name,mat,nav,bevel)


def paving(name, x0,x1,y0,y1, z, nx,ny):
    tiles = Parts()
    dx,dy = (x1-x0)/nx,(y1-y0)/ny
    for i in range(nx):
        for j in range(ny):
            x,y = x0+i*dx,y0+j*dy
            tiles.block(x+.002,x+dx-.002,y+.002,y+dy-.002,z-.009,z)
    tiles.make(entry,name,paver,bevel=.001)


def remove(obj):
    objects.remove(obj,do_unlink=True)


# The early master still includes a floating slab and a single row of bars.
# They were never part of the web export.
for obj in list(bpy.data.collections['R_BALCONIES_PORCH_TERRACE'].objects):
    if obj.name.startswith(('R_REAR_TERRACE','R_REAR_ENTRY_STEP_')) or obj.name == 'R_ENTRY_COLUMN_BASE':
        remove(obj)
    elif obj.name in ('R_PLINTH_REAR','R_PLINTH_ENTRY_RETURN'):
        # The old exterior-only bases used to protrude above the new sills.
        for v in obj.data.vertices:
            if v.co.z > -.04:
                v.co.z = -.04
        obj.data.update()

replace_entry = ('R30_Porch_Concrete', 'R30_Porch_Pavers', 'R30_Porch_Front_Tread_',
                 'R30_Porch_Side_Tread_', 'R30_Entry_Threshold')
for obj in list(entry.objects):
    if obj.name.startswith(replace_entry):
        remove(obj)

# Two 300 mm treads on each side. Return the upper tread around the
# 380 mm column without crossing its footprint or duplicating the corner.
solid('R30_Entry_Threshold',paver,(8.34,8.72,.92,1.92,-.08,-.012))
solid('R30_Porch_Concrete',grout,(8.72,10.18,.42,2.22,-.48,-.032))
paving('R30_Porch_Pavers',8.72,10.18,.42,2.22,-.030,4,6)
solid('R30_Porch_Front_Tread_1',base_stone,(8.72,10.4,-.18,.12,-.48,-.33))
solid('R30_Porch_Front_Tread_2',base_stone,(8.72,10.18,.12,.42,-.48,-.18))
solid('R30_Porch_Side_Tread_1',base_stone,(10.48,10.78,.2,2.22,-.48,-.33))
solid('R30_Porch_Side_Tread_2',base_stone,(10.18,10.48,.2,2.22,-.48,-.18))
solid('R30_Porch_Return',base_stone,(10.18,10.4,.12,.2,-.48,-.18))
# Close the exposed plinth under the insulated entrance returns.
Parts().block(8.72,8.877,-.18,.92,-.48,0).block(8.72,8.877,1.92,2.22,-.48,0).block(
    8.877,10.78,2.063,2.22,-.48,0).make(entry,'R30_Porch_Skirting',base_stone)

# Sheet 2, terrace 7. The two treads are part of the 2.70 m outline.
# The section controls the finish (-.020), rail (+.980) and grade (-.480).
# At the garden side leave a short walkable approach, like the front path.
tx, edge, outer = 6.56,8.66,9.26
start, back = 12.21,13.56
solid('R30_Terrace_Threshold',paver,(6.89,7.69,11.83,start,-.08,-.009))
solid('R30_Terrace_Deck',grout,(tx,edge,start,back,-.48,-.022))
paving('R30_Terrace_Tiles',tx,edge,start,back,-.02,6,4)
rise = .46/3
for i in range(2):
    x = edge+.3*i
    solid(f'R30_Terrace_Tread_{i+1}',base_stone,(x,x+.3,start,back,-.48,-.02-(i+1)*rise))
solid('R30_Terrace_Approach',grout,(outer,10.79,start,back,-.56,-.482))
paving('R30_Terrace_Approach_Tile',outer,10.79,start,back,-.48,4,4)
Parts().block(5.3,6.89,start,12.367,-.48,-.001).block(9.09,10.78,start,12.367,-.48,-.001).make(
    entry,'R30_Terrace_Plinth',base_stone)

# Railings use their real top runs as collision boundaries. Keep the side
# stairs clear and follow their pitch down the outer edge.
bars = Parts()
def rail_run(label,x0,y0,x1,y1,sections):
    dx,dy = x1-x0,y1-y0
    w,h = (.026,0) if not dx else (0,.026)
    solid('R30_Terrace_Rail_'+label,rail,(x0-w,x1+w,y0-h,y1+h,.934,.98),'railing',bevel=.004)
    bars.block(x0-w*.64,x1+w*.64,y0-h*.64,y1+h*.64,.056,.081)
    for i in range(sections+1):
        if label=='Front' and not i:
            continue
        x,y = x0+dx*i/sections, y0+dy*i/sections
        post = i in (0,sections) or i%10==0
        radius = .021 if post else .010
        bars.block(x-radius,x+radius,y-radius,y+radius,-.02 if post else .081,.934)


rail_run('Side',tx+.032,12.368,tx+.032,back-.032,12)
rail_run('Front',tx+.032,back-.032,edge-.032,back-.032,20)
x0,x1 = edge-.032,outer-.032
y = back-.032
fall = -2*rise
Parts().block(x0,x1,y-.026,y+.026,.934,.98,fall).make(
    entry,'R30_Terrace_Rail_Steps',rail,'railing',.003)
for i in range(1,7):
    x = x0+i*.1
    radius = .021 if i==6 else .01
    bars.block(x-radius,x+radius,y-radius,y+radius,-.02-(1 if i<=3 else 2)*rise,.934+fall*i/6)
bars.make(entry,'R30_Terrace_Balusters',rail,bevel=.001)

# Sheet 3: the 3.20 x 1.00 m slab begins 500 mm before the door.
# The threshold remains centred on the existing 800 mm door.
for obj in upper.objects:
    if obj.name.startswith('R30_Rear_') and not obj.name.endswith('_Threshold'):
        obj.location += Vector((-.21,.05,0))
        obj['source_page'] = 3
        patches[2].append(obj)

solid('R30_Rear_Reveal',paver,(8.69,10.09,12.21,12.26,3.145,3.181),'ignore',upper)

# The entry leaf opens 90 degrees onto the porch with hinges at the
# laundry end of the opening. Reuse the library handle, latch and hinges.
# The light panelled interior leaf and its interior trim do not belong here.
hinge = Vector((8.735,1.865,0))
pose = Matrix.Translation(hinge) @ Matrix.Rotation(math.pi,4,'Z') @ Matrix.Translation((-8.542,-.975,0))
for obj in list(door.objects):
    if any(p in obj.name for p in ('Door Frame_PREPARED','Door.001_PREPARED','Cube_PREPARED')):
        remove(obj)
    else:
        obj.matrix_world = pose @ obj.matrix_world
        if 'Hinge' not in obj.name:
            obj.location.x -= .012
        obj.data.materials.clear()
        obj.data.materials.append(steel)
        for poly in obj.data.polygons:
            poly.material_index = 0
        register(obj,'ignore')


def door_part(tag,mat,coords,bevel=.001,nav='ignore'):
    return solid(door_name+'_'+tag,mat,coords,nav,door,bevel)


frame = Parts()
for a,b in ((.92,.967),(1.865,1.92)):
    frame.block(8.605,8.723,a,b,-.012,2.052)
frame.block(8.605,8.723,.92,1.92,2.052,2.1)
frame.make(door,door_name+'_SteelFrame',trim,bevel=.002)
door_part('Saddle',steel,(8.59,8.741,.967,1.865,-.012,.004))
door_part('SteelLeaf',brown,(8.734,9.653,1.8655,1.9075,.006,2.049),.003,'leaf')
# Inset finish lines, kick plates and lock escutcheons on both faces.
for idx,face in enumerate((1.8655,1.9075)):
    side = 2*idx-1
    a,b = sorted((face,face+side*.0015))
    lines = Parts()
    for z in (.31,.58,.85,1.29,1.56,1.83):
        lines.block(8.747,9.640,a,b,z,z+.005)
    lines.make(door,door_name+f'_Lines{idx}',trim)
    door_part('Kick'+str(idx),trim,(8.743,9.644,a,b,.018,.096),.0006)
    a,b = sorted((face,face+side*.006))
    door_part('Lock'+str(idx),steel,(9.582,9.622,a,b,.893,.943))
    a,b = sorted((face+side*.006,face+side*.007))
    door_part('Key'+str(idx),shadow,(9.599,9.605,a,b,.907,.929),.0003)
window.view_layer.update()
placements = load('placements')
item, = (p for p in placements if p['label']=='Door_L1_ENTRY_DOOR')
points = list(zip(*(obj.matrix_world@Vector(v) for obj in door.objects for v in obj.bound_box)))
item.update(bounds=[[min(axis),max(axis)] for axis in points],
            objects=sorted(obj.name for obj in door.objects),
            finish='Dark brown coated steel', swing='OUTWARD_TO_PORCH',
            hinge_xyz_m=list(hinge), library_parts='Handle, hinges and latch',
            source_pages=[2,6,7])
save('placements',placements)
openings = load('openings_schedule')
row, = (r for r in openings if r['id']=='L1_ENTRY_DOOR' and r['section']=='R')
row.update(hinge_side='Y_MAX', swing='OUTWARD_TO_PORCH', finish='Dark brown metal',
           inferred='Frame sections, hardware and face detailing. Swing per sheet 2, finish per sheet 6.')
save('openings_schedule',openings)
views = load('gallery_views')
views.append(['Exterior_Terrace','Тераса · вихід із вітальні у двір'])
save('gallery_views',views)
scene['interior_revision'] = 'LIBRARY 60.0 | Entrance, rear terrace and bedroom balcony'
scene['right_exterior_pdf_revision'] = 60
# Include the full approach and the outside edges of the railings in the gallery.
for camera_name, centre, width in (('DESIGN_CAMERA_PLAN',6.23,18.55),
                                   ('INTERIOR4_UPPER_PLAN',6.46,17.4)):
    cam = objects[camera_name]
    assert cam.data.type == 'ORTHO'
    cam.location.y = centre
    cam.data.ortho_scale = width
window.view_layer = previous
bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_as_mainfile(filepath=str(out/master),compress=True,relative_remap=False)


def assemble(level,layer):
    # Only retire the old flat web meshes being replaced. Keep the other
    # floor geometry, lighting markers and dining poses exactly as authored.
    window.view_layer = scene.view_layers[layer]
    window.view_layer.update()
    bpy.ops.object.select_all(action='DESELECT')
    for obj in patches[level]:
        assert obj.name in window.view_layer.objects, obj.name
        obj.select_set(True)
    glb = out/f'exterior{level}.glb'
    bpy.ops.export_scene.gltf(filepath=str(glb),export_format='GLB',use_selection=True,
        export_extras=True,export_apply=True,export_lights=False,export_cameras=False,
        export_animations=False)
    patch,payload = read_glb(glb.read_bytes())
    names = {n['name'] for n in patch['nodes']}
    assert names == {o.name for o in patches[level]}
    filename = f'House_Floor_{level}.glb'
    doc,data = read_glb((base/filename).read_bytes())
    world = doc['scenes'][doc.get('scene',0)]
    retired = {n['name'] for n in doc['nodes'] if n['name'] in names}
    if level == 1:
        retired.add(door_name)
        assert len(retired)==8, retired
    else:
        assert len(retired)>50 and 'R30_Rear_Balcony_Threshold' not in retired
    world['nodes'] = [i for i in world['nodes'] if doc['nodes'][i]['name'] not in retired]
    world['extras']['interior_revision'] = 60
    doc,buf,_ = compact(doc,bytearray(data),expected_pivots=0)
    binary = bytearray(buf)
    append_exterior(doc,binary,patch,payload,level)
    assert len({n['name'] for n in doc['nodes']}) == len(doc['nodes'])
    (out/filename).write_bytes(write_glb(doc,binary))
    print('Floor',level,'replaced',len(retired),'inserted',len(names))


assemble(1,'Ground_Design')
assemble(2,'Upper_Design')
