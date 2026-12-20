"""Apply sheet 6–9 finishes to a revision 61 snapshot. Coordinates in metres."""
import json
import struct
import sys
import zlib
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix

root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(root / 'automation'))
from update_revision31_electrical import read_glb, write_glb, compact

base = root / '.local-preview/pre-revision62'
out = root / '.local-preview/stage62'
out.mkdir(exist_ok=True, parents=True)
master = 'House_Library_Design.blend'
bpy.ops.wm.open_mainfile(filepath=str(base / master))
scene = bpy.context.scene
assert scene['interior_revision'].startswith('LIBRARY 61.')
objects = bpy.data.objects
updates = {1: [], 2: [], 3: []}
windows = {1: {}, 2: {}}
palette = {}


def finish(name, color, roughness):
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = (*color, 1)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get('Principled BSDF')
    bsdf.inputs['Base Color'].default_value = mat.diffuse_color
    bsdf.inputs['Roughness'].default_value = roughness
    palette[name] = (list(mat.diffuse_color), roughness)
    return mat


light = finish('GOBI 1', (.78, .747, .68), .92)
stone = finish('ICELAND 5+', (.32, .32, .30), .92)
brown = finish('Exterior dark brown', (.065, .034, .019), .43)
mosaic = finish('DIAMOND EVENING', (.098, .089, .082), .92)


def mesh(name, vertices, faces, mat, level=None, collection=None):
    data = bpy.data.meshes.new(name)
    data.from_pydata(vertices, [], faces)
    data.update()
    data.materials.append(mat)
    obj = objects.get(name)
    if obj is None:
        obj = objects.new(name, data)
        bpy.data.collections[collection].objects.link(obj)
        obj['viewer_fixed_finish'] = True
        obj['viewer_clip_with_walls'] = True
        obj['viewer_exterior_navigation'] = 'ignore'
    else:
        old = obj.data
        obj.data = data
        if not old.users:
            bpy.data.meshes.remove(old)
    obj.matrix_world = Matrix.Identity(4)
    if level:
        updates[level].append(obj)
    if 'base_elevation_m' in obj:
        heights = [v.co.z for v in data.vertices]
        obj['base_elevation_m'] = round(min(heights),5)
        obj['height_m'] = round(max(heights)-min(heights),5)
    return obj


def solid(name, outlines, mat, level=None, collection=None):
    vertices, faces = [], []
    for path, lo, hi in outlines:
        start, n = len(vertices), len(path)
        vertices.extend((x, y, z) for z in (lo, hi) for x, y in path)
        faces.append(tuple(reversed(range(start, start+n))))
        faces.append(tuple(range(start+n, start+2*n)))
        for j in range(n):
            a, b = start+j, start+(j+1)%n
            faces.append((a, b, b+n, a+n))
    return mesh(name, vertices, faces, mat, level, collection)


def boxes(name, parts, mat, level=None, collection=None):
    return solid(name, [([(x,y), (u,y), (u,v), (x,v)], a,b)
                        for x,u,y,v,a,b in parts], mat, level, collection)


# Extend only the existing one-metre stair void through the rear window reveal.
plan = [(5.30,-.18), (10.83,-.18), (10.83,2.17), (11.83,2.17),
        (11.83,12.26), (6.49,12.26), (6.49,7.03), (5.49,7.03),
        (5.49,12.26), (5.30,12.26)]
for layer, bottom, top in [('CEILING_PLASTER',2.90,2.915),
                           ('STRUCTURAL_SLAB',2.915,3.115), ('SCREED',3.115,3.18)]:
    name = 'R_L2_' + layer
    solid(name, [(plan,bottom,top)], objects[name].data.materials[0],
          None if layer=='CEILING_PLASTER' else 2)


# Wrap the slab edge on both jambs. Leave the full exit width at the landing.
reveal = boxes('R_L2_STAIR_REVEAL',[
    (5.49,5.493,7.03,11.98,2.895,3.20),
    (6.487,6.49,7.03,11.98,2.895,3.20),
    (5.49,5.493,12.06,12.36,2.895,3.20),
    (6.487,6.49,12.06,12.36,2.895,3.20)],
    bpy.data.materials['LIBRARY_PBR_Warm_Plaster'],2,'R_L2_WALLS')
uv_layer = reveal.data.uv_layers.new()
for loop in reveal.data.loops:
    v = reveal.data.vertices[loop.vertex_index].co
    uv_layer.data[loop.index].uv = (v.y/2, v.z/2)


