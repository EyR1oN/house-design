"""Blender 4.5, one-time r79 -> r80. Run on the backed-up master; stage output only."""
import bpy
import math
from pathlib import Path
from mathutils import Matrix, Vector

tmp = Path(__file__).resolve().parents[1] / '.local-preview'
assert Path(bpy.data.filepath).resolve() == (tmp/'before80/House_Library_Design.blend').resolve()
scene = bpy.context.scene
objects = bpy.data.objects
old_visibility = []
def enable(layer):
    for obj, key in [(layer, 'exclude'), (layer, 'hide_viewport'), (layer.collection, 'hide_viewport')]:
        if getattr(obj, key):
            old_visibility.append((obj, key))
            setattr(obj, key, False)
    for child in layer.children:
        enable(child)
enable(bpy.context.view_layer.layer_collection)
bpy.context.view_layer.update()
assert not objects.get('LIB_Child_Task_Lamp_Desk')
patch = {1:[], 2:[]}
collections = {}
for f in patch:
    c = bpy.data.collections.new('F · 7.1 · '+str(f))
    scene.collection.children.link(c)
    collections[f] = c

def mm(x,y,z):
    return Vector((x/1000, y/1000, z/1000))

def block(x,X,y,Y,z,Z,mat='F69_oak'):
    return (x,X,y,Y,z,Z,mat)

def build(f, name, label, blocks, motion=None, group=None):
    verts, faces, ids, mats = [], [], [], []
    for x,X,y,Y,z,Z,mat in blocks:
        assert x<X and y<Y and z<Z
        i = len(verts)
        verts.extend(mm(a,b,h+3200*(f-1)) for h in (z,Z) for b in (y,Y) for a in (x,X))
        if mat not in mats:
            mats.append(mat)
        for face in [(0,2,3,1),(4,5,7,6),(0,1,5,4),(3,2,6,7),(0,4,6,2),(1,3,7,5)]:
            faces.append([i+j for j in face])
            ids.append(mats.index(mat))
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts,[],faces)
    for key in mats:
        mesh.materials.append(bpy.data.materials[key])
    uv = mesh.uv_layers.new(name='UVMap')
    for p, idx in zip(mesh.polygons,ids):
        p.material_index = idx
        a,b = [(1,2),(0,2),(0,1)][max(range(3),key=lambda j:abs(p.normal[j]))]
        for k in p.loop_indices:
            v = mesh.vertices[mesh.loops[k].vertex_index].co
            uv.data[k].uv = (v[a],v[b])
    o = objects.new(name,mesh)
    collections[f].objects.link(o)
    o['floor']=o['level']=f
    o['revision']=80
    o['label_uk']=label
    if motion:
        o['cabinet_motion']=motion
    if group:
        o['cabinet_group']=group
    patch[f].append(o)
    return o

def translate(x,y,z):
    return Matrix.Translation(mm(x,y,z))

def copy_lamp(src,name,mat,f):
    obj=objects[src].copy()
    obj.name=name
    collections[f].objects.link(obj)
    obj.matrix_world=mat @ objects[src].matrix_world
    return obj

# Mirror the mounting direction of the stair sconce onto the storage door wall.
assert 'L1_059' not in objects
mount = translate(6490,8875,1560) @ Matrix.Rotation(math.pi,4,'Z') @ translate(-5489.98022,-10700,-2670)
for obj in list(scene.objects):
    n=obj.name
    if n.startswith('LIB_Ground_Flush_Kitchen_'):
        obj.location.y+=.2
    if n=='L1_097' or n.startswith('L1_097_Library_'):
        cp=copy_lamp(n,n.replace('L1_097','L1_059'),mount,1)
        for key,val in dict(point_id='L1_059',level=1,revision=80,room='Stair_storage',
                            circuit_group_proposed='GROUND_LIGHT',wall_face='W',
                            purpose='Wall sconce inside stair storage',height_above_finished_floor_m=1.56).items():
            cp[key]=val
    if n.startswith('LIB_Child_Desk_Books_'):
        obj.location.x-=.1
    if n.startswith('E2_048_SOCKET'):
        obj.location.z+=.65
        obj['height_above_finished_floor_m']=1.
        obj['purpose']='Wardrobe outlet above drawer travel'
    if n.startswith('R9_Tower_Upper_Shelf_'):
        obj.scale.y *= 618/654
    if n.startswith('R11_Side_Vegetable_Back_'):
        obj.location.y-=.009
    if n.startswith('R12_Vanity_Drawer_Back_'):
        obj.location.x+=.004
    if n.startswith('LIB_Laundry_Linen_Slat'):
        obj.location.x-=.004
    if n.startswith('R3_Shower_Hinge') or n in ('R3_Shower_Single_Door','R3_Shower_Door_Handle','R9_Tower_Side_2.652'):
        objects.remove(obj,do_unlink=True)
    if n in ('R3_Shower_Wall_Soap_Shelf','R3_Shower_Linear_Drain'):
        patch[1].append(obj)
    if n=='R3_Shower_Wall_Soap_Shelf':
        obj.location.y-=.139
