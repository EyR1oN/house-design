"""Stage the drop-leaf table and gateleg console from a read-only copy of revision 53. Blender Z is height."""
import bpy, sys, json, math
from pathlib import Path
from mathutils import Matrix, Vector, Quaternion
from copy import deepcopy

root = Path(__file__).resolve().parents[2]
base = root/'.local-preview/pre-revision54'
out = root/'.local-preview/stage54'
out.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(root/'automation'))
import update_revision31_electrical as api
master = 'House_Library_Design.blend'
bpy.ops.wm.open_mainfile(filepath=str(base/master))
scene = bpy.context.scene
assert scene['interior_revision'].startswith('LIBRARY 53.')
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



# Remove the former hardware from both the authored model and the exported scene.
retired = {o.name for name in ('Dining_Leaf','Dining_Console') for o in parts(name)}
for label in ('Dining_Leaf','Dining_Console'):
    discard(label)
world['nodes']=[i for i in world['nodes'] if doc['nodes'][i]['name'] not in retired]
for k in retired:
    old_node=nodes.pop(k)
    nodes['retired_'+k]=old_node
    old_node['name']='retired_'+k

def flat(matrix):
    return [x for row in matrix for x in row]

# Three everyday chairs and three additional seats all use the same library mesh.
source=parts('Dining_Chair_3')[0]
chair=source.copy()
chair.name='LIB_Dining_Chair_End_Chair'
source.users_collection[0].objects.link(chair)
copy_node=deepcopy(nodes[source.name])
copy_node['name']=chair.name
nodes[chair.name]=copy_node
world['nodes'].append(len(doc['nodes']))
doc['nodes'].append(copy_node)
items['Dining_Chair_End']=dict(items['Dining_Chair_3'],label='Dining_Chair_End',objects=[chair.name])
for i,(label,x,y,angle) in enumerate([('Dining_Chair_3',8.30,8.39,0),('Dining_Chair_5',8.90,8.39,0),
                                       ('Dining_Chair_End',9.50,7.915,-90)]):
    o=parts(label)[0]
    n=nodes[o.name]
    center=[(a+b)/2 for a,b in items[label]['bounds']]
    center[2]=0
    gx=7.88333+i*.56667
    other=rigid(center,(gx,9.77,0))
    o['guest_extra']=flat(other@o.matrix_world)
    n['extras']['dining_extra']=moved(n,other)
    del o['guest_extra2']
    del n['extras']['dining_extra2']
    transform(label,rigid(center,(x,y,0),angle),rigid(center,(gx,8.43,0),180))
transform('Dining_Ceramics',rigid((8.69,7.81,0),(8.60,7.87,0)),rigid((8.69,7.81,0),(8.45,9.1,0)))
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
top=leaf('Top',7.90,9.30,7.535,8.195,.72,.75,oak,.009)
moving(top, Matrix.Translation(pivot) @ Matrix.Rotation(-math.pi/2,4,'X') @ Matrix.Translation(-Vector(pivot)),pivot)
leaf('Mount',7.90,9.30,7.477,7.535,.72,.75,oak,.002)
for i,x in enumerate((8.195,9.005)):
    leaf('Plate'+str(i),x-.025,x+.025,7.477,7.492,.348,.718,dark)
    leaf('Hinge'+str(i),x-.023,x+.023,7.492,7.522,.676,.718,metal,.006)
    axis=(x,7.507,0)
    delta=rigid(axis,axis,-90 if i==0 else 90)
    arm=leaf('Arm'+str(i),x-.012,x+.012,7.524,7.897,.695,.72,dark)
    post=leaf('Post'+str(i),x-.012,x+.012,7.495,7.519,.369,.675,dark)
    # The diagonal meets the vertical post and the underside of the arm.
    length=math.hypot(.30,.30)
    brace=leaf('Brace'+str(i),x-.011,x+.011,0,length,-.010,.010,dark)
    brace.matrix_world=Matrix.Translation((0,7.511,.393)) @ Matrix.Rotation(math.atan2(.30,.30),4,'X')
    for o in (arm,post,brace):
        moving(o,delta,axis)


# Gateleg table. The two wings stay attached, each rotating through 90 degrees.
offset=Matrix.Translation((-1.77,1.10,0))
axes_console={}
def console(part,*args):
    return box('Dining_Console',part,*args)

def fixed(part,*args):
    moving(console(part,*args),offset)

