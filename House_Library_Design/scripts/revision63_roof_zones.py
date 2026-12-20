"""One-time conversion from r62. The PDF levels and dimensions are in metres."""
import json
import math
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(root / 'automation'))
from update_revision31_electrical import read_glb, write_glb, compact

base = root / '.local-preview/pre-revision63'
out = root / '.local-preview/stage63'
out.mkdir(exist_ok=True, parents=True)
master = 'House_Library_Design.blend'
bpy.ops.wm.open_mainfile(filepath=str(base/master))
scene = bpy.context.scene
assert scene['interior_revision'].startswith('LIBRARY 62.')
objects = bpy.data.objects
updates = {2: [], 3: []}
original = bpy.context.window.view_layer
for layer in ('Ground_Design','Upper_Design','Exterior'):
    bpy.context.window.view_layer = scene.view_layers[layer]
    bpy.context.view_layer.update()


def read(name):
    return json.loads((base/name).read_text(encoding='utf-8-sig'))


def save(name, value):
    (out/name).write_bytes((json.dumps(value,ensure_ascii=False,indent=2)+'\n').encode())


def mesh(name, vertices, faces, mat=None, level=3):
    obj = objects[name]
    old = obj.data
    data = bpy.data.meshes.new(name)
    data.from_pydata(vertices, [], faces)
    data.update()
    data.materials.append(mat or old.materials[0])
    obj.data = data
    if not old.users:
        bpy.data.meshes.remove(old)
    obj.matrix_world = Matrix.Identity(4)
    updates[level].append(obj)
    return obj


def prism(name, top, thickness):
    n = len(top)
    points = top + [(x,y,z-thickness) for x,y,z in top]
    faces = [tuple(range(n)),tuple(reversed(range(n,2*n)))]
    faces += [(i,i+n,(i+1)%n+n,(i+1)%n) for i in range(n)]
    mesh(name,points,faces)


def beam(name, start, end, width, depth):
    a,b = Vector(start),Vector(end)
    direction = (b-a).normalized()
    across = direction.cross(Vector((0,0,1))).normalized()
    up = across.cross(direction)
    points = [v + across*(x*width/2) + up*(z*depth/2)
              for z in (1,-1) for v,x in [(a,-1),(a,1),(b,1),(b,-1)]]
    mesh(name,points,[(0,1,2,3),(7,6,5,4)]+[(i,i+4,(i+1)%4+4,(i+1)%4) for i in range(4)])


def pipe(name, start, end):
    a,b = Vector(start),Vector(end)
    direction = (b-a).normalized()
    across = Vector((0,1,0))
    up = direction.cross(across)
    ring = [(.044*math.cos(i*math.pi/8))*across+(.044*math.sin(i*math.pi/8))*up for i in range(16)]
    points = [v+r for v in (a-direction*.012,b+direction*.012) for r in ring]
    faces = [tuple(reversed(range(16))),tuple(range(16,32))]
    faces += [(i,(i+1)%16,(i+1)%16+16,i+16) for i in range(16)]
    mesh(name,points,faces)


# Sheet 11 fixes the outline and pitch. Sheet 5 gives the top of the ridge
# cap and the underside of the eaves, not two points on the same plane.
x0,x1,y0,y1 = 5.30,12.83,-1.09,13.35
pitch = 17
tangent = math.tan(math.radians(pitch))
soffit, crest = 6.277,8.862
ridge = crest-.021-.054/2
run = (y1-y0)/2
yc = (y0+y1)/2
eave = ridge-run*tangent
tip = x1-run
assert x0 < tip and eave>soffit+.20
fl,fr,rr,rl = (x0,y0,eave),(x1,y0,eave),(x1,y1,eave),(x0,y1,eave)
cut,hip = (x0,yc,ridge),(tip,yc,ridge)
for i,top in enumerate(([fl,fr,hip,cut],[fr,rr,hip],[rr,rl,cut,hip]),1):
    prism(f'R30_Roof_Slope_{i}',top,.05)
