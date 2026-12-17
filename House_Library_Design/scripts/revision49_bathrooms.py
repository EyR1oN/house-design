"""Stage revision 49 from a read-only r48 snapshot. All dimensions in metres."""
from copy import deepcopy
from xml.etree import ElementTree
import bmesh
from pathlib import Path
import bpy, json, sys, math
from mathutils import Vector,Matrix
root=Path(__file__).resolve().parents[2]
base=root/'.local-preview/pre-revision49'
bpy.ops.wm.open_mainfile(filepath=str(base/'House_Library_Design.blend'))
scene=bpy.context.scene
objs=bpy.data.objects
old_layer=bpy.context.view_layer.name
def layer(f):
    bpy.context.window.view_layer=scene.view_layers[['Ground_Design','Upper_Design'][f-1]]
    bpy.context.view_layer.update()
layer(2)
layer(1)

sys.path.insert(0,str(root/'automation'))
import update_revision31_electrical as electrical
from update_revision45_services import configure
out=root/'.local-preview/stage49'
(out/'exports').mkdir(parents=True,exist_ok=True)
assert scene['electrical_revision']==48
def read(key):
    return json.loads((base/(key+'.json')).read_text(encoding='utf8'))
items={r['label']:r for r in read('placements')}
points={r['id']:r for r in read('electrical_points')}
plumbing=read('plumbing_fixture_points')
patch={1:[],2:[]}
move={}
duplicates={}
removed=('E1_109_SOCKET','E2_046_SOCKET')
def rigid(src,dst,angle=0,scale=(1,1,1)):
    return (Matrix.Translation(dst) @ Matrix.Rotation(math.radians(angle),4,'Z')
            @ Matrix.Diagonal((*scale,1)) @ Matrix.Translation(-Vector(src)))
def limits(parts):
    corners=[o.matrix_world@Vector(b) for o in parts for b in o.bound_box]
    return [[round(f(c[i] for c in corners),6) for f in (min,max)] for i in range(3)]
def group(name):
    col=bpy.data.collections.new('LIB_'+name)
    scene.collection.children.link(col)
    return col
def placed(label):
    return [objs[n] for n in items[label]['objects']]
def record(label,source,parts,floor,room,scale=(1,1,1)):
    bpy.context.view_layer.update()
    row=items[label]=dict(items[source],label=label,level=floor,group=room,
        objects=[o.name for o in parts],bounds=limits(parts),scale=list(scale))
    return row

# Make a separate 450 mm D-front derivative of the library vanity. Keep the
# library tap, porcelain and plated finish. The rectangular unit remains upstairs.
cy=5.58
vanity='Ground_Compact_Vanity'
col=bpy.data.collections['LIB_'+vanity]
old=placed(vanity)
source=objs['LIB_Ground_Compact_Vanity_Cube.001_PREPARED']
ceramic,chrome=source.data.materials
tap=source.copy()
tap.data=source.data.copy()
tap.name='LIB_Ground_Round_Vanity_Tap'
col.objects.link(tap)
bm=bmesh.new()
bm.from_mesh(tap.data)
# Isolate the original mixer, excluding drawer rails, carcass and overflow.
bmesh.ops.delete(bm,geom=[v for v in bm.verts if (source.matrix_world@v.co).z<.78],context='VERTS')
bm.to_mesh(tap.data)
bm.free()
tap.matrix_world=rigid((5.56765,5.6851,.7816),(5.525,cy,.858),scale=(1.42,1,1.25))@source.matrix_world
parts=[tap]
def finish(name,colour,roughness):
    mat=bpy.data.materials.new(name)
    mat.diffuse_color=(*colour,1)
    mat.use_nodes=True
    bsdf=mat.node_tree.nodes.get('Principled BSDF')
    bsdf.inputs['Base Color'].default_value=mat.diffuse_color
    bsdf.inputs['Roughness'].default_value=roughness
    return mat
oak=finish('R49 Honey ash',(.42,.24,.13),.47)
shadow=finish('R49 Recessed pull',(.087,.045,.026),.58)
drain=finish('R49 Drain collar',(.035,.032,.03),.34)
tau=math.tau
N=256
def rim(x,dx,dy,z,back=False,reed=0):
    pts=[]
    for i in range(N):
        t=tau*i/N
        u,v=math.cos(t),math.sin(t)
        if back and u<0:
            # Soft rear corners and a broad flat ledge for soap and tap.
            a=math.copysign(abs(u)**.16,u)
            b=math.copysign(abs(v)**.16,v) if abs(v)>1e-8 else 0
            pts.append((x+(x-5.492)*a,cy+dy*b,z))
        else:
            ripple=reed*(math.cos(96*t)-1)*.5
            pts.append((x+(dx+ripple)*u,cy+(dy+ripple)*v,z))
    return pts
