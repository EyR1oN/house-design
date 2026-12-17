"""Stage the drop-leaf table and extendable console from a read-only copy of revision 52. Blender Z is height."""
import bpy, sys, json, math
from pathlib import Path
from mathutils import Matrix, Vector, Quaternion

root = Path(__file__).resolve().parents[2]
base = root/'.local-preview/pre-revision53'
out = root/'.local-preview/stage53'
out.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(root/'automation'))
import update_revision31_electrical as api
master = 'House_Library_Design.blend'
bpy.ops.wm.open_mainfile(filepath=str(base/master))
scene = bpy.context.scene
assert scene['electrical_revision'] == 52
old = bpy.context.view_layer.name
bpy.context.window.view_layer = scene.view_layers['Ground_Design']
bpy.context.view_layer.update()
objs = bpy.data.objects
def read(name):
    return json.loads((base/(name+'.json')).read_bytes())

def save(name, data):
    (out/(name+'.json')).write_bytes((json.dumps(data, ensure_ascii=False, indent=2)+'\n').encode())

items = {r['label']:r for r in read('placements')}
rows = read("electrical_points")
floor = 'House_Floor_1.glb'
doc, binary = api.read_glb((base/floor).read_bytes())
binary = bytearray(binary)
world = doc['scenes'][doc.get('scene',0)]
nodes = {n['name']:n for n in doc['nodes']}
axes = Matrix(((1,0,0,0),(0,0,1,0),(0,-1,0,0),(0,0,0,1)))

def rigid(src,dst,angle=0,scale=(1,1,1)):
    return (Matrix.Translation(dst) @ Matrix.Rotation(math.radians(angle),4,'Z')
            @ Matrix.Diagonal((*scale,1)) @ Matrix.Translation(-Vector(src)))

def moved(n,delta):
    x,y,z,w = n.get('rotation',[0,0,0,1])
    before = Matrix.LocRotScale(Vector(n.get('translation',[0,0,0])),Quaternion((w,x,y,z)),
                                 Vector(n.get('scale',[1,1,1])))
    pos,rot,scale = (axes@delta@axes.transposed()@before).decompose()
    return dict(translation=list(pos),rotation=[rot.x,rot.y,rot.z,rot.w],scale=list(scale))

def bounds(parts):
    corners = [o.matrix_world@Vector(p) for o in parts for p in o.bound_box]
    return [[min(v[j] for v in corners),max(v[j] for v in corners)] for j in range(3)]

def parts(label):
    return [objs[k] for k in items[label]['objects']]

def transform(label,delta,alt=None):
    row = items[label]
    keys = ['LIB_'+label] if 'LIB_'+label in nodes else row['objects']
    for k in keys:
        n = nodes[k]
        if alt is not None:
            n.setdefault('extras',{})['dining_guest'] = moved(n,alt)
        n.update(moved(n,delta))
    for o in parts(label):
        assert not o.parent
        before = o.matrix_world.copy()
        if alt is not None:
            o['guest_matrix'] = [x for a in alt@before for x in a]
        o.matrix_world = delta@before
    bpy.context.view_layer.update()
    row['bounds'] = bounds(parts(label))
    if row.get('scale'):
        row['scale'] = list(parts(label)[0].scale)

def discard(label):
    for obj in parts(label):
        objs.remove(obj,do_unlink=True)
    del items[label]


# Reuse the library chairs and tableware. Only the dining pair lives beside the bar.
remove = ('LIB_Dining_Table_', 'LIB_Dining_Chair_7.99_', 'LIB_Dining_Chair_4_')
for label in ('Dining_Table', 'Dining_Chair_7.99', 'Dining_Chair_4'):
    discard(label)
world['nodes'] = [i for i in world['nodes'] if not doc['nodes'][i]['name'].startswith(remove)]
def flat(m):
    return [v for row in m for v in row]