for i,(a,b) in enumerate(((fr,hip),(rr,hip),(cut,hip))):
    beam(f'R30_Roof_Hip_Cap_{i}',(*a[:2],a[2]+.021),(*b[:2],b[2]+.021),.14,.054)

gutter_z = eave-.105
for i,(a,b) in enumerate(((fl,fr),(fr,rr),(rr,rl))):
    mid = (eave+soffit)/2
    beam(f'R30_Roof_Fascia_{i}',(*a[:2],mid),(*b[:2],mid),.065,eave-soffit)
    dx,dy = ((0,-.072),(.072,0),(0,.072))[i]
    beam(f'R30_Roof_Gutter_{i}',(a[0]+dx,a[1]+dy,gutter_z),(b[0]+dx,b[1]+dy,gutter_z),.108,.083)
for i,y in enumerate((y0-.072,y1+.072)):
    beam(f'R30_Cut_Gutter_Outlet_{i}',(x0,y,gutter_z-.05),(x0+.14,y,gutter_z-.05),.104,.095)

# The branch runs below the soffit until it clears the outer edge.
pipe('R30_Upper_Downpipe',(11.995,2.52,3.12),(11.995,2.52,6.18))
pipe('R30_Gutter_Offset',(11.995,2.52,6.18),(12.902,2.52,6.21))
neck = objects['R30_Gutter_Offset'].copy()
neck.data = neck.data.copy()
neck.name = 'R30_Gutter_Neck'
bpy.data.collections['R30_ROOF'].objects.link(neck)
pipe(neck.name,(12.902,2.52,6.21),(12.902,2.52,gutter_z))
for name in ('R30_Roof_Soffit','R30_Roof_Wall_Crown','R30_Vent_Side','R30_Vent_Shared','R30_Vent_Front'):
    obj = objects[name]
    for v in obj.data.vertices:
        if abs(v.co.z-6.026)<.0001 or abs(v.co.z-6.0)<.0001:
            v.co.z += soffit-6
    obj.data.update()
    updates[3].append(obj)
mesh('R30_Roof_Party_Section',[(x0,y0,soffit+.026),fl,cut,rl,(x0,y1,soffit+.026)],[(0,1,2,3,4)])


def clipped(points, distance):
    result = []
    for a,b in zip(points[-1:]+points[:-1],points):
        da,db = distance(*a),distance(*b)
        if (da<0) != (db<0):
            result.append(tuple(x+(y-x)*da/(da-db) for x,y in zip(a,b)))
        if db>=0:
            result.append(b)
    return result


def roofing(i):
    # Each profile is a single mesh. Clip courses against both hips as appropriate.
    name = f'R30_Roof_Profiles_{i}'
    width = y1-y0 if i==2 else x1-x0
    count = round(width/.215)
    courses = round(np.hypot(run,ridge-eave)/.35)
    def world(u,s,relief):
        z = eave+.004+tangent*s+relief
        if i==2:
            return (x1-s,u+y0,z)
        return (u+x0, y0+s if i==1 else y1-s, z)
    folds = [(0,0),(.61,0),(.78,.017),(.87,.017),(1,0)]
    verts, faces = [], []
    for j in range(count):
        for c in range(courses):
            for a,b in zip(folds,folds[1:]):
                for low,high in [((0,0),(.97,.013)),((.97,.013),(1,0))]:
                    poly = [((j+x)*width/count,(c+y)*run/courses,h+k)
                            for (x,h),(y,k) in [(a,low),(b,low),(b,high),(a,high)]]
                    if i==2:
                        poly = clipped(poly, lambda u,s,h: u-s)
                    poly = clipped(poly, lambda u,s,h: width-u-s)
                    poly = [p for j,p in enumerate(poly) if math.dist(p,poly[j-1])>1e-8]
                    if len(poly)<3:
                        continue
                    face = list(range(len(verts),len(verts)+len(poly)))
                    faces.append(face[::-1] if i==3 else face)
                    verts.extend(world(*p) for p in poly)
    mesh(name,verts,faces,objects[name].data.materials[0],3)