def lathe(name,rings,material,close=False):
    mesh=bpy.data.meshes.new('R49 '+name)
    faces=[]
    for j in range(len(rings)-1+int(close)):
        a=j*N
        b=((j+1)%len(rings))*N
        for i in range(N):
            k=(i+1)%N
            faces.append((a+i,a+k,b+k,b+i))
    if not close:
        faces += [tuple(reversed(range(N))),tuple(range((len(rings)-1)*N,len(rings)*N))]
    mesh.from_pydata([p for ring in rings for p in ring],[],faces)
    mesh.materials.append(material)
    for f in mesh.polygons:
        f.use_smooth=len(f.vertices)==4
    mesh.update()
    obj=bpy.data.objects.new('LIB_Ground_Round_Vanity_'+name,mesh)
    col.objects.link(obj)
    for k,v in source.items():
        obj[k]=v
    obj['source_object_name']='Round basin 450 / '+name
    parts.append(obj)
def outer(z,bevel=0):
    return rim(5.585,.205-bevel,.225-bevel,z,True)
def bowl(z,dx,dy):
    return rim(5.652,dx,dy,z)
lathe('Ceramic',[outer(.746,.013),outer(.749,.006),outer(.755,.001),outer(.76),
    outer(.85),outer(.857,.002),outer(.86,.006),bowl(.86,.111,.187),
    bowl(.858,.106,.182),bowl(.853,.103,.179),bowl(.818,.098,.173),
    bowl(.800,.088,.161),bowl(.785,.071,.138),bowl(.774,.039,.086),
    bowl(.77,.022,.022),bowl(.753,.022,.022)],ceramic,True)
lathe('Drain',[bowl(.751,.0222,.0222),bowl(.771,.0222,.0222)],drain)
lathe('Stopper',[bowl(.771,.018,.018),bowl(.773,.018,.018),bowl(.774,.016,.016)],chrome)
def face(z,b=0,reed=0):
    return rim(5.585,.189-b,.210-b,z,True,reed)
for j,(lo,hi) in enumerate(((.390,.545),(.565,.728))):
    lathe('Drawer_'+str(j+1),[face(lo,.005),face(lo+.004,0,.003),
          face(hi-.004,0,.003),face(hi,.005)],oak)
for j,(lo,hi) in enumerate(((.545,.565),(.728,.746))):
    lathe('Grip_'+str(j+1),[face(lo,.013),face(hi,.013)],shadow)
for o in old:
    objs.remove(o,do_unlink=True)
row=record(vanity,vanity,parts,1,'WC')
row['variant']='Round 450, custom ceramic bowl and fluted ash cabinet with library mixer'
patch[1].extend(parts)
for point in plumbing:
    if point['id']=='P1_BASIN_WATER_DRAIN':
        point['y_m']=cy

# Check the entire swept arc against the rounded front and both curved corners.
hinge=Vector(objs['R3_Shower_Single_Door']['hinge_location']).xy
radius=max(((objs['R3_Shower_Single_Door'].matrix_world@Vector(c)).xy-hinge).length
           for c in objs['R3_Shower_Single_Door'].bound_box)
gap=min(((o.matrix_world@v.co).xy-hinge).length for o in parts for v in o.data.vertices)-radius
print('SHOWER SWING GAP',gap,'TOILET GAP',items['Ground_Toilet']['bounds'][1][0]-row['bounds'][1][1])
assert gap>.02

def shift(label,transform):
    parts=placed(label)
    for o in parts:
        o.matrix_world=transform@o.matrix_world
    move['LIB_'+label]=transform
    bpy.context.view_layer.update()
    items[label]['bounds']=limits(parts)
shift('Ground_Vanity_Mirror',rigid((5.515,5.69,1.48),(5.498,cy,1.48),scale=(1,.45/.51,1)))
items['Ground_Vanity_Mirror']['scale'][1]*=.45/.51
shift('Ground_Vanity_Soap',rigid((5.55,5.89,.785),(5.531,cy+.145,.860)))
# Fit a second copy of the bathroom ladder and towel to the pier beside the entrance.
rail=rigid((8.96,5.502,3.82),(6.39,5.93,.855),90,(.36/.38,.94,.92/1.04))
for suffix in ['Towel_Radiator','Hanging_Towel']:
    label='Ground_Shower_'+suffix
    src='Upper_Bath_'+suffix
    collection=group(label)
    fittings=[]
    for master in placed(src):
        obj=master.copy()
        collection.objects.link(obj)
        obj.name=master.name.replace('Upper_Bath','Ground_Shower')
        obj.matrix_world=rail@master.matrix_world
        obj['level']=1
        fittings.append(obj)
    row=record(label,src,fittings,1,'WC',fittings[0].scale)
    patch[1].extend(fittings)
    print(label,row['bounds'])
    assert row['bounds'][1][0]>items['Door_L1_WC_DOOR']['bounds'][1][1]+.05
    assert row['bounds'][0][0]>6.29
    assert row['bounds'][1][1]<6.25