for i, label in enumerate(('Dining_Chair_3','Dining_Chair_5')):
    obj = parts(label)[0]
    n = nodes[obj.name]
    center = [(a+b)/2 for a,b in items[label]['bounds']]
    center[2] = 0
    def seat(x,y,rot):
        return rigid(center,(x,y,0),rot-(90 if i==0 else 0))
    for key,x in [('extra',7.88333),('extra2',9.01667)]:
        alt = seat(x,8.43 if not i else 9.77,180 if not i else 0)
        obj['guest_'+key] = flat(alt@obj.matrix_world)
        n['extras']['dining_'+key] = moved(n,alt)
    transform(label,seat(8.39+i*.60,8.28,0),seat(8.45,8.43 if not i else 9.77,180 if not i else 0))

transform('Dining_Ceramics', rigid((8.51,8.04,.775),(8.69,7.81,.75),90),
          rigid((8.51,8.04,.775),(8.45,9.1,.75)))
cream = 'Main_Slot.001'
stone = 'LIBRARY_PBR_Warm_Stone'
oak = 'Oak Natural'
metal = 'R7 Brushed warm metal'
dark = 'R7 Graphite details'
new = {}
def box(label,part,x1,x2,y1,y2,z1,z2,material=cream,bevel=.002):
    assert x1<x2 and y1<y2 and z1<z2
    name = 'LIB_'+label+'_'+part
    mesh = bpy.data.meshes.new(name)
    vertices = [(x,y,z) for z in (z1,z2) for x,y in [(x1,y1),(x2,y1),(x2,y2),(x1,y2)]]
    mesh.from_pydata(vertices,[],[(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)])
    mesh.materials.append(bpy.data.materials[material])
    uv = mesh.uv_layers.new()
    for p in mesh.polygons:
        for i in p.loop_indices:
            x,y,z = vertices[mesh.loops[i].vertex_index]
            uv.data[i].uv = ((y if abs(p.normal.x)>.5 else x)*.75,(y if abs(p.normal.z)>.5 else z)*.75)
    obj = bpy.data.objects.new(name,mesh)
    bpy.data.collections['DESIGN_Kitchen'].objects.link(obj)
    if bevel:
        mod = obj.modifiers.new('Soft edge','BEVEL')
        mod.width = bevel
        mod.segments = 3
        mod.harden_normals = True
    new.setdefault(label,[]).append(obj)
    return obj


# Only rotations around the real hinge axes are used for the leaf and folding brackets.
poses = {}
def moving(o,delta,pivot=None):
    o['guest_matrix'] = flat(delta@o.matrix_world)
    poses[o.name] = (delta,pivot)

def leaf(part,*args):
    return box('Dining_Leaf',part,*args)
pivot = (0,7.535,.72)
top=leaf('Top',8.04,9.34,7.535,8.085,.72,.75,oak,.009)
moving(top, Matrix.Translation(pivot) @ Matrix.Rotation(-math.pi/2,4,'X') @ Matrix.Translation(-Vector(pivot)),pivot)
leaf('Mount',8.04,9.34,7.477,7.535,.72,.75,oak,.002)
for i,x in enumerate((8.113,9.267)):
    leaf('Plate'+str(i),x-.025,x+.025,7.477,7.492,.348,.718,dark)
    leaf('Hinge'+str(i),x-.023,x+.023,7.492,7.522,.676,.718,metal,.006)
    axis=(x,7.507,0)
    delta=rigid(axis,axis,-90 if i==0 else 90)
    arm=leaf('Arm'+str(i),x-.012,x+.012,7.524,7.983,.695,.72,dark)
    post=leaf('Post'+str(i),x-.012,x+.012,7.495,7.519,.369,.675,dark)
    # The diagonal meets the vertical post and the underside of the arm.
    length=math.hypot(.376,.30)
    brace=leaf('Brace'+str(i),x-.011,x+.011,0,length,-.010,.010,dark)
    brace.matrix_world=Matrix.Translation((0,7.511,.393)) @ Matrix.Rotation(math.atan2(.30,.376),4,'X')
    for o in (arm,post,brace):
        moving(o,delta,axis)

