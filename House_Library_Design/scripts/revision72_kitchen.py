"""r71 -> r72, only from the backup. Millimetres, XY plan, Z up."""
import bpy, bmesh, json, math
from pathlib import Path
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[2]
TMP = ROOT / '.local-preview'
assert Path(bpy.data.filepath).parent == TMP / 'before72'
scene = bpy.context.scene
assert scene.get('interior_F') == 71
scene['interior_F'] = 72
collection = bpy.data.collections.new('F · Kitchen corner')
scene.collection.children.link(collection)
mats = {m.name[4:]:m for m in bpy.data.materials if m.name.startswith(('F69_','F70_'))}

import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from kitchen_parts import Unit, init, plate
objects, catalog = init(collection, mats, 72)

# Replace the return alone. The original worktop, appliances and moving
# peninsula drawers are the reference planes, not part of this edit.
for name in ('LIB_Kitchen_Peninsula_End','LIB_Kitchen_Peninsula_EndRight',
             'LIB_Kitchen_Peninsula_BlindCorner','LIB_F69_DrainCase',
             'LIB_F69_Drainer','LIB_F69_DrainerRear'):
    bpy.data.objects.remove(scene.objects[name],do_unlink=True)

bar = Unit('bar',0,0,0,0)
face = 6895
for suffix,x,y in [('End',7901,7920),('EndRight',9458,9477)]:
    bar.start('LIB_Kitchen_Peninsula_'+suffix,'Боковина півострова')
    bar.box('oak',x,y,face,7451,94,869,2)
    bar.finish()
bar.start('LIB_Kitchen_Peninsula_BlindCorner','Кут півострова')
bar.box('oak',9477,10386,face,7106,97,866,2)
# Close the return to the hob with a narrow stile flush with the pan drawers.
bar.box('oak',9750,10380,6832,face,97,866,2)
bar.box('dark',9818,10370,6830,6910,1,94)
bar.finish()

drain = Unit('window',9750,5050,450,633)
u=drain
u.start('DrainCase','Кутова секція для посуду')
u.box('dark',5,1095,68,615,1,94)
for x in (0,1092):
    u.box('oak',x,x+18,24,632,94,870,1)
for z in (94,428,852):
    u.box('case',18,1092,25,621,z,z+16,1)
u.box('case',18,1092,621,632,94,870)
u.box('oak',405,1092,0,20,94,870,1)
u.box('oak',485,506,-52,0,97,866,1)
for z in (129,466):
    for x in (22,386):
        u.box('dark',x,x+12,27,609,z-18,z-6,1)
u.finish()


def daily_rack(u,z):
    # Large plates nearest the cook. The 31 mm pitch leaves room for a grip
    # on the rim. Both rows are accessible from above in the first stop.
    for v,r,mat in [(177,128,'milk'),(435,105,'sage')]:
        for pos in (v-64,v+64):
            u.box('steel',39,383,pos-3,pos+3,z+23,z+29)
            for i in range(12):
                u.round('steel',40+i*31,pos,z+73,2.5,96)
        for i in range(11):
            plate(u,mat,55+i*31,v,z+32+math.sqrt(r*r-61*61),r)
    for x in (37,380):
        u.box('steel',x-3,x+3,32,555,z+10,z+27)

for rear in (False,True):
    x=546 if rear else 26
    z=466
    u.start('DrainerRear' if rear else 'Drainer','Сушка для тарілок',
            [0.,.52,0.,0.,0.,0.,0.] if rear else u.slide(590))
    if not rear:u.profile('oak',2,401,428,866)
    u.box('steel',x,x+368,20,568,z,z+10,2)
    for v in (60,449):
        u.box('dark',x+6,x+362,v+55,v+80,z-6,z)
    for s in (x,x+362):
        u.box('steel',s,s+6,22,568,z+10,z+30,1)
    for v in (22,562):
        u.box('steel',x+6,x+362,v,v+6,z+10,z+30,1)
    if rear:
        # Reserve space for infrequently used serving dishes.
        for v in (159,427):
            for i in range(4):
                u.round('milk' if i%2 else 'moss',x+154,v,z+50+i*32,78,80,end=1.55)
            u.round('case',x+310,v,z+84,42,148)
            u.round('case',x+310,v,z+164,44,12)
        for s in (x+5,x+363):
            u.box('bronze',s-3,s+3,24,566,z+94,z+100)
            for v in (28,561):u.box('bronze',s-3,s+3,v-3,v+3,z+25,z+95)
    else:
        daily_rack(u,z)
    u.finish()
    phase=[.34,.68] if rear else [0.,.34]
    shift=[-.555,0.,0.] if rear else [0.,.46,0.]
    objects[-1]['cabinet_group']='LIB_F69_Drainer'
    objects[-1]['cabinet_phase']=phase
    objects[-1]['cabinet_shift']=shift
    catalog[-1].update(group='Drainer',phase=phase,shift=shift)

# The lower drawer and runners retain their r71 geometry. Stop the same
# movement at the first detent until access to reserve storage is requested.
for key in ('Drainer','Bowls'):
    scene.objects['LIB_F69_'+key]['cabinet_stop']=.34

bpy.ops.object.select_all(action='DESELECT')
for ob in objects:ob.select_set(True)
bpy.ops.export_scene.gltf(filepath=str(TMP/'F72.glb'),use_selection=True,export_extras=True,
    export_format='GLB',export_image_format='JPEG',export_jpeg_quality=88,export_yup=True,
    export_texcoords=True,export_materials='EXPORT',export_cameras=False,export_lights=False)
(TMP/'F72.json').write_text(json.dumps(catalog,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
bpy.ops.wm.save_as_mainfile(filepath=str(TMP/'F72.blend'),relative_remap=False,compress=True)
print('Saved',len(objects),'assemblies')