def pieces(key):
    return [o for o in scene.objects if o.name==key or o.name.startswith(key+'_')]
for key in removed:
    points.pop(key)
    for o in pieces(key):
        objs.remove(o,do_unlink=True)
def update_metadata(props,row):
    props.update(point_id=row['id'],electrical_point=True,room=row['room'],wall_face=row['face'],
        height_above_finished_floor_m=row['height_aff_m'],purpose=row['purpose'],device_type=row['type'],
        modules=row['modules'],level=row['level'],circuit_group_proposed=row['proposed_group'],revision=49)
    if row.get('controls'):
        props['controls']=row['controls']
def set_props(o,row):
    props={}
    update_metadata(props,row)
    for k,v in props.items():
        o[k]=v
def fixture(src,key,pos,angle,face,room,purpose,group_id,**extra):
    ref=points[src]
    floor=ref['level']
    row=points[key]=dict(id=key,level=floor,room=room,face=face,type=ref['type'],modules=1,
        x_m=pos[0],y_m=pos[1],height_aff_m=pos[2],purpose=purpose,
        proposed_group=group_id,status='PROPOSED_NOT_AS_BUILT',**extra)
    transform=rigid((ref['x_m'],ref['y_m'],ref['height_aff_m']),pos,angle)
    for o in pieces(src):
        cp=o.copy()
        o.users_collection[0].objects.link(cp)
        cp.name=o.name.replace(src,key)
        for k in ('control_pair','control_pair_with','control_type'):
            cp.pop(k,None)
        cp.matrix_world=transform@o.matrix_world
        set_props(cp,row)
        duplicates[cp.name]=(o.name,key,transform)
    return row
def socket(key,x,y):
    row=points[key]
    transform=rigid((row['x_m'],row['y_m'],0),(x,y,0))
    row.update(x_m=x,y_m=y)
    for o in pieces(key):
        o.matrix_world=transform@o.matrix_world
        move[o.name]=transform
        set_props(o,row)
socket('E1_026_SOCKET',5.49548,5.90)
fixture('E1_094_SWITCH','E1_147_SWITCH',(5.49548,5.980,1.12),90,'E','Ground_WC',
        'Independent shower mirror sconce','GROUND_MIRROR',controls='L1_148')
fixture('L1_097','L1_148',(5.49,cy,2.09),0,'E','Ground_WC','Sconce above shower mirror','GROUND_MIRROR')
record('Ground_Shower_Mirror_Sconce','Stairs_Lower_Wall_Sconce',pieces('L1_148'),1,'Ground_WC',
       items['Stairs_Lower_Wall_Sconce']['scale'])
layer(2)
socket('E2_098_SOCKET',9.29,5.50)
points['E2_098_SOCKET']['purpose']='Accessible grooming outlet beside the upper bathroom mirror'
for obj in pieces('E2_098_SOCKET'):
    set_props(obj,points['E2_098_SOCKET'])
fixture('E2_047_SWITCH','E2_149_SWITCH',(9.21,5.50,1.12),90,'N','Upper_Bath',
        'Independent bathroom mirror sconce','UPPER_MIRROR',controls='L2_150')
fixture('L2_096','L2_150',(9.75,5.480,2.20),90,'N','Upper_Bath','Sconce above upper bathroom mirror','UPPER_MIRROR')
record('Upper_Bath_Mirror_Sconce','Stairs_Wall_Sconce',pieces('L2_150'),2,'Upper_Bath',
       items['Stairs_Wall_Sconce']['scale'])
for key in ['L1_148','L2_150']:
    print(key,limits(pieces(key)))
scene['electrical_revision']=49
scene['interior_revision']='LIBRARY 49.0 compact rounded basin and bathroom fittings'
bpy.context.window.view_layer=scene.view_layers[old_layer]
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(out/'House_Library_Design.blend'),compress=True,relative_remap=False)

