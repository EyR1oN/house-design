"""Diagonal corner pull-outs. Input is the archived revision 72 only."""
import bpy
import json
import sys
from pathlib import Path
from math import sqrt
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kitchen_parts import Unit, init, plate

TMP = Path(__file__).resolve().parents[2] / '.local-preview'
scene = bpy.context.scene
assert Path(bpy.data.filepath).parent == TMP / 'before73'
assert scene.get('interior_F') == 72
scene['interior_F'] = 73
collection = bpy.data.collections.new('F · Diagonal kitchen drawers')
scene.collection.children.link(collection)
objects, catalog = init(collection, {m.name[4:]: m for m in bpy.data.materials
                                     if m.name.startswith(('F69_', 'F70_'))}, 73)
removed = ['CoffeeCase', 'Coffee0', 'Coffee1', 'Coffee2', 'DrainCase']
for key in ('Bowls', 'Drainer'):
    removed.extend(key+s for s in ('', 'Rear', 'Track0', 'Track1', 'Track2'))
for name in removed:
    bpy.data.objects.remove(scene.objects['LIB_F69_'+name], do_unlink=True)

# Local u spans the rack. Positive v points into the blind corner.
drawer = Unit('window',9750,4567,482,544)
drawer.u = Vector((-1,-1,0)).normalized()
drawer.v = Vector((1,-1,0)).normalized()
stroke = 780

class Wing(Unit):
    # Equal mitres at the inside joint and at both outside edges. End cuts
    # run parallel to the guides, so the moving V clears the fixed fillers.
    def __init__(self, side, fixed=False):
        super().__init__(side,9750,4567,0,21)
        self.sign = 1 if side=='tall' else -1
        self.fixed = fixed

    def offset(self,a,b):
        if self.fixed and abs(a)>365:return a,b
        return a - self.sign*b, b

def front(base,lo,hi):
    for side,a,b in [('window',-431,0),('tall',0,309)]:
        wing=Wing(side)
        wing.bm,wing.used=base.bm,base.used
        wing.profile('oak',a,b,lo,hi)

def runners(base,z,stage):
    # Four nested slides. Each retains over half its length in the previous
    # stage even at maximum extension.
    for x in (-215,135):
        base.box('steel' if stage%2 else 'dark',x-16+3*stage,x+16-3*stage,
                 46,530,z+7*stage,z+7*stage+7,1)

# Split the stationary case at the inside corner to preserve walkable space.
for side,lo,hi,name in [('window',-483,-436,'DrainCase'),('tall',314,409,'CoffeeCase')]:
    c=Wing(side,True)
    c.start(name,'Кутова тумба для посуду')
    c.box('oak',lo,hi,0,21,97,866,1)
    c.offset=lambda a,b:(a,b)
    if side=='window':
        c.box('dark',-482,60,68,615,1,94)
        c.box('case',-483,-465,24,632,94,870)
        c.box('case',-465,630,616,632,94,870)
        drawer.bm, drawer.used = c.bm, c.used
        for height in (114,442):runners(drawer,height,0)
    else:
        c.box('case',390,409,24,630,96,870)
        c.box('case',-24,390,612,630,96,870)
    for z in (96,424,852):
        c.box('case',-465 if side=='window' else -24,630 if side=='window' else 390,
              24,616 if side=='window' else 612,z,z+16,1)
    c.finish()

def rail_group(key,title,stage,z):
    drawer.start(key+'Track'+str(stage-1),title,drawer.slide(stroke*stage/3))
    runners(drawer,z,stage)
    drawer.finish()
    group(key)

def group(key):
    objects[-1]['cabinet_group']='LIB_F69_'+key
    catalog[-1]['group']=key

