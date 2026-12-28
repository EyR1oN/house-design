"""Blender 4.5. Build the r83 cabinet and concept lot from the r81 backup."""
import bpy
import json
import math
from pathlib import Path

tmp = Path(__file__).resolve().parents[1] / '.local-preview'
assert Path(bpy.data.filepath).resolve() == (tmp/'before82/House_Library_Design.blend').resolve()
scene = bpy.context.scene
assert scene['room_fittings_revision'] == 81
objects = bpy.data.objects
removed = [o.name for o in scene.objects if o.name.startswith(
    ('LIB_F69_Drain', 'LIB_F69_Bowls', 'LIB_F69_CoffeeCase'))]
assert len(removed) == 10, removed
for name in removed:
    objects.remove(objects[name], do_unlink=True)

fittings = bpy.data.collections.new('F · 7.3 · Kitchen')
yard = bpy.data.collections.new('8 · Plot study · 200 m²')
for collection in (fittings, yard):
    scene.collection.children.link(collection)
patch, slots, rows = [], {}, []
vertices, faces, materials = [], [], []


def face(points, mat):
    i = len(vertices)
    vertices.extend(tuple(v/1000 for v in p) for p in points)
    faces.append(list(range(i, len(vertices))))
    materials.append(mat)


def block(x, X, y, Y, h, H, mat):
    assert x<X and y<Y and h<H
    pts = [(u,v,w) for w in (h,H) for v in (y,Y) for u in (x,X)]
    for ids in [(0,2,3,1),(4,5,7,6),(0,1,5,4),(3,2,6,7),(0,4,6,2),(1,3,7,5)]:
        face([pts[i] for i in ids], mat)


def finish(name, title, motion=None, **props):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices, [], faces)
    keys = list(dict.fromkeys(materials))
    slots[name] = keys
    for key in keys:
        mesh.materials.append(bpy.data.materials[key])
    uv = mesh.uv_layers.new(name='UVMap')
    for p, mat in zip(mesh.polygons, materials, strict=True):
        p.material_index = keys.index(mat)
        a,b = [(1,2),(0,2),(0,1)][max(range(3), key=lambda j:abs(p.normal[j]))]
        for k in p.loop_indices:
            v = mesh.vertices[mesh.loops[k].vertex_index].co
            uv.data[k].uv = (v[a],v[b])
    o = objects.new(name, mesh)
    site = name.startswith('LIB_Yard_')
    (yard if site else fittings).objects.link(o)
    o['level'] = o['floor'] = 1
    o['revision'] = 83
    o['design_status'] = 'PROPOSED_SITE' if site else 'PROPOSED_INTERIOR'
    o['label_uk'] = title
    for k,v in props.items():
        o[k] = v
    bounds = [[round(min(a),5), round(max(a),5)] for a in zip(*vertices)]
    if not site:
        row = dict(label=name[4:], name=title, bounds=bounds)
        if motion:
            o['cabinet_motion'] = motion
            o['cabinet_group'] = 'LIB_F69_Drainer'
            row.update(motion=motion, group='Drainer')
        if props:
            row.update(props)
        rows.append(row)
    patch.append(o)
    vertices.clear()
    faces.clear()
    materials.clear()


oak, case, trim, dark, steel, milk, moss = (
    'F69_'+k for k in ('oak','case','bronze','dark','steel','milk','moss'))
cx, cy = 9860, 4490
# L base without a shelf, divider or centre stile across the sweep.
block(9341,9359,3937,4543,94,870,case)
block(9359,10366,3937,3955,94,870,case)
block(10366,10382,3937,5050,94,870,case)
block(9774,10366,5032,5050,94,870,case)
for h in (94,852):
    block(9359,10366,3955,4543,h,h+18,case)
    block(9774,10366,4543,5032,h,h+18,case)
block(9341,10363,3940,4507,1,94,dark)
block(9818,10363,4507,5049,1,94,dark)


def lathe(x, y, h, profile, mat, n=24, axis='z', sector=False):
    # A 270° sweep leaves the north-west quadrant free for both panels.
    def point(r,z,a):
        u,v = r*math.cos(a), r*math.sin(a)
        return (x+z,y+u,h+v) if axis=='x' else (x+v,y+z,h+u) if axis=='y' else (x+u,y+v,h+z)
    prev = None
    for i in range(n+1):
        a = math.pi*(1+1.5*i/n) if sector else 2*math.pi*i/n
        cur = [point(r,z,a) for r,z in profile]
        if prev:
            for j in range(1,len(cur)):
                quad = list(dict.fromkeys((prev[j-1],cur[j-1],cur[j],prev[j])))
                if len(quad)>2:
                    face(quad,mat)
        prev = cur


lathe(cx,cy,112,[(44,0),(44,9),(22,15),(18,15),(18,725),(44,731),(44,740)],steel)
block(9341,9363,4546,4567,97,866,oak)
# Narrow fixed fillers mask the floor and cap of the case. The moving
# L-shaped front must clear both of these, including the recessed top grip.
block(9750,9771,5008,5048,97,866,oak)
for z,Z,mat in [(97,114,oak),(850,866,trim)]:
    block(9367,9746,4546,4567,z,Z,mat)
    block(9750,9771,4546,5004,z,Z,mat)
finish('LIB_F69_DrainCase','Корпус кутової сушки', carousel_case=True)