def rotating(o,axis,axis_type,angle):
    to_axis=Matrix.Translation(axis)
    turn=to_axis @ Matrix.Rotation(math.radians(angle),4,axis_type) @ to_axis.inverted()
    o.matrix_world=turn
    axes_console[o.name]=list(axes.to_3x3()@Vector(axis))
    moving(o,offset@turn.inverted())

fixed('Top',10.08,10.36,7.60,8.40,.730,.75,oak,.004)
fixed('Spine',10.202,10.238,7.634,8.366,.625,.730,oak)
fixed('Stretcher',10.204,10.236,7.652,8.348,.093,.145,oak)
for i,y in enumerate((7.645,8.355)):
    tag=str(i)
    fixed('Core'+tag,10.184,10.256,y-.021,y+.021,.008,.625,oak,.004)
    fixed('Cross'+tag,10.088,10.352,y-.014,y+.014,.681,.730,dark)
    fixed('Pad'+tag,10.184,10.256,y-.021,y+.021,0,.008,dark)
    fixed('Catch'+tag,10.197,10.243,y-.023,y+.023,.506,.58,metal,.006)

for side in (-1,1):
    side_name='L' if side<0 else 'R'
    x=10.22+.14*side
    x1,x2=sorted((x+.0015*side,x+.71*side))
    wing=console('Wing'+side_name,x1,x2,7.60,8.40,.73,.75,oak,.005)
    rotating(wing,(x,8,.73),'Y',side*90)
    # The hinge barrels sit just below the stationary central strip.
    for i,y in enumerate((7.614,7.966,8.32)):
        mid=x-.009*side
        fixed('Hinge'+side_name+str(i),mid-.009,mid+.009,y,y+.066,.712,.73,metal,.008)
    for end in (-1,1):
        tag=side_name+('F' if end<0 else 'B')
        px=10.22+side*(.109 if end<0 else .066)
        py=8+.292*end
        far=px+side*.545
        a,b=sorted((px,far))
        fixed('Pin'+tag,px-.013,px+.013,py-.013,py+.013,.01,.73,dark,.004)
        fixed('Pivot'+tag,px-.016,px+.016,py-.016,py+.016,.608,.655,metal,.005)
        for name,start,finish,bottom,top in [
            ('Rail',a,b,.673,.729),('Tie',a,b,.105,.134),
            ('Leg',far-.016,far+.016,.009,.673),('Shoe',far-.016,far+.016,0,.009)]:
            o=console(name+tag,start,finish,py-.014,py+.014,bottom,top,metal if name=='Shoe' else dark,.003)
            rotating(o,(px,py,0),'Z',-side*end*90)
bpy.context.view_layer.update()
for name,group in new.items():
    items[name]=dict(label=name,role='folding_furniture',group='Kitchen',level=1,source_url=None,
                     license='project geometry',bounds=bounds(group),scale=[1,1,1],objects=[o.name for o in group])
    print(name,bounds(group))
save('placements',list(items.values()))
views=read('gallery_views')
save('gallery_views',[[k,'Столик на трьох і стіл-книжка' if k=='Living_Dining' else t] for k,t in views])
scene['interior_revision']='LIBRARY 54.0 Gateleg table and wider drop leaf'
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
api.append_patch(doc,binary,path,1,rows,[],revision=54)
materials={m['name']:i for i,m in enumerate(doc['materials']) if 'name' in m}
for n in doc['nodes']:
    k=n['name']
    if k not in nodes:
        n['extras']=dict(floor=1,level=1,revision=54,viewer_walls=False)
        if k in poses:
            delta,axis=poses[k]
            n['extras']['dining_guest']=moved(n,delta)
            if k in axes_console:
                n['extras']['gateleg_pivot']=axes_console[k]
            if axis:
                n['extras']['dining_pivot']=list(axes.to_3x3()@Vector(axis))
        for prim in doc['meshes'][n['mesh']]['primitives']:
            prim['material']=materials[objs[k].data.materials[0].name]
doc['buffers'][0]['byteLength']=len(binary)
world['extras']['interior_revision']=54
doc,binary,_=api.compact(doc,binary,expected_pivots=0)
assert not any(n['name'].startswith('LIB_Dining_Console_Insert') for n in doc['nodes'])
assert sum('dining_extra' in n.get('extras',{}) for n in doc['nodes'])==3
(out/floor).write_bytes(api.write_glb(doc,binary))
print('STAGED',len(doc['nodes']),len(rows))
