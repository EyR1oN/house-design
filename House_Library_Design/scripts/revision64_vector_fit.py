"""One-time conversion from r63. The PDF levels and dimensions are in metres."""
import json
import math
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix

root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(root / 'automation'))
from update_revision31_electrical import read_glb, write_glb, compact

base = root / '.local-preview/pre-revision64'
out = root / '.local-preview/stage64'
out.mkdir(exist_ok=True, parents=True)
master = 'House_Library_Design.blend'
bpy.ops.wm.open_mainfile(filepath=str(base/master))
scene = bpy.context.scene
assert scene['interior_revision'].startswith('LIBRARY 63.')
objects = bpy.data.objects
updates = {1: [], 2: [], 3: []}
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


# Input is the selected path geometry from the architectural PDF, in model space.
trace = json.loads((root/'House_Library_Design/data/revision64_vectors.json').read_text(encoding='utf8'))


def deform(name, level, move):
    obj = objects[name]
    points = [move(*(obj.matrix_world @ v.co)) for v in obj.data.vertices]
    faces = [tuple(p.vertices) for p in obj.data.polygons]
    mesh(name, points, faces, level=level)


def blocks(name, level, parts):
    points, faces = [], []
    for x0,x1,y0,y1,z0,z1,*slope in parts:
        assert x0<x1 and y0<y1 and z0<z1
        dz = slope[0] if slope else 0
        k = len(points)
        for z in (z0,z1):
            points.extend([(x0,y0,z),(x1,y0,z+dz),(x1,y1,z+dz),(x0,y1,z)])
        for f in [(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]:
            faces.append(tuple(k+i for i in f))
    mesh(name,points,faces,level=level)


# Snap only the free coordinates. Keep dimensioned wall and landing lines.
lo1,lo2,corner,hi1,hi2 = trace['winders_3']
turns = {(5.952,11.83):(lo1[0],11.83), (5.49,11.368):(5.49,lo2[1]),
         (5.49,7.989929):(5.49,hi1[1]), (6.075786,7.41):(hi2[0],7.41)}


def winder(x,y,z):
    for p,(a,b) in turns.items():
        if math.hypot(x-p[0], y-p[1]) < .00001:
            if p[1]==7.989929 and z<2.4:
                z = 2.207+(8.4-b)*.30
            return a,b,z
    return x,y,z


flight = 'R_STAIR_Flight_61'
deform(flight,1,winder)
updates[2].append(objects[flight])
profile = read('stair_profile.json')
profile['revision'] = 64
for step in profile['treads']:
    step['outline_m'] = [turns.get(tuple(p), p) for p in step['outline_m']]
save('stair_profile.json',profile)

# Plan 2. Keep section 4 levels and the existing return beneath the insulated wall.
tx,start,outer,back = [round(v,4) for v in trace['terrace_2']]
start, back = round(start,3), round(back,3)
tx = outer-2.70
edge = outer-.60
terr = 'R30_Terrace_'
blocks(terr+'Threshold',1,[(6.89,7.69,11.83,start,-.08,-.009),
                           (7.69,9.09,12.21,start,-.08,-.02)])
for label in ('Deck','Tiles','Tread_1','Tread_2','Approach','Approach_Tile'):
    def shift(x,y,z):
        if label.startswith('Approach'):
            x = outer + (x-9.26)*(10.79-outer)/1.53
        else:
            x += tx-6.56
        return x,start+(y-12.21)*(back-start)/1.35,z
    deform(terr+label,1,shift)

# Elevations 6,8,9 show continuous top rails with bars extending to the slab.
# Keep the plan axes, trim at the actual finished walls. End bays take up
# the difference between the plan length and the regular elevation module.
half = trace['bar_elevations_6_8_9']['width']/2
pitch = trace['bar_elevations_6_8_9']['pitch']
depth = .0514


def positions(a,b):
    n = int((b-a)/pitch)
    if b-a-n*pitch < .075:
        return [a+(b-a)*i/n for i in range(n+1)]
    return [a+i*pitch for i in range(n+1)]+[b]


def bar(x,y,z,top):
    return x-half,x+half,y-half,y+half,z,top


rx,_,_,ry = trace['rail_2']
# Make the handrails meet without coincident end faces at the corners.
end = edge-half
blocks(terr+'Rail_Side',1,[(rx-.026,rx+.026,12.368,ry-.026,.98-depth,.98)])
blocks(terr+'Rail_Front',1,[(rx-.026,end,ry-.026,ry+.026,.98-depth,.98)])
fall = -.46*2/3
blocks(terr+'Rail_Steps',1,[(end,outer-half,ry-.026,ry+.026,.98-depth,.98,fall)])
bars = [bar(rx,y,-.02,.98-depth) for y in positions(12.368+half,ry)]
bars.extend(bar(x,ry,-.02,.98-depth) for x in positions(rx,end)[1:])
for i in range(1,5):
    x = end+i*pitch
    bars.append(bar(x,ry,-.02+fall*(1 if i<=2 else 2)/2,.98-depth+fall*(i/4-.025)))
blocks(terr+'Balusters',1,bars)

retired = set()
_,fy,fx,_ = trace['balcony_front_3']
lx,_,ux,by = trace['balcony_rear_3']
for label, path in [('Front',[(10.988,fy),(fx,fy),(fx,2.012)]),
                    ('Rear',[(lx,12.368),(lx,by),(ux,by),(ux,12.368)])]:
    prefix = 'R30_'+label+'_'
    bars = []
    for i,((x,y),(u,v)) in enumerate(zip(path,path[1:])):
        rail = prefix+'Rail_'+str(i)+'_'
        retired.add(rail+'3.27')
        if y==v:
            span = (x-(.027 if i else 0),u+.027,y-.027,y+.027)
            centers = [(a,y) for a in positions(x if i else x+half,u)]
        else:
            a,b = sorted((y,v))
            span = (x-.027,x+.027,a+.027*(a==fy),b-.027*(b==by))
            centers = [(x,t) for t in positions(a if a==fy else a+half,b if b==by else b-half)]
            if y>v:
                centers.reverse()
        blocks(rail+'4.177',2,[(*span,4.20-depth,4.20)])
        bars.extend(bar(a,b,3.18,4.20-depth) for a,b in centers[1 if i else 0:])
    pickets = sorted(o.name for o in objects if o.name.startswith(prefix+'Picket_'))
    assert len(pickets)>=len(bars)
    for name,part in zip(pickets,bars):
        blocks(name,2,[part])
    retired.update(pickets[len(bars):])
for name in sorted(retired):
    obj = objects[name]
    data = obj.data
    bpy.data.objects.remove(obj,do_unlink=True)
    if not data.users:
        bpy.data.meshes.remove(data)


# Rectangular shafts cut on the centre plane of the paired houses. Build
# only exposed grid faces, leaving the actual sheet 11 openings clear.
def vent(name, bounds, holes, z0,z1):
    x0,y0,x1,y1 = bounds
    xs = sorted({x0,x1} | {x for h in holes for x in h[::2]})
    ys = sorted({y0,y1} | {y for h in holes for y in h[1::2]})
    solid = set()
    for i,(a,b) in enumerate(zip(xs,xs[1:])):
        for j,(c,d) in enumerate(zip(ys,ys[1:])):
            if not any(l<(a+b)/2<r and f<(c+d)/2<t for l,f,r,t in holes):
                solid.add((i,j))
    verts,faces = {},[]
    for i,j in sorted(solid):
        ring = [(xs[i],ys[j]),(xs[i+1],ys[j]),(xs[i+1],ys[j+1]),(xs[i],ys[j+1])]
        a,b = [[verts.setdefault((x,y,z),len(verts)) for x,y in ring] for z in (z0,z1)]
        faces.extend([a[::-1],b])
        for k,neighbor in enumerate([(i,j-1),(i+1,j),(i,j+1),(i-1,j)]):
            if neighbor not in solid:
                m = (k+1)%4
                faces.append((a[k],a[m],b[m],b[k]))
    mesh(name,list(verts),faces)


for label,d in trace['shafts_11'].items():
    name = 'R30_Vent_'+label
    top = 9.26 if label=='Shared' else 8.862
    vent(name,d['body'],d['voids'],6.303,top-.075)
    vent(name+'_Coping',d['cap'],d['voids'],top-.075,top)

front,rear,side = trace['outlets_11']
for i,(x,y,r) in enumerate([front,rear]):
    theta = math.acos((5.30-x)/r)
    angles = np.linspace(-theta,theta,25)
    points = [(x+r*math.cos(t),y+r*math.sin(t),z) for z in (6.404,6.499) for t in angles]
    n = len(angles)
    faces = [tuple(reversed(range(n))),tuple(range(n,2*n))]
    faces.extend((k,(k+1)%n,(k+1)%n+n,k+n) for k in range(n))
    mesh(f'R30_Cut_Gutter_Outlet_{i}',points,faces)

# Section through the side outlet. Keep the pipe outside both finished
# walls and route the jog below the slab (soffit at +2.90). The PDF
# locates the drain in plan but does not dimension the individual elbows.
path = np.array([(10.995,-.438),(10.995,2.76),(11.995,2.83),
                 (11.995,6.18),(side[0],6.21),(side[0],6.514)])
axes = np.diff(path,axis=0)
axes /= np.linalg.norm(axes,axis=1)[:,None]
rings = []
for i,p in enumerate(path):
    axis = axes[max(i-1,0)]
    normal = axis+axes[min(i,len(axes)-1)]
    normal /= np.linalg.norm(normal)
    across = np.array([normal[1],-normal[0]])/np.dot(normal,axis)
    ring = []
    for angle in np.arange(16)*math.pi/8:
        x,z = p+.044*math.cos(angle)*across
        ring.append((x,side[1]+.044*math.sin(angle),z))
    rings.append(ring)
assert max(z for ring in rings[1:3] for x,y,z in ring)<2.90
assert min(x for x,y,z in rings[1])>10.938
assert min(x for x,y,z in rings[2])>11.938
for i,label in enumerate(('Lower_Downpipe','Downpipe_Jog','Upper_Downpipe','Gutter_Offset','Gutter_Neck')):
    faces = [(k,(k+1)%16,(k+1)%16+16,k+16) for k in range(16)]
    if i==0:
        faces.append(tuple(reversed(range(16))))
    if i==4:
        faces.append(tuple(range(16,32)))
    mesh('R30_'+label,rings[i]+rings[i+1],faces)

# Join the three gutters at mitred corners.
for i in range(3):
    def fascia(x,y,z):
        if i==1:
            y = -1.09-(x-12.83) if y<6 else 13.35+(x-12.83)
        elif x>12.7:
            x = 12.83+(-1.09-y if i==0 else y-13.35)
        return x,y,z
    deform('R30_Roof_Fascia_'+str(i),3,fascia)

    def join(x,y,z):
        if i==1:
            y = (front if y<6 else rear)[1]
            x = side[0]+(x-12.902)*.056/.054
            y += (1 if y>6 else -1)*(x-side[0])
        else:
            y = (front[1] if i==0 else rear[1])+(y+(1.162 if i==0 else -13.422))*.056/.054
            if x>12.7:
                x = side[0]+(front[1]-y if i==0 else y-rear[1])
        return x,y,z
    deform('R30_Roof_Gutter_'+str(i),3,join)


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
        node = nodes[name]
        assert sum(n.get('mesh')==node['mesh'] for n in doc['nodes'])==1, name
        assert not node.get('children')
        for prop in ('matrix','translation','rotation','scale'):
            node.pop(prop,None)
        prim, = primitives(name)
        assert 'Texture' not in str(doc['materials'][prim['material']]), name
        replace(prim, triangles(obj))

    if level==2:
        assert not doc.get('skins') and not doc.get('animations')
        assert retired.issubset(nodes)
        keep = [i for i,node in enumerate(doc['nodes']) if node['name'] not in retired]
        ids = {old:new for new,old in enumerate(keep)}
        doc['nodes'] = [doc['nodes'][i] for i in keep]
        for group,key in [(doc['nodes'],'children'),(doc['scenes'],'nodes')]:
            for obj in group:
                if key in obj:
                    obj[key] = [ids[i] for i in obj[key] if i in ids]
    doc['buffers'][0]['byteLength'] = len(binary)
    doc,binary,_ = compact(doc,binary,expected_pivots=0)
    (out / filename).write_bytes(write_glb(doc,binary))


for level in (1,2,3):
    assemble(level)
scene['interior_revision'] = 'LIBRARY 64.0 | Drawing contours, winders, exterior and roof details'
bpy.context.window.view_layer = original
bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_as_mainfile(filepath=str(out/master),compress=True,relative_remap=False)