def window(k, suffix, x, u, a, b, material='frame', depth=(11.98,12.06)):
    name = ('R_STAIR_LOWER_' if k==1 else 'R_L2_STAIR_REAR_WINDOW_') + suffix
    mat = brown if material=='frame' else bpy.data.materials[material]
    obj = boxes(name, [(x,u,*depth,a,b)], mat, collection=f'R_L{k}_WINDOWS')
    windows[k].setdefault('WEB_'+material, []).append(obj)


objects.remove(objects['R_L2_STAIR_REAR_WINDOW_SILL'], do_unlink=True)
window(1,'FRAME_5.49',5.49,5.545,1.90,2.85)
window(1,'FRAME_6.435',6.435,6.49,1.90,2.85)
window(1,'FRAME_BOTTOM',5.545,6.435,1.90,1.955)
window(1,'GLASS',5.545,6.435,1.955,2.81,'glass',(12.013,12.027))
window(1,'SILL',5.45,6.53,1.875,1.90,'sill',(11.78,12.27))
window(2,'JAMB_A',5.49,5.545,2.85,4.50)
window(2,'JAMB_B',6.435,6.49,2.85,4.50)
window(2,'FRAME_BOTTOM',5.545,6.435,2.81,2.89)
window(2,'FRAME_TOP',5.545,6.435,4.445,4.50)
window(2,'GLASS_0',5.545,6.435,2.89,4.445,'glass',(12.013,12.027))

for obj in objects:
    if obj.type != 'MESH' or obj.hide_render:
        continue
    exterior = any(c.name in ('R_L1_WINDOWS','R_L2_WINDOWS') for c in obj.users_collection)
    if exterior or any(key in obj.name for key in ('TERRACE_DOOR','BALCONY_DOOR','R3_Glazed_Door_Leaf')):
        for slot in obj.material_slots:
            if slot.material and slot.material.name in ('frame','DESIGN_Black','R3 Exterior door leaf frame'):
                slot.link = 'OBJECT'
                slot.material = brown

schedule = json.loads((base / 'openings_schedule.json').read_text(encoding='utf-8-sig'))
for row in schedule:
    if row['id']=='L2_STAIR_REAR_WINDOW' and row['section']=='R':
        row.update(bottom=-1.3, absolute_bottom_m=1.9, transom_center_m=2.85,
                   inferred='Single stair opening across floors. Transom and frame section estimated.')
(out / 'openings_schedule.json').write_text(json.dumps(schedule,indent=2,ensure_ascii=False)+'\n', encoding='utf8')


# Split the existing 8 mm finish at the edges of openings and colour fields.
def facade(i, axis, start, end, depth, low, high, openings, band):
    level = 1 if i<5 else 2
    name = f'R_L{level}_FACADE_{i}_RENDER'
    fields = openings + [band]

    def spans(a,b,offset):
        cuts = sorted({a,b} | {v for r in fields for v in r[offset:offset+2] if a<v<b})
        return zip(cuts,cuts[1:])

    groups = [[],[]]
    for a,b in spans(start,end,0):
        for c,d in spans(low,high,2):
            def inside(r):
                return r[0] <= a and b <= r[1] and r[2] <= c and d <= r[3]
            if any(inside(r) for r in openings):
                continue
            xy = (a,b,depth,depth+.008) if axis=='X' else (depth,depth+.008,a,b)
            groups[inside(band)].append((*xy,c,d))
    if groups[0]:
        boxes(name,groups[0],light,level)
    if groups[1]:
        boxes(name+('_ICELAND' if groups[0] else ''),groups[1],stone,level,'R_FACADE_LAYERS')


full = (0,15,0,6)
stairs = (5.49,6.49,1.90,4.5)
side = (4.6,6.83,.97,5.70)
facade(0,'X',5.30,8.878,-.338,0,2.90,[(5.95,7.95,1.8,2.50)],(5.95,7.95,2.5,2.90))
facade(1,'Y',-.330,2.062,8.87,0,2.90,[(.92,1.92,0,2.10)],full)
facade(2,'X',8.72,10.938,2.062,0,2.90,[],full)
facade(3,'Y',2.07,12.36,10.93,0,2.90,[(4.6,6.1,.97,2.50)],side)
facade(4,'X',5.30,10.938,12.36,0,2.90,[stairs,(6.89,9.09,0,2.50)],(6.89,10.938,0,2.80))
facade(5,'X',5.30,10.988,-.338,2.90,5.90,[(5.93,7.93,3.2,5.70)],(5.93,7.93,2.9,5.90))
facade(6,'Y',-.33,2.012,10.98,3.2,5.90,[(.44,2.04,3.2,5.70)],full)
facade(7,'X',10.83,11.938,2.012,3.2,5.90,[],full)
facade(8,'Y',2.02,12.36,11.93,2.90,5.90,[(6.03,6.83,4.10,5.70)],side)
facade(9,'X',5.30,11.938,12.36,2.90,5.90,[stairs,(7.89,10.09,3.20,5.70)],(6.89,10.59,3.2,5.90))