# Four separate extension panels share the same end frames in both positions.
def console(part,*args):
    return box('Dining_Console',part,*args)
for i in range(2):
    x=10.06+.26*i
    shift=rigid((x,8,0),(7.60+1.64*i,9.10,0))
    moving(console('End'+str(i),x,x+.06,7.60,8.40,.72,.75,oak,.004),shift)
    moving(console('Apron'+str(i),x+.013,x+.046,7.685,8.315,.646,.718,oak),shift)
    for j,y in enumerate((7.641,8.315)):
        tag=str(i)+str(j)
        moving(console('Leg'+tag,x+.009,x+.053,y,y+.044,.016,.72,oak,.004),shift)
        moving(console('Foot'+tag,x+.010,x+.052,y+.001,y+.043,0,.016,dark),shift)
for i in range(4):
    x=10.12+.05*i
    delta=rigid((x+.025,8,0),(7.66+.395*(i+.5),9.1,0),0,(.394/.0496,1,1))
    moving(console('Insert'+str(i),x+.0002,x+.0498,7.60,8.40,.72,.75,oak,.0004),delta)
for i,y in enumerate((7.712,8.26)):
    moving(console('Slide'+str(i),10.106,10.333,y,y+.028,.665,.719,dark),
           rigid((10.2195,8,0),(8.4495,9.10,0),0,(1.607/.227,1,1)))
bpy.context.view_layer.update()
for name,group in new.items():
    items[name]=dict(label=name,role='folding_furniture',group='Kitchen',level=1,source_url=None,
                     license='project geometry',bounds=bounds(group),scale=[1,1,1],objects=[o.name for o in group])
    print(name,bounds(group))
save('placements',list(items.values()))
views = read('gallery_views')
titles = {'Living_Dining':'Столик на двох і консоль','Living_Guests':'Стіл-консоль на шістьох'}
gallery = []
for k,t in views:
    gallery.append([k,titles.get(k,t)])
    if k=='Living_Dining':
        gallery.append(['Living_Folded','Столик і консоль у складеному вигляді'])
save('gallery_views',gallery)
scene['interior_revision']='LIBRARY 53.0 Drop-leaf dining and extendable console'
bpy.context.window.view_layer=scene.view_layers[old]
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(out/master),compress=True,relative_remap=False)
bpy.context.window.view_layer=scene.view_layers['Ground_Design']
bpy.ops.object.select_all(action='DESELECT')
for group in new.values():
    for o in group:
        assert o.visible_get(),o.name
        o.select_set(True)
path=out/'builtins.glb'
bpy.ops.export_scene.gltf(filepath=str(path),use_selection=True,export_format='GLB',
    export_apply=True,export_materials='PLACEHOLDER',export_cameras=False,export_lights=False)
api.append_patch(doc,binary,path,1,rows,[],revision=53)
materials={m['name']:i for i,m in enumerate(doc['materials']) if 'name' in m}
for n in doc['nodes']:
    k=n['name']
    if k not in nodes:
        n['extras']=dict(floor=1,level=1,revision=53,viewer_walls=False)
        if k in poses:
            delta,axis=poses[k]
            n['extras']['dining_guest']=moved(n,delta)
            if axis:
                n['extras']['dining_pivot']=list(axes.to_3x3()@Vector(axis))
        for prim in doc['meshes'][n['mesh']]['primitives']:
            prim['material']=materials[objs[k].data.materials[0].name]
doc['buffers'][0]['byteLength']=len(binary)
world['extras']['interior_revision']=53
doc,binary,_=api.compact(doc,binary,expected_pivots=0)
assert not any(n['name'].startswith(remove) for n in doc['nodes'])
assert sum('dining_extra' in n.get('extras',{}) for n in doc['nodes'])==2
(out/floor).write_bytes(api.write_glb(doc,binary))
print('STAGED',len(doc['nodes']),len(rows))