# Use the existing viewer materials, particularly glass and unlit bulbs.
axes=Matrix(((1,0,0,0),(0,0,1,0),(0,-1,0,0),(0,0,0,1)))
from mathutils import Quaternion
def transform_node(n,delta):
    x,y,z,w=n.get('rotation',[0,0,0,1])
    before=Matrix.LocRotScale(Vector(n.get('translation',[0,0,0])),Quaternion((w,x,y,z)),
                              Vector(n.get('scale',[1,1,1])))
    pos,rot,scale=(axes@delta@axes.transposed()@before).decompose()
    n.update(translation=list(pos),rotation=[rot.x,rot.y,rot.z,rot.w],scale=list(scale))
electrical.PROJECT=out
configure()
electrical.PURPOSE_LABELS_UK.update(E1_004_SWITCH='Стеля та резерв',
    E1_013_SOCKET='Під телевізором',E2_032_SOCKET='Під телевізором',
    E1_001_SOCKET='Під вимикачами',E1_024_SWITCH='Пральня',E1_099_SOCKET='Бічний фасад',
    L1_103='Над входом',E1_106_PANEL='Вбудований',E2_146_PANEL='Вбудований',
    E1_019_SWITCH='Стеля та LED',E1_092_SWITCH='Стеля та LED',
    E1_144_SOCKET='Живлення кондиціонера',E2_145_SOCKET='Живлення кондиціонера',
    E2_047_SWITCH='Гардеробна',E1_021_SOCKET='Над базою робота',E1_102_SWITCH='Тераса',
    E1_026_SOCKET='Біля дзеркала',E2_098_SOCKET='Біля дзеркала',E1_147_SWITCH='Бра',
    E2_149_SWITCH='Бра',L1_148='Бра над дзеркалом',L2_150='Бра над дзеркалом')
seen=set()
for floor in (1,2):
    layer(floor)
    name=f'House_Floor_{floor}.glb'
    doc,binary=electrical.read_glb((base/name).read_bytes())
    binary=bytearray(binary)
    world=doc['scenes'][doc.get('scene',0)]
    world['extras']['electrical_revision']=49
    discard=removed+('LIB_Ground_Compact_Vanity',)
    world['nodes']=[i for i in world['nodes'] if not doc['nodes'][i]['name'].startswith(discard)]
    nodes={n['name']:n for n in doc['nodes']}
    for key,delta in move.items():
        if key in nodes:
            n=nodes[key]
            transform_node(n,delta)
            if key.startswith('E'):
                update_metadata(n['extras'],points[key.split('_hole')[0]])
            seen.add(key)
    for key,(src,base_id,delta) in duplicates.items():
        if points[base_id]['level']!=floor:
            continue
        n=deepcopy(nodes[src])
        n['name']=key
        transform_node(n,delta)
        for k in ('control_pair','control_pair_with','control_type'):
            n['extras'].pop(k,None)
        update_metadata(n['extras'],points[base_id])
        world['nodes'].append(len(doc['nodes']))
        doc['nodes'].append(n)
        seen.add(key)
    if patch[floor]:
        bpy.ops.object.select_all(action='DESELECT')
        for obj in patch[floor]:
            assert obj.visible_get(),obj.name
            obj.select_set(True)
        path=out/'fittings.glb'
        bpy.ops.export_scene.gltf(filepath=str(path),use_selection=True,export_format='GLB',
            export_extras=True,export_apply=True,export_cameras=False,export_lights=False)
        electrical.append_patch(doc,binary,path,floor,list(points.values()),[],revision=49)
    doc['buffers'][0]['byteLength']=len(binary)
    doc,binary,_=electrical.compact(doc,binary,expected_pivots=20 if floor==1 else 0)
    assert not any(n['name'].startswith(discard) for n in doc['nodes'])
    (out/name).write_bytes(electrical.write_glb(doc,binary))
    svg=out/f'exports/Electrical_Points_Floor_{floor}.svg'
    svg.write_bytes((base/svg.name).read_bytes())
    report=electrical.rewrite_electrical_svg(floor,list(points.values()))
    print(report)
    titles=ElementTree.parse(svg).findall('.//{*}circle/{*}title')
    assert {t.text.split(' / ')[0] for t in titles}=={k for k,r in points.items() if r['level']==floor}
assert seen==set(move)|set(duplicates)
for key,records in [('electrical_points',list(points.values())),('placements',list(items.values())),
                    ('plumbing_fixture_points',plumbing)]:
    (out/(key+'.json')).write_bytes((json.dumps(records,ensure_ascii=False,indent=2)+'\n').encode('utf8'))