assert sum(obj.name.startswith('L1_059') for obj in scene.objects)==6
lamp=copy_lamp('LIB_Office_Task_Lamp_1','LIB_Child_Task_Lamp_Desk',
               translate(8065,1820,3967) @ Matrix.Rotation(math.pi,4,'Z') @ translate(-8554,-650,-4001),2)
lamp['task_lens']=[8.065,1.67995,1.09921]
lamp['label_uk']='Лампа на письмовому столі'
lamp['group']='Child_Room'

# Leave the outlet for the network equipment clear inside the entry loft.
loft=objects['LIB_F70_WardrobeCase1']
loft.data=loft.data.copy()
for vert in loft.data.vertices:
    point=loft.matrix_world@vert.co
    if 3.01<point.y<3.30 and 2.1685<point.z<2.431:
        vert.co=loft.matrix_world.inverted()@(point-mm(0,520,0))
patch[1].append(loft)

# A flush reveal on both fronts leaves clearance to the full-height mirror.
for idx in (10,11):
    o=objects['LIB_F74_Closet'+str(idx)]
    o.data=o.data.copy()
    for p in o.data.vertices:
        if (o.matrix_world@p.co).x>6.87:
            p.co.x-=.020
    patch[2].append(o)
build(2,'LIB_Wardrobe_Scribe','Добірна планка гардеробної',
      [block(6874,6909,6460,6478,68,579,'F69_linen')])
# The shower folds into the clear strip along the right wall. Keep the
# inner hinge on the fold line and the recessed pull on the outside face.
for i,(x,X,axis,sign) in enumerate([(5948,6353,6356,1),(5535,5941,5944,-1)]):
    blk=[block(x,X,4807,4815,37,2027,'R3 clear shower glass')]
    metal='F69_bronze'
    for h in (370,1600):
        if i==0:
            blk.extend([block(6326,6369,4815,4827,h,h+56,metal),
                        block(5945,5975,4798,4807,h,h+56,metal)])
        else:
            blk.append(block(5913,5943,4798,4807,h,h+56,metal))
    if i:
        for h in (950,1092):
            blk.append(block(5582,5598,4815,4843,h,h+16,metal))
        blk.append(block(5582,5598,4843,4856,946,1112,metal))
    pane=build(1,'LIB_Shower_Fold_'+str(i),'Складні двері душу',blk,
        [axis/1000,4.821 if i else 4.811,0.,0.,1.,0.,sign*math.radians(86)],'ShowerFold')
    if i:
        pane['fold_parent']='LIB_Shower_Fold_0'
# Cable passage at the rear of the side divider, hidden behind appliances.
build(1,'LIB_Laundry_CableSide','Боковина з проходом кабелів',[
    block(9690,10360,3123,3141,0,1550,'F69_linen'),
    block(9690,10272,3123,3141,1550,1720,'F69_linen'),
    block(9690,10360,3123,3141,1720,2620,'F69_linen')])
# Keep the sink toe kick hollow. A bypass panel exposes the socket at y=5620.
import bmesh
sink=objects['LIB_F69_Sink']
sink.data=sink.data.copy()
bm=bmesh.new()
bm.from_mesh(sink.data)
bmesh.ops.delete(bm,geom=[v for v in bm.verts if all(p.material_index==0 for p in v.link_faces)],context='VERTS')
bm.to_mesh(sink.data)
bm.free()
patch[1].append(sink)
build(1,'LIB_Sink_Base','Опори тумби під мийкою',[
    block(9838,9852,5050,5370,2,94,'F69_dark'),
    block(9860,9900,5060,5100,1,94,'F69_dark'),
    block(9860,9900,5665,5695,1,94,'F69_dark'),
    block(10255,10295,5060,5100,1,94,'F69_dark'),
    block(10255,10295,5665,5695,1,94,'F69_dark')])