# Seeded, tileable aggregate. Pack the same small image into both formats.
rng = np.random.default_rng(62)
grain = rng.normal(89,29,(128,128,1)) * [1.03, .99, .94]
rgb = np.clip(grain + rng.normal(0,4,grain.shape[:2]+(3,)),25,210).astype('uint8')


def chunk(kind, data):
    return struct.pack('>I',len(data)) + kind + data + struct.pack('>I',zlib.crc32(kind+data))


png = (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR',struct.pack('>2I5B',128,128,8,2,0,0,0))
       + chunk(b'IDAT',zlib.compress(b''.join(b'\0'+row.tobytes() for row in rgb))) + chunk(b'IEND',b''))
tile = out / 'aggregate.png'
tile.write_bytes(png)
texture = mosaic.node_tree.nodes.new('ShaderNodeTexImage')
texture.image = bpy.data.images.load(str(tile))
texture.image.pack()
shader = mosaic.node_tree.nodes.get('Principled BSDF')
mosaic.node_tree.links.new(texture.outputs['Color'], shader.inputs['Base Color'])
boxes('R30_Facade_Plinth',[(5.30,8.878,-.337,-.18,-.48,-.001),
                          (10.78,10.937,2.22,12.367,-.48,-.001)],
      mosaic,1,'R30_ENTRY_EXTERIOR')
plinths = ('R30_Entry_Column_Plinth','R30_Porch_Skirting','R30_Terrace_Plinth','R30_Facade_Plinth')
for name in plinths:
    obj = objects[name]
    obj.data.materials[0] = mosaic
    layer = obj.data.uv_layers.active or obj.data.uv_layers.new()
    for face in obj.data.polygons:
        axes = [j for j in range(3) if j!=int(np.argmax(np.abs(face.normal)))]
        for idx in face.loop_indices:
            v = obj.data.vertices[obj.data.loops[idx].vertex_index].co
            layer.data[idx].uv = [v[j]/.42 for j in axes]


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
    run = 7.411 if i==2 else 7.22
    width = 14.44 if i==2 else 7.53
    count = round(width/.215)
    courses = round(np.hypot(run,2.585)/.35)
    def world(u,s,relief):
        z = 6.281+2.585*s/run+relief
        if i==2:
            return (12.83-s,u-1.09,z)
        return (u+5.30, -1.09+s if i==1 else 13.35-s, z)
    folds = [(0,0),(.61,0),(.78,.017),(.87,.017),(1,0)]
    verts, faces = [], []
    for j in range(count):
        for c in range(courses):
            for a,b in zip(folds,folds[1:]):
                for low,high in [((0,0),(.97,.013)),((.97,.013),(1,0))]:
                    poly = [((j+x)*width/count,(c+y)*run/courses,h+k)
                            for (x,h),(y,k) in [(a,low),(b,low),(b,high),(a,high)]]
                    if i==2:
                        poly = clipped(poly, lambda u,s,h: u-7.22*s/run)
                    poly = clipped(poly, lambda u,s,h: width-u-(7.22 if i==2 else 7.411)*s/run)
                    if len(poly)<3:
                        continue
                    face = list(range(len(verts),len(verts)+len(poly)))
                    faces.append(face[::-1] if i==3 else face)
                    verts.extend(world(*p) for p in poly)
    mesh(name,verts,faces,objects[name].data.materials[0],3)


for i in range(1,4):
    roofing(i)

original = bpy.context.window.view_layer
for layer in ('Ground_Design','Upper_Design','Exterior'):
    bpy.context.window.view_layer = scene.view_layers[layer]
    bpy.context.view_layer.update()
bpy.context.window.view_layer = original


