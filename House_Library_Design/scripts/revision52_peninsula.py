"""Stage plan A from a read-only copy of revision 51. Blender Z is height."""
import bpy, sys, json, math
from pathlib import Path
from mathutils import Matrix, Vector, Quaternion
from copy import deepcopy
from xml.etree import ElementTree

root = Path(__file__).resolve().parents[2]
base = root/'.local-preview/pre-revision52'
out = root/'.local-preview/stage52'
(out/'exports').mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(root/'automation'))
import update_revision31_electrical as api
from update_revision45_services import configure
master = 'House_Library_Design.blend'
bpy.ops.wm.open_mainfile(filepath=str(base/master))
scene = bpy.context.scene
assert scene['electrical_revision'] == 51
old = bpy.context.view_layer.name
bpy.context.window.view_layer = scene.view_layers['Ground_Design']
bpy.context.view_layer.update()
objs = bpy.data.objects
def read(name):
    return json.loads((base/(name+'.json')).read_bytes())

def save(name, data):
    (out/(name+'.json')).write_bytes((json.dumps(data, ensure_ascii=False, indent=2)+'\n').encode())

items = {r['label']:r for r in read('placements')}
points = {r['id']:r for r in read('electrical_points')}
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

def insert(name,source):
    n = deepcopy(nodes[source])
    n['name'] = name
    assert name not in nodes
    nodes[name] = n
    world['nodes'].append(len(doc['nodes']))
    doc['nodes'].append(n)
    return n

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

def clone_part(o,name):
    new = o.copy()
    new.name = name
    o.users_collection[0].objects.link(new)
    assert new.name == name
    insert(name,o.name)
    return new

# The table and chairs keep the original library meshes in both arrangements.
transform('Dining_Table',rigid((9.60,7.91,0),(8.50,8.04,0),90,(1.1/1.56,1,1)),
          rigid((9.60,7.91,0),(8.45,9.10,0),0,(1.7/1.56,1,1)))
transform('Dining_Ceramics',rigid((9.51,7.91,0),(8.51,8.04,0)),
          rigid((9.51,7.91,0),(8.45,9.10,0)))
chair_src = 'Dining_Chair_3'
chair_key = 'LIB_Dining_Chair_5_Chair'
newchair = clone_part(parts(chair_src)[0],chair_key)
items['Dining_Chair_5'] = dict(items[chair_src],label='Dining_Chair_5',objects=[chair_key])
seats = [('Dining_Chair_7.99',7.83,7.765,90),('Dining_Chair_3',7.83,8.315,90),
         ('Dining_Chair_4',9.17,7.97,-90),('Dining_Chair_5',8.50,8.86,0)]
guest = [(7.88333,8.43,180),(7.88333,9.77,0),(9.01667,8.43,180),(9.01667,9.77,0)]
for i,(label,x,y,angle) in enumerate(seats):
    center = [(a+b)/2 for a,b in items[label]['bounds']]
    center[2] = 0
    def seat(x,y,r):
        turn = 90 if i==0 else 0
        return rigid(center,(x,y,0),r-turn,(.46/.56,.43/.52,1) if i==0 else (.43/.52,.46/.56,1))
    if i in (1,3):
        extra = seat(8.45,8.43 if i==1 else 9.77,180 if i==1 else 0)
        o = parts(label)[0]
        nodes[o.name]['extras']['dining_extra'] = moved(nodes[o.name],extra)
        o['guest_extra'] = [x for a in extra@o.matrix_world for x in a]
    transform(label,seat(x,y,angle),seat(*guest[i]))
for label in ('Living_Vase','Living_Coffee_Table'):
    nodes['LIB_'+label]['extras']['dining_stow'] = True
    for o in parts(label): o['guest_stow'] = True