build(1,'LIB_Sink_Access','Доступ до розетки посудомийки',[
    block(9818,9833,5360,5693,3,92,'F69_dark'),
    block(9812,9818,5383,5395,21,74,'F69_steel')],[0.,-.308,0.,0.,0.,0.,0.])
for f,y,z in [(1,9490,840),(2,9750,1000)]:
    # Short lidded raceways in the shadow of the screen, clear of the outlets.
    back=6636 if f==1 else 6610
    build(f,'LIB_Media_Duct_'+str(f),'Кабель-канал телевізора',[
        block(back,back+17,y-21,y+21,z,1050 if f==1 else 1104,'F69_ivory')])
for i,(x,X,y,Y) in enumerate([(8790,9430,255,345),(11256,11346,4260,4930),(8210,8295,1220,1800)]):
    h=737 if i==2 else 770
    blocks=[block(x,X,y,Y,h-65,h-61,'F69_dark')]
    for a in ((y,Y-4) if i==0 else (x,X-4)):
        blocks.append(block(x,X,a,a+4,h-61,h-12,'F69_dark') if i==0 else block(a,a+4,y,Y,h-61,h-12,'F69_dark'))
    for t in (0,1):
        a,b=(x+15+t*(X-x-30),y+8) if i==0 else (X-8,y+15+t*(Y-y-30))
        blocks.append(block(a-5,a+5,b-5,b+5,h-61,h,'F69_dark'))
    build(2,'LIB_Desk_Tray_'+str(i),'Лоток для кабелів',blocks)

# Reuse the three library fronts and pulls and give them individual boxes.
# Export only the frame and drawers. The optimised bedding stays in the GLB.
bed='LIB_Child_Single_Bed_'
for obj in list(bpy.data.collections['LIB_Child_Single_Bed'].objects):
    if obj.name.startswith(bed+'Plane.') and not any('.00'+str(i)+'_' in obj.name for i in (4,6,3)):
        patch[2].append(obj)
for i,(a,b,front,handle) in enumerate([(863,1458,4,2),(1458,2052,6,1),(2052,2646,3,3)]):
    key='ChildBed'+str(i+1)
    move=[.385,0.,0.,0.,0.,0.,0.]
    label='Шухляда під ліжком · '+str(i+1)
    box=build(2,'LIB_Child_Box_'+str(i+1),label,[
        block(5960,6482,a+17,b-17,258,270,'F69_case'),
        block(5960,5974,a+17,b-17,270,381),
        block(5974,6482,a+17,a+31,270,381),
        block(5974,6482,b-31,b-17,270,381)],move,key)
    for part in ['Plane.00'+str(front),'handle closet.00'+str(handle)]:
        o=objects[bed+part+'_PREPARED']
        o['cabinet_motion']=move
        o['cabinet_group']=key
        o['label_uk']=label
        patch[2].append(o)
bpy.context.view_layer.update()
# Export temporary geometry with material names only. The merger resolves
# them back to the floor's existing PBR textures.
materials={}
for f,group in patch.items():
    materials[f]={o.name:[o.data.materials[i].name for i in sorted({p.material_index for p in o.data.polygons})] for o in group}
    bpy.ops.object.select_all(action='DESELECT')
    for obj in group:
        obj.hide_set(False)
        obj.select_set(True)
    bpy.ops.export_scene.gltf(filepath=str(tmp/f'fittings80-{f}.glb'),use_selection=True,
        export_extras=True,export_format='GLB',export_materials='PLACEHOLDER',export_texcoords=True)
bpy.ops.object.select_all(action='DESELECT')
for layer,key in reversed(old_visibility):
    setattr(layer,key,True)
import json
(tmp/'materials80.json').write_text(json.dumps(materials))
scene['room_fittings_revision']=80
bpy.ops.wm.save_as_mainfile(filepath=str(tmp/'master80.blend'),relative_remap=False,compress=True)