for i in range(1,4):
    roofing(i)


# The side wall on plan 3 includes a 50 mm band beyond the 380 mm
# masonry. Keep the section's 150 mm total insulation and mark the plan
# datum with an edge loop. No extra or overlapping 50 mm layer.
side = objects['R_L2_FACADE_8_INSULATION']
wall_x = 11.40
core_x = wall_x+.38
datum_x = core_x+.05
outer_x = core_x+.15
assert abs(min(v.co.x for v in side.data.vertices)-core_x)<1e-5
assert abs(max(v.co.x for v in side.data.vertices)-outer_x)<1e-5
bm = bmesh.new()
bm.from_mesh(side.data)
bmesh.ops.bisect_plane(bm,geom=list(bm.verts)+list(bm.edges)+list(bm.faces),
                        plane_co=(datum_x,0,0),plane_no=(1,0,0),dist=1e-6)
bm.to_mesh(side.data)
bm.free()
side.data.update()
assert any(abs(v.co.x-datum_x)<1e-5 for v in side.data.vertices)
side['plan_outer_x_m'] = 11.83
side['plan_band_in_insulation_m'] = .05
updates[2].append(side)

openings = read('openings_schedule.json')
for row in openings:
    if row['section']=='R' and row['id']=='L2_BATHROOM_WINDOW':
        assert row['c1']==11.78
        row.update(plan_outer_x_m=11.83,render_outer_x_m=11.938)
save('openings_schedule.json', openings)

# Floor-finishing boundaries are not usable room boundaries. Retain both.
zones = {
    'KITCHEN': ([(7.95,3.92),(10.40,3.92),(10.40,7.11),(7.83,7.11),
                 (7.83,4.52),(7.95,4.52)],
                'Open boundary projected from the hall face of the 120 mm return.'),
    'BEDROOM_SIDE': ([(8.46,.20),(10.45,.20),(10.45,2.17),(10.14,2.17),
                      (10.14,2.60),(11.40,2.60),(11.40,5.36),(8.46,5.36)],
                     'Clear of the 310 x 430 mm shaft at the balcony corner.'),
}
rooms = read('room_schedule.json')
for row in rooms:
    key = row['id']
    if row['section']!='R' or key not in zones:
        continue
    outline, notes = zones[key]
    area = round(sum(x*v-y*u for (x,y),(u,v) in zip(outline,outline[1:]+outline[:1]))/2,4)
    obj = objects[f"R_L{row['level']}_{key}_FLOOR_FINISH"]
    finish = round(obj['footprint_area_m2'],4)
    assert finish == row['modeled_zone_area_m2']
    assert abs(area-row['scheduled_area_m2']) < .01
    row.update(floor_finish_area_m2=finish, modeled_zone_area_m2=area,
               zone_outline_m=outline, zone_basis=notes)
    obj['modeled_zone_area_m2'] = area
    obj['zone_outline_m'] = json.dumps(outline)
    obj['zone_basis'] = notes
    print(key,finish,area)
save('room_schedule.json',rooms)

project = read('project.json')
project['roof'].update(pitch_deg=pitch,soffit_bottom_m=soffit,
    eave_m=round(eave,6),ridge_m=crest,ridge_plane_m=round(ridge,6),
    half_ridge_m=round(tip-x0,3),
    reason='Sheet 11 footprint and uniform 17 degree pitch. The +6.277 datum is the soffit underside. +8.862 is the top of the ridge flashing. The ridge ends about 120 mm beyond the shared vent wall.')