transform('Living_Media_Console',rigid((6.655,0,0),(6.645,0,0),0,(.175/.37,1,1)))
# Keep the top at 90.5 cm, including the short bridge to the fixed divider.
transform('Kitchen_Cutting_Boards',rigid((8.33,6.10,.892),(8.88,7.16,.905),90))
transform('Plant_Kitchen',rigid((8.255,6.80,.89),(8.08,7.28,.905)))
transform('Kitchen_Oven',rigid((0,0,.68),(0,0,.35),0,(1,1,.60/.56)))
transform('Kitchen_Microwave',rigid((0,0,1.36),(0,0,1.05),0,(1,1,.40/.38)))
transform('Kitchen_Base_Hob',rigid((0,6.14,0),(0,6.14,0),0,(1,.69/.97,1)))
remove = ('LIB_Kitchen_Oven_Housing','LIB_Kitchen_Oven_Upper_Storage',
          'LIB_Kitchen_Crockery_', 'Crockery_oak_top','R13_Pantry_', 'R13_Counter_Return_Filler','R14_Pivot_', 'R14_Rounded_')
for label in ('Kitchen_Tall_Corner_Pantry','Kitchen_Crockery_6.185','Kitchen_Crockery_6.735',
              'Kitchen_Oven_Housing','Kitchen_Oven_Upper_Storage'):
    discard(label)
objs.remove(objs['Crockery_oak_top'],do_unlink=True)
world['nodes'] = [i for i in world['nodes'] if not doc['nodes'][i]['name'].startswith(remove)]
assert not any(o.name.startswith(remove) for o in objs)
# New built-ins use the kitchen's existing finishes. Millimetre reveals separate the fronts.
cream = 'Main_Slot.001'
stone = 'LIBRARY_PBR_Warm_Stone'
oak = 'R14 Warm walnut reference'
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

def column(part,*args):
    return box('Kitchen_Oven_Housing',part,*args)
for x in (8.692,9.320):
    column('Side'+str(x),x,x+.018,3.935,4.604,.09,2.875)
column('Plinth',8.70,9.33,3.952,4.51,.001,.091,dark)
for i,z in enumerate((.094,.33,.955,1.03,1.455,1.83,2.19,2.54,2.855)):
    column('Shelf'+str(i),8.71,9.32,3.944,4.57,z,z+.02)
for i,(z1,z2) in enumerate(((.10,.345),(.955,1.045),(1.46,2.875))):
    column('Front'+str(i),8.695,9.335,4.585,4.608,z1,z2)
column('Pull',8.925,9.105,4.608,4.632,.281,.295,metal)
column('UpperPull',8.925,9.105,4.608,4.632,1.52,1.534,metal)
for i,(z1,z2) in enumerate(((.345,.955),(1.045,1.46))):
    column('Trim'+str(i),8.708,9.321,4.003,4.026,z1,z2,dark)
# Coffee counter replaces the pivoting tall pantry.
def corner(part,*args):
    return box('Kitchen_Coffee',part,*args)
corner('Plinth',9.35,10.37,3.966,4.506,.001,.095,dark)
corner('Case',9.342,10.385,3.934,4.538,.095,.87)
corner('Top',9.34,10.38,3.928,4.5996,.87,.905,stone,.003)
corner('Splash',9.342,10.378,3.922,3.94,.905,1.553,stone)
corner('Upper',9.342,10.38,3.943,4.268,1.555,2.875)
for i,x in enumerate((9.345,9.863)):
    corner('UpperFront'+str(i),x,x+.512,4.269,4.29,1.557,2.872)
    xx = 9.81+i*.10
    corner('Pull'+str(i),xx,xx+.014,4.29,4.314,1.607,1.77,metal)
for i,(a,b) in enumerate(((.099,.395),(.40,.68),(.685,.866))):
    corner('Front'+str(i),9.345,9.693,4.54,4.565,a,b)
    corner('Grip'+str(i),9.458,9.58,4.565,4.589,b-.047,b-.034,metal)
corner('Blind',9.697,10.38,4.54,4.577,.096,.867)
def pen(part,*args):
    return box('Kitchen_Peninsula',part,*args)