def assemble(level):
    filename = f'House_Floor_{level}.glb'
    doc,data = read_glb((base / filename).read_bytes())
    binary = bytearray(data)
    nodes = {n['name']: n for n in doc['nodes']}
    elevation = 3.2 if level==2 else 0
    materials = doc['materials']
    ids = {m['name']: j for j,m in enumerate(materials)}

    def primitives(name):
        return doc['meshes'][nodes[name]['mesh']]['primitives']

    def array(index):
        acc = doc['accessors'][index]
        view = doc['bufferViews'][acc['bufferView']]
        dtype = {5123:'<u2',5125:'<u4',5126:'<f4'}[acc['componentType']]
        assert 'byteStride' not in view
        start = view.get('byteOffset',0) + acc.get('byteOffset',0)
        count = acc['count'] * (3 if acc['type']=='VEC3' else 1)
        return np.frombuffer(data, dtype, count, start).reshape(-1,3)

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

    def material(name):
        if name in ids:
            return ids[name]
        color,rough = palette[name]
        pbr = dict(baseColorFactor=color,metallicFactor=0,roughnessFactor=rough)
        if name==mosaic.name:
            images = doc.setdefault('images',[])
            textures = doc.setdefault('textures',[])
            images.append(dict(bufferView=store(png),mimeType='image/png',name=name))
            textures.append(dict(source=len(images)-1))
            pbr.update(baseColorTexture=dict(index=len(textures)-1),baseColorFactor=[1,1,1,1])
        ids[name] = len(materials)
        materials.append(dict(name=name,doubleSided=True,pbrMetallicRoughness=pbr))
        return ids[name]

    def triangles(obj):
        obj.data.calc_loop_triangles()
        pos = np.array([(v.co.x,v.co.z-elevation,-v.co.y) for v in obj.data.vertices])
        return pos[[list(tri.vertices) for tri in obj.data.loop_triangles]]

    def replace(prim, faces, textured=False):
        normals = np.cross(faces[:,1]-faces[:,0],faces[:,2]-faces[:,0])
        lengths = np.linalg.norm(normals,axis=1)
        keep = lengths>1e-10
        faces = faces[keep]
        normals = normals[keep]/lengths[keep,None]
        assert len(faces) and np.isfinite(normals).all()
        attrs = dict(POSITION=put(faces.reshape(-1,3)),NORMAL=put(normals.repeat(3,axis=0)))
        if textured:
            uv = np.empty((len(faces),3,2))
            for j in range(3):
                mask = np.argmax(np.abs(normals),axis=1)==j
                uv[mask] = np.delete(faces[mask],j,axis=2)/.42
            attrs['TEXCOORD_0'] = put(uv.reshape(-1,2))
        prim.update(attributes=attrs,indices=put(np.arange(faces.size//3),True))

    if level in windows:
        for group in ('WINDOWS','DOORS'):
            for prim in primitives(f'PART_R_L{level}_'+group):
                key = materials[prim['material']]['name']
                if group=='WINDOWS' and key in ('WEB_frame','WEB_sill','WEB_glass'):
                    pos = array(prim['attributes']['POSITION'])
                    faces = pos[array(prim['indices'])]
                    keep = ~((faces[:,:,0]<6.55)&(faces[:,:,2]<-11.7)).all(1)
                    parts = windows[level].get(key,[])
                    replace(prim,np.concatenate([faces[keep]]+[triangles(o) for o in parts]))
                if key in ('WEB_frame','WEB_DESIGN_Black'):
                    prim['material'] = material(brown.name)
        for mat in materials:
            if mat['name'].endswith('R3 Exterior door leaf frame'):
                mat['pbrMetallicRoughness']['baseColorFactor'] = palette[brown.name][0]
    for obj in updates[level]:
        name = obj.name
        if name not in nodes:
            node = dict(name=name,mesh=len(doc['meshes']),extras=dict(obj.items()))
            doc['scenes'][doc.get('scene',0)]['nodes'].append(len(doc['nodes']))
            doc['nodes'].append(node)
            nodes[name] = node
            doc['meshes'].append(dict(name=name,primitives=[{}]))
        node = nodes[name]
        assert sum(n.get('mesh')==node['mesh'] for n in doc['nodes'])==1
        for key in ('base_elevation_m','height_m'):
            if key in obj:
                node.setdefault('extras',{})[key] = obj[key]
        for prop in ('matrix','translation','rotation','scale'):
            node.pop(prop,None)
        prim, = primitives(name)
        if obj.data.materials[0].name in palette:
            prim['material'] = material(obj.data.materials[0].name)
        tris = triangles(obj)
        replace(prim,tris,name in plinths)
        if obj == reveal:
            prim['material'] = primitives('Walls')[0]['material']
            uv = tris.reshape(-1,3)[:,[2,1]] * -.5 + [0,-.6]
            prim['attributes']['TEXCOORD_0'] = put(uv)
    if level==1:
        for name in plinths[:-1]:
            prim, = primitives(name)
            pos = array(prim['attributes']['POSITION'])
            prim['material'] = material(mosaic.name)
            replace(prim,pos[array(prim['indices'])],True)
    doc['buffers'][0]['byteLength'] = len(binary)
    doc,binary,_ = compact(doc,binary,expected_pivots=0)
    (out / filename).write_bytes(write_glb(doc,binary))


for level in (1,2,3):
    assemble(level)
scene['interior_revision'] = 'LIBRARY 62.0 | Stair glazing, two-tone elevations, plinth and roof courses'
bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_as_mainfile(filepath=str(out / master),compress=True,relative_remap=False)