def tray(u,z):
    # The floor follows the V of the front, including the two tapered bays.
    for left,right in [(-286,0),(0,196)]:
        verts=[(left,34-abs(left)),(right,34-abs(right)),(right,544),(left,544)]
        rings=[[u.bm.verts.new(u.point(a,b,h)) for a,b in verts] for h in (z,z+10)]
        bot,top=rings
        if 'steel' not in u.used:u.used.append('steel')
        faces=[bot[::-1],top]+[[bot[i-1],bot[i],top[i],top[i-1]] for i in range(4)]
        for f in faces:u.bm.faces.new(f).material_index=u.used.index('steel')
    for x in (-286,190):
        u.box('steel',x,x+6,40-abs(x),544,z+10,z+40,1)
        u.box('bronze',x,x+6,45-abs(x),544,z+94,z+100,2)
        for v in (50-abs(x),535):u.box('bronze',x,x+6,v,v+6,z+37,z+96,1)
    u.box('steel',-280,190,538,544,z+10,z+92,1)

def cup(u,x,y,z,r,mat):
    # Hollow cups with a contrasting rolled rim.
    if mat not in u.used:u.used.append(mat)
    from math import cos,sin,tau
    rings=[]
    for radius,h in [(r*.8,0),(r,92),(r-4,93),(r-5,90),(r*.8-5,6)]:
        rings.append([u.bm.verts.new(u.point(x+radius*cos(tau*i/24),y+radius*sin(tau*i/24),z+h)) for i in range(24)])
    def add(face):u.bm.faces.new(face).material_index=u.used.index(mat)
    add(rings[0][::-1])
    for a,b in zip(rings,rings[1:]):
        for i in range(24):add([a[i-1],a[i],b[i],b[i-1]])
    add(rings[-1])

def dry(u,z):
    # Two banks of 11, with a separate narrow lane for cups.
    for v,r,mat in [(172,124,'milk'),(422,101,'sage')]:
        for pos in (v-60,v+60):
            u.box('steel',-276,42,pos-3,pos+3,z+23,z+29)
            for i in range(12):u.round('steel',-276+i*29,pos,z+73,2.3,96)
        for i in range(11):plate(u,mat,-262+i*29,v,z+32+sqrt(r*r-57*57),r)
    for x in (-274,40):u.box('steel',x-3,x+3,48,528,z+10,z+27)
    for i in range(6):cup(u,119,1+96*i,z+10,42,'milk' if i%2 else 'moss')
    for x,y in [(-222,-102),(-144,-35)]:
        cup(u,x,y,z+10,43,'sage')

def store(u,z):
    for x,v,r in [(-154,144,113),(-154,405,112),(74,161,94),(74,402,94)]:
        for i in range(4):
            u.round('milk' if i%2 else 'sage',x,v,z+54+i*37,r*.63,88,end=1.55)
    for x,y in [(-221,-109),(-125,-42),(122,-9)]:
        u.round('case',x,y,z+88,43,156)
        u.round('bronze',x,y,z+171,44,10)

for key,title,lo,hi,z,fill in [('Drainer','Сушка для тарілок',428,866,442,dry),
                               ('Bowls','Кутова шухляда для посуду',97,423,114,store)]:
    for stage in (1,2,3):rail_group(key,title,stage,z)
    drawer.start(key,title,drawer.slide(stroke))
    front(drawer,lo,hi)
    tray(drawer,z+28)
    fill(drawer,z+28)
    drawer.finish()
    group(key)

bpy.ops.object.select_all(action='DESELECT')
for ob in objects:ob.select_set(True)
bpy.ops.export_scene.gltf(filepath=str(TMP/'F73.glb'),use_selection=True,export_extras=True,
    export_format='GLB',export_image_format='JPEG',export_jpeg_quality=88,export_yup=True,
    export_texcoords=True,export_materials='EXPORT',export_cameras=False,export_lights=False)
(TMP/'F73.json').write_text(json.dumps(dict(rows=catalog,removed=['F69_'+n for n in removed]),ensure_ascii=False,indent=2)+'\n',encoding='utf8')
bpy.ops.wm.save_as_mainfile(filepath=str(TMP/'F73.blend'),relative_remap=False,compress=True)
print('Saved',len(objects),'assemblies')