# Push the entire return into the cut-out before rotation. In the stowed
# pose the complete profile fits inside the clear 497 mm turning radius.
dx,dy = 42,-34
for h,H,depth,mat in [(118,824,21,oak),(824,830,16,oak),(830,846,5,trim)]:
    block(9367,9771-depth,4546,4546+depth,h,H,mat)
    block(9771-depth,9771,4546,5004,h,H,mat)
# Slotted brackets on the two levels bridge the gap to the carrier.
for z in (168,483):
    block(9625,9645,4500,4546,z,z+12,steel)
    block(9771,9847,4680,4700,z,z+12,steel)
finish('LIB_F69_Drainer','Кутова сушка',
       [cx/1000,cy/1000,0.,0.,1.,0.,math.pi/2], carousel_inset=[dx/1000,dy/1000])

for h in (152,467):
    block(9619,9693,4485,4504,h+12,h+32,steel)
    block(9843,9863,4640,4706,h+12,h+32,steel)
    # Stamped drip pan with rolled lip, low guard rail and braced radial edges.
    lathe(cx,cy,h,[(27,-15),(404,-15),(467,-7),(469,12),(463,12),(460,0),(27,0),(27,-15)],steel,60,sector=True)
    lathe(cx,cy,h,[(461,54),(469,54),(469,61),(461,61),(461,54)],trim,60,sector=True)
    lathe(cx,cy,h,[(19,-26),(32,-26),(32,23),(19,23)],steel)
    for i in range(10):
        a = math.pi*(1+i/6)
        x,y = cx+464*math.cos(a), cy+464*math.sin(a)
        lathe(x,y,h,[(3,7),(3,55)],steel,8)
    for z,H in [(0,14),(54,61)]:
        block(cx-465,cx-32,cy-6,cy,h+z,h+H,steel)
        block(cx,cx+6,cy+32,cy+465,h+z,h+H,steel)

# Two radial banks of upright plates in individual slots above the pan.
for bank in (0,1):
    def rack(a,b,c,d,h,H):
        if bank:
            block(cx+c,cx+d,cy+a,cy+b,h,H,steel)
        else:
            block(cx-b,cx-a,cy-d,cy-c,h,H,steel)
    for u in (122,228):
        rack(49,341,u-4,u+4,469,480)
        for i in range(10):
            rack(50+i*32,54+i*32,u-2,u+2,480,551)
    for i in range(9):
        d = 60+i*32
        x,y = (175,d) if bank else (-d, -175)
        lathe(cx+x,cy+y,591,[(0,0),(76,0),(121,16),(121,21),(75,6),(0,6)],
              milk if not bank else "F70_sage",24,'y' if bank else 'x')

for x,y,r,n,h,mat in [(195,-195,131,4,467,milk),(-196,-194,144,5,152,"F70_sage"),
                      (191,194,143,4,152,milk),(166,-157,126,4,152,case)]:
    for i in range(n):
        lathe(cx+x,cy+y,h+i*27,[(0,0),(.53*r,0),(.81*r,33),(r,79),(r-7,79),(.77*r,39),(.5*r,8),(0,8)],mat)
for x,y in [(85,-363),(365,-81)]:
    lathe(cx+x,cy+y,467,[(0,0),(42,0),(47,110),(40,110),(35,9),(0,9)],case)
finish('LIB_F69_Carousel','Карусель для посуду', carousel_pivot=[cx/1000,cy/1000])

# 10 x 20 m including the building. Finish surfaces cover the original approach
# tiles, but the structural porch, landings and stair treads stay intact.
opening = next(r for r in json.loads((tmp/'before82/data/openings_schedule.json').read_bytes())
               if r['section']=='R' and r['id']=='L1_KITCHEN_WINDOW')
split = round(opening['b']*1000)
left, right, front, back = 5300,15300,-3800,16200
assert (right-left)*(back-front) == 200_000_000
scene['proposed_plot_mm'] = [left,right,front,back]
scene['paving_end_mm'] = split


def ground(x,X,y,Y,mat):
    face([(x,y,-475),(X,y,-475),(X,Y,-475),(x,Y,-475)],mat)


stone = objects['R30_Entry_Approach_Pavers'].data.materials[0].name
ground(left,right,front,-337,stone)
ground(8720,right,-337,-180,stone)
ground(10400,10780,181,200,stone)
ground(10780,right,-180,2220,stone)
ground(10937,right,2220,split,stone)
finish('LIB_Yard_Walk','Бруківка до краю вікна кухні',viewer_exterior_navigation='surface',
       viewer_fixed_finish=True, proposal=True)
ground(10937,right,split,12260,moss)
ground(left,6558,12367,13560,moss)
ground(9258,right,12260,13560,moss)
ground(left,right,13560,back,moss)
finish('LIB_Yard_Lawn','Газон за бічним вікном',viewer_exterior_navigation='surface',
       viewer_fixed_finish=True, proposal=True)

bpy.context.view_layer.update()
bpy.ops.object.select_all(action='DESELECT')
for ob in patch:
    ob.select_set(True)
bpy.ops.export_scene.gltf(filepath=str(tmp/'fittings83.glb'), use_selection=True, export_extras=True,
                          export_format='GLB', export_materials='PLACEHOLDER', export_texcoords=True)
bpy.ops.object.select_all(action='DESELECT')
(tmp/'fittings83.json').write_text(json.dumps(dict(removed=removed, rows=rows, slots=slots)))
scene['room_fittings_revision'] = 83
bpy.ops.wm.save_as_mainfile(filepath=str(tmp/'master83.blend'), relative_remap=False, compress=True)