pen('Top',7.89,9.487,6.86,7.49,.87,.905,stone,.005)
pen('Bridge',9.487,9.7446,6.86,7.106,.87,.905,stone)
pen('BlindCorner',9.477,10.386,6.843,7.106,.094,.867)
pen('CornerPlinth',9.49,10.37,6.91,7.09,.001,.094,dark)
pen('Toe',7.939,9.457,6.962,7.45,.001,.094,dark)
pen('Back',7.902,9.478,7.451,7.477,.094,.868,oak)
pen('End',7.901,7.92,6.889,7.451,.094,.869)
pen('EndRight',9.458,9.477,6.889,7.451,.094,.869)
for i,x in enumerate((7.922,8.692)):
    pen('Body'+str(i),x,x+.765,6.921,7.451,.094,.869)
    for j,(z1,z2) in enumerate(((.095,.395),(.400,.687),(.692,.865))):
        tag = str(i)+str(j)
        pen('Drawer'+tag,x,x+.765,6.895,6.919,z1,z2)
        pen('Pull'+tag,x+.287,x+.478,6.87,6.895,z2-.052,z2-.037,metal)
def store(part,*args):
    return box('Kitchen_Dry_Storage',part,*args)
store('Plinth',6.525,6.79,6.085,6.935,.001,.091,dark)
store('Carcass',6.524,6.815,6.06,6.96,.091,2.575)
for i,y in enumerate((6.064,6.513)):
    for j,(a,b) in enumerate(((.096,1.95),(1.956,2.572))):
        store('Door'+str(i)+str(j),6.816,6.838,y,y+.443,a,b)
    yy=6.46+i*.085
    store('Handle'+str(i),6.838,6.86,yy,yy+.014,.92,1.20,metal)
bpy.context.view_layer.update()
for name,group in new.items():
    items[name]=dict(label=name,role='built_in_cabinet',group='Kitchen',level=1,source_url=None,
                     license='project geometry',bounds=bounds(group),scale=[1,1,1],objects=[o.name for o in group])

def outlet(key,source,xyz,angle,face,purpose,detail):
    r = deepcopy(points[source])
    delta = rigid((r['x_m'],r['y_m'],r['height_aff_m']),xyz,angle)
    r.update(id=key,room='Kitchen',x_m=xyz[0],y_m=xyz[1],height_aff_m=xyz[2],
             face=face,purpose=purpose,installation_detail=detail)
    if key!=source:
        r.update(proposed_group='KITCHEN_WORKTOP')
    points[key] = r
    meta = dict(point_id=key,room='Kitchen',wall_face=face,height_above_finished_floor_m=xyz[2],
                purpose=purpose,installation_detail=detail,circuit_group_proposed=r['proposed_group'],
                revision=52,electrical_point=True,device_type='SOCKET',modules=r['modules'])
    for o in [x for x in objs if x.name.startswith(source)]:
        ob = o if key==source else clone_part(o,o.name.replace(source,key))
        ob.matrix_world = delta@o.matrix_world
        for k,v in meta.items(): ob[k]=v
        n=nodes[ob.name]
        n.update(moved(n,delta))
        n['extras'].update(meta)
outlet('E1_008_SOCKET','E1_008_SOCKET',(8.88,3.925392,.22),0,'N','Oven outlet below oven',
       'Proposed lower compartment. Check access and clearance with drawer removed.')
outlet('E1_009_SOCKET','E1_009_SOCKET',(9.15,3.925392,1.65),0,'N','Microwave outlet above microwave',
       'Proposed upper compartment above microwave. Check cable reach and clearance.')
outlet('E1_151_SOCKET','E1_001_SOCKET',(9.54,3.9454,1.14),-90,'N','Coffee counter double outlet',
       'On backsplash. Verify with appliances and electrician.')
