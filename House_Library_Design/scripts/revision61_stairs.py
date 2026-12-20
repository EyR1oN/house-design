"""One-time R60 -> R61 stair migration. Run with Blender on the R60 snapshot.

Inputs in .local-preview/pre-revision61: master, both floor GLBs and placements.json.
Plans 2/3 define the turns. Section 1-1 defines levels, going and sloping soffit.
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

base = root / '.local-preview/pre-revision61'
out = root / '.local-preview/stage61'
out.mkdir(exist_ok=True)
master = 'House_Library_Design.blend'
bpy.ops.wm.open_mainfile(filepath=str(base/master))
scene = bpy.context.scene
assert scene['interior_revision'].startswith('LIBRARY 60.')
window = bpy.context.window
previous = window.view_layer
window.view_layer = scene.view_layers['Ground_Design']
window.view_layer.update()
objects = bpy.data.objects
stairs = bpy.data.collections['R_STAIRS']
wood = objects['R_STAIR_STRAIGHT_05'].data.materials[0]
oak = objects['R_STAIR_Oak_grip'].data.materials[0]
bronze = objects['R_STAIR_Rail_bracket_0_0'].data.materials[0]
for obj in list(stairs.objects):
    if obj.name.startswith('R_STAIR_'):
        objects.remove(obj, do_unlink=True)

# Each walking surface runs from an inner/outer edge pair to the next pair.
# The upper square ends at the actual closet wall, 990 mm from the bedroom.
rise = 3.2/18
going = .27
low = (6.49, 10.83)
high = (6.49, 8.40)
corner = math.sqrt(2)-1
edges = [
    ((6.76,10.83),(6.76,11.83)),
    (low,(6.49,11.83)), (low,(5.952,11.83)), (low,(5.49,11.368)),
    (low,(5.49,10.83)),
]
for i in range(1,10):
    y = round(low[1]-i*going, 3)
    edges.append(((6.49,y),(5.49,y)))
assert edges[-1][0] == high
edges.extend([
    (high,(5.49,8.40-.99*corner)), (high,(5.49,7.41)),
    (high,(6.49-corner,7.41)), (high,(6.49,7.41)),
])
assert len(edges) == 18

# A continuous stepped top, all risers (including the final landing riser)
# and a continuous underside. No overlapping faces at tread boundaries.
verts, faces, indices = [], [], {}
def face(points):
    ids = []
    for point in points:
        key = tuple(round(v,7) for v in point)
        if key not in indices:
            indices[key] = len(verts)
            verts.append(key)
        if not ids or ids[-1] != indices[key]:
            ids.append(indices[key])
    if ids[0] == ids[-1]:
        ids.pop()
    assert len(set(ids)) == len(ids) >= 3
    faces.append(ids)


def underside(p, step):
    if step <= 4:
        return .001
    y = p[1]
    return .607 + (10.83-y)*9*rise/2.43 if y >= 8.40 else 2.207 + (8.4-y)*.30


plan = []
for i, ((a,b), (d,c)) in enumerate(zip(edges,edges[1:]),1):
    z = i*rise
    # The middle lower winder wraps around the outside corner of the well.
    outline = [a,b,(5.49,11.83),c,d] if i==3 else [a,b,c,d]
    top = [(*p,z) for p in outline]
    bottom = [(*p,underside(p,i)) for p in outline]
    assert max(p[2] for p in bottom) < z
    face(top)
    face(bottom[::-1])
    # Front of each riser faces the approach.
    front = .001 if i==1 else (i-1)*rise
    face([(*a,front),(*b,front),top[1],top[0]])
    for j in range(1,len(outline)-2):
        face([bottom[j],bottom[j+1],top[j+1],top[j]])
    if a != d:
        face([bottom[3],bottom[0],top[0],top[3]])
    if i == 4:
        face([bottom[2],bottom[3],(*d,.607),(*c,.607)])
    kind = ('entry' if i==1 else 'lower_turn' if i<=4 else
            'straight' if i<=13 else 'upper_turn')
    plan.append(dict(number=i, type=kind, top_m=round(z,6),
                     outline_m=[[round(x,6) for x in p] for p in dict.fromkeys(outline)]))

# Cover the edge of the storey slab up to the hall floor, set back from
# the walkable area by 2 mm to avoid coincident faces with the slab edge.
face([(6.488,7.41,17*rise),(6.488,8.40,17*rise),
      (6.488,8.40,3.20),(6.488,7.41,3.20)][::-1])
mesh = bpy.data.meshes.new('Stair flight • sheets 2–4')
mesh.from_pydata(verts, [], faces)
assert not mesh.validate()
mesh.update()
flight = objects.new('R_STAIR_Flight_61',mesh)
stairs.objects.link(flight)
mesh.materials.append(wood)
flight['viewer_fixed_finish'] = True
flight['component_type'] = 'STAIR_FLIGHT'
flight['riser_m'] = rise
flight['going_m'] = going
flight['rise_count'] = 18
flight['source_pages'] = '2,3,4'
flight['as_built_verified'] = False
walking_faces = [f for f in mesh.polygons if f.normal.z>.999]
assert len(walking_faces)==17
assert abs(sum(f.area for f in walking_faces) - (4.42+.27)) < .00001

# Keep the existing oak profile and bronze supports, changing their path.
rail = []
def tube(name, coords, radius, material):
    curve = bpy.data.curves.new(name,'CURVE')
    curve.dimensions = '3D'
    curve.bevel_depth = radius
    curve.bevel_resolution = 4
    curve.use_fill_caps = True
    spline = curve.splines.new('POLY')
    spline.points.add(len(coords)-1)
    for p,co in zip(spline.points,coords):
        p.co = (*co,1)
    curve.materials.append(material)
    obj = objects.new(name,curve)
    stairs.objects.link(obj)
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.convert(target='MESH')
    obj['viewer_fixed_finish'] = True
    obj['viewer_clip_with_walls'] = True
    rail.append(obj)


path = [(6.35,11.755,1.28),(5.68,11.755,1.47),(5.565,11.64,1.51),
        (5.565,10.83,5*rise+.90),(5.565,8.40,14*rise+.90),
        (5.565,7.59,3.73),(5.675,7.485,3.78),(6.38,7.485,4.06)]
tube('R_STAIR_Oak_grip',path,.022,oak)
for i,(a,b) in enumerate(zip(path,path[1:])):
    if i in (1,5):
        continue
    for j,fraction in enumerate((.08,.4,.7,.95) if i==3 else (.22,.8)):
        p = Vector(a).lerp(Vector(b),fraction)
        seat = p - Vector((0,0,.075))
        direction = (0,1,0) if i==0 else (0,-1,0) if i==6 else (-1,0,0)
        tube(f'R_STAIR_Rail_bracket_{i}_{j}',[seat+Vector(direction)*.075,seat,p],.009,bronze)

# The floor is already continuous beyond x=6.49. The R3 trim was coplanar.
objects.remove(objects['R3_Stair_Landing_Threshold'],do_unlink=True)
placements = json.loads((base/'placements.json').read_bytes())
items = {p['label']:p for p in placements}


def update_bounds(item, parts):
    window.view_layer.update()
    coords = list(zip(*(o.matrix_world@Vector(c) for o in parts for c in o.bound_box)))
    item['bounds'] = [[min(v),max(v)] for v in coords]


# Preserve books on their shelf, clear the robot dock and shorten just the
# single curtain whose hem would intersect the projecting starter tread.
shelf_shift = -.16
hem_scale = (2.66-.21)/(2.66-.04)
curtain = items['Curtain_Living_Dining_6.72']
curtain['scale'][2] *= hem_scale
for item in (items['Understair_Books'], items['Understair_Bookcase'], curtain):
    parts = [objects[n] for n in item['objects']]
    for o in parts:
        if item is curtain:
            o.matrix_world = (Matrix.Translation((0,0,2.66*(1-hem_scale))) @
                              Matrix.Diagonal((1,1,hem_scale,1)) @ o.matrix_world)
        else:
            o.matrix_world.translation.y += shelf_shift
    update_bounds(item,parts)

case = items['Understair_Bookcase']['bounds']
gap = underside((0,case[1][1]),6)-case[2][1]
assert gap > .04 and case[1][0] > 8.55 and curtain['bounds'][2][0] > rise+.02
update_bounds(items['Stair_Oak_Rail'],rail)
assert set(items['Stair_Oak_Rail']['objects']) == {o.name for o in rail}
for filename, data in [('placements',placements),('stair_profile',dict(
        revision=61, source_sheets=[2,3,4,5], rise_count=18, rise_m=rise,
        going_m=going, straight_count=9, clear_flight_width_m=1.,
        landing_m=3.2, treads=plan, as_built_verified=False))]:
    (out/(filename+'.json')).write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',
                                       encoding='utf8',newline='\n')

scene['interior_revision'] = 'LIBRARY 61.0 | Stair profile per sections and plans'
bpy.ops.object.select_all(action='DESELECT')
for obj in [flight]+rail:
    obj.select_set(True)
glb = out/'flight.glb'
bpy.ops.export_scene.gltf(filepath=str(glb),export_format='GLB',use_selection=True,
    export_extras=True,export_apply=True,export_lights=False,export_cameras=False,
    export_animations=False)
bpy.ops.object.select_all(action='DESELECT')
window.view_layer = previous
bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_as_mainfile(filepath=str(out/master),compress=True,relative_remap=False)


def assemble(level):
    filename = f'House_Floor_{level}.glb'
    doc,data = read_glb((base/filename).read_bytes())
    world = doc['scenes'][doc.get('scene',0)]
    retired = {'PART_R_STAIRS',*(o.name for o in rail)}
    if level==2:
        hall, = [n for n in doc['nodes'] if n['name']=='PART_DESIGN_Upper_Hall']
        assert [doc['nodes'][i]['name'] for i in hall['children']]==['R3_Stair_Landing_Threshold']
        retired.add(hall['name'])
    else:
        for name in ['LIB_Understair_Books','LIB_Understair_Bookcase']:
            n, = [n for n in doc['nodes'] if n['name']==name]
            assert 'translation' not in n and 'matrix' not in n
            n['translation'] = [0,0,-shelf_shift]
        drape, = [n for n in doc['nodes'] if n['name']==curtain['objects'][0]]
        drape['scale'][1] *= hem_scale
        drape['translation'][1] = 2.66 + (drape['translation'][1]-2.66)*hem_scale

    world['nodes'] = [i for i in world['nodes'] if doc['nodes'][i]['name'] not in retired]
    world['extras']['interior_revision'] = 61
    doc,buf,_ = compact(doc,bytearray(data),expected_pivots=0)
    binary = bytearray(buf)
    patch,payload = read_glb(glb.read_bytes())
    assert {n['name'] for n in patch['nodes']} == {o.name for o in [flight]+rail}
    world = doc['scenes'][doc.get('scene',0)]
    before = len(world['nodes'])
    append_exterior(doc,binary,patch,payload,level)
    children = world['nodes'][before:]
    world['nodes'][before:] = [len(doc['nodes'])]
    doc['nodes'].append(dict(name='PART_R_STAIRS',children=children,
                             extras=dict(level=level,revision=61)))
    assert len({n['name'] for n in doc['nodes']})==len(doc['nodes'])
    assert not any(n['name'].startswith('R_STAIR_STRAIGHT_') for n in doc['nodes'])
    (out/filename).write_bytes(write_glb(doc,binary))


assemble(1)
assemble(2)
print('R61 stair profile complete, shelf clearance:', round(gap,4))