project['upper_side_wall'] = dict(inner_x_m=11.4,masonry_outer_x_m=11.78,
    plan_outer_x_m=11.83,insulation_outer_x_m=11.93,render_outer_x_m=11.938,
    assumption='The 50 mm band on plan 3 is included in the 150 mm total insulation from section 5.')
save('project.json',project)


def assemble(level):
    filename = f'House_Floor_{level}.glb'
    doc,data = read_glb((base / filename).read_bytes())
    binary = bytearray(data)
    nodes = {n['name']: n for n in doc['nodes']}
    elevation = 3.2 if level==2 else 0

    def primitives(name):
        return doc['meshes'][nodes[name]['mesh']]['primitives']

    def store(payload, **extra):
        binary.extend(bytes(-len(binary)%4))
        doc['bufferViews'].append(dict(buffer=0,byteOffset=len(binary),byteLength=len(payload),**extra))
        binary.extend(payload)
        return len(doc['bufferViews'])-1

    def put(v, indices=False):
        kind = (5123 if v.max()<65536 else 5125) if indices else 5126
        v = np.asarray(v,dtype={5123:'<u2',5125:'<u4',5126:'<f4'}[kind])
        if indices:
            v = v.reshape(-1,1)
        view = store(v.tobytes(),target=34963 if indices else 34962)
        doc['accessors'].append(dict(bufferView=view, count=len(v),
            type='SCALAR' if indices else 'VEC'+str(v.shape[1]), componentType=kind,
            min=v.min(0).tolist(), max=v.max(0).tolist()))
        return len(doc['accessors'])-1

    def triangles(obj):
        obj.data.calc_loop_triangles()
        pos = np.array([(v.co.x,v.co.z-elevation,-v.co.y) for v in obj.data.vertices])
        return pos[[list(tri.vertices) for tri in obj.data.loop_triangles]]

    def replace(prim, faces):
        normals = np.cross(faces[:,1]-faces[:,0],faces[:,2]-faces[:,0])
        lengths = np.linalg.norm(normals,axis=1)
        keep = lengths>1e-10
        faces = faces[keep]
        normals = normals[keep]/lengths[keep,None]
        assert len(faces) and np.isfinite(normals).all()
        attrs = dict(POSITION=put(faces.reshape(-1,3)),NORMAL=put(normals.repeat(3,axis=0)))
        prim.update(attributes=attrs,indices=put(np.arange(faces.size//3),True))

    for obj in updates[level]:
        name = obj.name
        if name==neck.name:
            material = primitives('R30_Gutter_Offset')[0]['material']
            node = dict(name=name,mesh=len(doc['meshes']),extras={'viewer_fixed_finish': True})
            doc['scenes'][doc.get('scene',0)]['nodes'].append(len(doc['nodes']))
            doc['nodes'].append(node)
            nodes[name] = node
            doc['meshes'].append(dict(name=name,primitives=[dict(material=material)]))
        node = nodes[name]
        assert sum(n.get('mesh')==node['mesh'] for n in doc['nodes'])==1
        assert not node.get('children')
        for prop in ('matrix','translation','rotation','scale'):
            node.pop(prop,None)
        prim, = primitives(name)
        # The original cylinders exported unused UVs for solid graphite.
        assert 'Texture' not in str(doc['materials'][prim['material']])
        replace(prim, triangles(obj))
        if name==side.name:
            node['extras'].update(plan_outer_x_m=11.83,plan_band_in_insulation_m=.05)
    doc['buffers'][0]['byteLength'] = len(binary)
    doc,binary,_ = compact(doc,binary,expected_pivots=0)
    (out / filename).write_bytes(write_glb(doc,binary))


for level in (2,3):
    assemble(level)
scene['interior_revision'] = 'LIBRARY 63.0 | Roof pitch, side wall reference and clear room areas'
scene['roof_pitch_deg'] = pitch
bpy.context.window.view_layer = original
bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_as_mainfile(filepath=str(out/master),compress=True,relative_remap=False)