outlet('E1_152_SOCKET','E1_001_SOCKET',(9.4846,7.30,1.14),0,'W','Peninsula double outlet on fixed divider',
       'On the end of the fixed partition above worktop. Verify final position with electrician.')
rows=list(points.values())
api.PROJECT = out
configure()
api.PURPOSE_LABELS_UK.update(E1_004_SWITCH='Стеля та резерв',
    E1_013_SOCKET='Під телевізором',E2_032_SOCKET='Під телевізором',
    E1_001_SOCKET='Під вимикачами',E1_024_SWITCH='Пральня',E1_099_SOCKET='Бічний фасад',
    L1_103='Над входом',E1_106_PANEL='Вбудований',E2_146_PANEL='Вбудований',
    E1_019_SWITCH='Стеля та LED',E1_092_SWITCH='Стеля та LED',
    E1_144_SOCKET='Живлення кондиціонера',E2_145_SOCKET='Живлення кондиціонера',
    E2_047_SWITCH='Гардеробна',E1_021_SOCKET='Над базою робота',E1_102_SWITCH='Тераса',
    E1_026_SOCKET='Біля дзеркала',E2_098_SOCKET='Біля дзеркала',E1_147_SWITCH='Бра',
    E2_149_SWITCH='Бра',L1_148='Бра над дзеркалом',L2_150='Бра над дзеркалом')

api.PURPOSE_LABELS_UK.update(E1_007_SOCKET='Холодильник', E1_008_SOCKET='Духовка',
    E1_009_SOCKET='Мікрохвильовка', E1_010_SOCKET='Посудомийка (тимчасово)')
api.PURPOSE_LABELS_UK.update(E1_151_SOCKET='Кавова зона', E1_152_SOCKET='Півострів')
svg = out/'exports/Electrical_Points_Floor_1.svg'
svg.write_bytes((base/svg.name).read_bytes())
report = api.rewrite_electrical_svg(1, rows)
print(report)
assert not report['labels_without_collision_slot']
titles = ElementTree.parse(svg).findall('.//{*}circle/{*}title')
assert {t.text.split(' / ')[0] for t in titles} == {k for k, p in points.items() if p['level']==1}


save('placements',list(items.values()))
save('electrical_points',rows)
views=read('gallery_views')
titles={'Kitchen':'Кухня · колона техніки та кавова зона','Kitchen_Reverse':'Кухня · півострів і шафа для запасів',
        'Living_Dining':'Обідня зона · чотири місця','Kitchen_Pantry_Open':'Обідня зона · шість місць'}
save('gallery_views', [['Living_Guests' if k=='Kitchen_Pantry_Open' else k,titles.get(k,t)] for k,t in views])
scene['interior_revision']='LIBRARY 52.0 U-shaped kitchen and dining'
scene['electrical_revision']=52
bpy.context.view_layer.update()
for k in ('Kitchen_Oven','Kitchen_Microwave','Dining_Table','Dining_Chair_3','Dining_Chair_5','Kitchen_Cutting_Boards'):
    print(k,items[k]['bounds'])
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
api.append_patch(doc,binary,path,1,rows,[],revision=52)
materials={m['name']:i for i,m in enumerate(doc['materials']) if 'name' in m}
for n in doc['nodes']:
    k=n['name']
    if k not in nodes:
        n['extras']=dict(floor=1,level=1,revision=52,viewer_walls=False)
        for prim in doc['meshes'][n['mesh']]['primitives']:
            prim['material']=materials[objs[k].data.materials[0].name]
doc['buffers'][0]['byteLength']=len(binary)
world['extras']['interior_revision']=52
doc,binary,_=api.compact(doc,binary,expected_pivots=0)
assert not any(n['name'].startswith(remove[1:]) or n['name']==remove[0] for n in doc['nodes'])
assert sum('dining_extra' in n.get('extras',{}) for n in doc['nodes'])==2
(out/floor).write_bytes(api.write_glb(doc,binary))
print('STAGED',len(doc['nodes']),len(rows))
