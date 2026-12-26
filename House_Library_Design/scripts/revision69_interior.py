"""One-time r68 -> F interior. Run on a backup, never on an edited master.
Inputs in .local-preview: art69.png, oak69.png, stone69.png (packed on save).
The local axes of a cabinet are right, depth into cabinet, up. Dimensions in mm.
"""
import json
import math
from pathlib import Path

import bpy
import bmesh
import numpy as np
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[2]
TMP = ROOT / '.local-preview'
HOME = ROOT / 'House_Library_Design'
if Path(bpy.data.filepath).resolve() == (HOME/'House_Library_Design.blend').resolve():
    raise ValueError('Open the r68 working copy')
scene = bpy.context.scene
assert not scene.get('interior_F')
scene['interior_F'] = 69
collection = bpy.data.collections.new('F · Kitchen and living')
scene.collection.children.link(collection)
mats = {}
images = {k:bpy.data.images.load(str(TMP/(k+'69.png'))) for k in ['oak','stone','art','garden']}
# A single tile, tinted for each woven finish.
rng = np.random.default_rng(69)
y,x = np.indices((256,256))
tile = np.clip(.80 + rng.normal(0,.078,x.shape) + .055*np.cos(x*math.pi/2)
               + .048*np.sin(y*math.pi/2) + rng.normal(0,.038,256)[x], .4, 1.)
weave = bpy.data.images.new('F weave',width=256,height=256)
weave.pixels.foreach_set(np.stack([tile,tile,tile,np.ones_like(tile)],axis=2).astype('f').ravel())
images['weave'] = weave
for k,img in images.items():
    img.pack()
    img.filepath = '//textures/F_'+k+'.png'


def material(name, rgb, rough=.68, metal=0, tex=None):
    m = bpy.data.materials.new('F69_'+name)
    mats[name] = m
    m.use_nodes = True
    bs = m.node_tree.nodes.get('Principled BSDF')
    bs.inputs['Base Color'].default_value = (*rgb,1)
    bs.inputs['Roughness'].default_value = rough
    bs.inputs['Metallic'].default_value = metal
    m.diffuse_color = (*rgb,1)
    if tex:
        t = m.node_tree.nodes.new('ShaderNodeTexImage')
        t.image = images[tex]
        m.node_tree.links.new(t.outputs[0],bs.inputs['Base Color'])
        if tex=='weave' and name!='linen':
            mix = m.node_tree.nodes.new('ShaderNodeMixRGB')
            mix.blend_type = 'MULTIPLY'
            mix.inputs[0].default_value = 1
            mix.inputs[2].default_value = (*rgb,1)
            m.node_tree.links.new(t.outputs[0],mix.inputs[1])
            m.node_tree.links.new(mix.outputs[0],bs.inputs['Base Color'])


material('oak',(.61,.36,.19),.54,tex='oak')
material('stone',(.7,.59,.45),.45,tex='stone')
material('garden',(.7,.7,.7),tex='garden')
material('art',(.6,.55,.4),tex='art')
material('linen',(.58,.5,.42),.82,tex='weave')
material('bronze',(.37,.215,.092),.32,.68)
material('steel',(.46,.5,.52),.28,.68)
material('glass',(.014,.018,.022),.19,.34)
material('dark',(.043,.04,.037),.5)
material('case',(.42,.322,.235))
material('milk',(.84,.805,.716),.32)
material('moss',(.228,.245,.112),tex='weave')
material('ivory',(.798,.712,.608))
material('clay',(.533,.245,.122),tex='weave')
material('oat',(.66,.57,.466),tex='weave')
material('rug',(.65,.57,.45),tex='weave')
# Each moving assembly is one mesh. No separate draw call per plate, strip or runner.
axes = {'window':((0,-1,0),(1,0,0)), 'tall':((-1,0,0),(0,-1,0)),
        'bar':((1,0,0),(0,1,0)), 'tv':((0,1,0),(-1,0,0))}
objects = []
catalog = []


class Unit:
    def __init__(self, face, x, y, w, depth):
        self.origin = Vector((x,y,0))
        self.u,self.v = map(Vector,axes[face])
        self.w,self.depth = w,depth

    def point(self,u,v,h):
        return (self.origin+self.u*u+self.v*v+Vector((0,0,h)))*.001

    def start(self,key,title='',motion=None):
        self.key,self.title,self.motion = key,title,motion
        self.bm = bmesh.new()
        self.used = []

    def part(self,mat,result,center,dims,rounding=0,axis=2):
        bm = self.bm
        verts = result['verts']
        for v in verts:
            a,b,c = v.co
            if axis==0:
                a,b,c = c,a,b
            if axis==1:
                a,b,c = b,c,a
            v.co = self.point(*(q+d*t/2 for q,d,t in zip(center,dims,(a,b,c))))
        if mat not in self.used:
            self.used.append(mat)
        edges = {e for v in verts for e in v.link_edges}
        for e in edges:
            for f in e.link_faces:
                f.material_index = self.used.index(mat)
        if rounding:
            bmesh.ops.bevel(bm,geom=list(edges),offset=min(rounding,min(dims)*.33)/1000,
                            segments=2,affect='EDGES',material=self.used.index(mat))

    def box(self,mat,a,b,c,d,h,t,r=0):
        assert b>a and d>c and t>h,(self.key,a,b,c,d,h,t)
        self.part(mat,bmesh.ops.create_cube(self.bm,size=2),
                  ((a+b)/2,(c+d)/2,(h+t)/2),(b-a,d-c,t-h),r)

    def round(self,mat,u,v,h,r,length,axis=2,end=1):
        dims = [r*2]*3
        dims[axis] = length
        self.part(mat,bmesh.ops.create_cone(self.bm,cap_ends=True,segments=28,
                  radius1=1,radius2=end,depth=2),(u,v,h),dims,axis=axis)

    def finish(self):
        name = 'LIB_F69_'+self.key
        me = bpy.data.meshes.new(name)
        for m in self.used:
            me.materials.append(mats[m])
        self.bm.normal_update()
        self.bm.to_mesh(me)
        self.bm.free()
        ob = bpy.data.objects.new(name,me)
        collection.objects.link(ob)
        uv_map(ob)
        ob['level'] = ob['floor'] = 1
        ob['design_status'] = 'PROPOSED_INTERIOR'
        ob['revision'] = 69
        ob['label_uk'] = self.title
        if self.motion:
            ob['cabinet_motion'] = self.motion
        objects.append(ob)
        box = [[round(min(v.co[j] for v in me.vertices),4),round(max(v.co[j] for v in me.vertices),4)] for j in range(3)]
        catalog.append(dict(label=name[4:],name=self.title,bounds=box,motion=self.motion))

    def slide(self,mm):
        return [*map(float,-self.v*(mm*.001)),0.,0.,0.,0.]

    def hinge(self,right,deg=90):
        return [*self.point(self.w-2 if right else 2,0,0),0.,1.,0.,math.radians(deg if right else -deg)]

    def down(self,h,deg=89):
        return [*self.point(0,0,h),self.u.x,0.,-self.u.y,math.radians(deg)]

    def grip(self,x,z,size=155,mat='bronze',vertical=False):
        a,b = (6,size/2) if vertical else (size/2,6)
        self.box(mat,x-a,x+a,-33,-22,z-b,z+b,2)
        for sign in [-1,1]:
            u = x if vertical else x+sign*(a-9)
            h = z+sign*(b-9) if vertical else z
            self.box(mat,u-5,u+5,-22,0,h-5,h+5,1)

    def case(self,key,title,low=94,high=870,base=True,shelves=(),back=True,side=18):
        self.start(key,title)
        w,d = self.w,self.depth
        if base:
            self.box('dark',5,w-5,68,d-10,1,low)
        for x in (0,w-side):
            self.box('oak',x,x+side,24,d,low,high,1)
        for z in [low,*shelves,high-16]:
            self.box('case',side,w-side,25,d-10,z,z+16,1)
        if back:
            self.box('case',side,w-side,d-10,d,low,high)
        self.finish()

    def drawer(self,key,title,a,b,length,fill='',gap=36,mat='oak'):
        w = self.w
        self.start(key,title,self.slide(length))
        self.box(mat,2,w-2,0,21,a,b,2)
        if key.startswith('Media'):
            self.box('dark',w/2-67,w/2+67,-1,0,b-13,b-2,1)
        else:
            self.grip(w/2,b-48,min(w*.44,184))
        bottom = a+gap
        end = length+20
        rim = min(b-22,bottom+125)
        self.box('steel' if fill=='plates' else 'case',26,w-26,22,end,bottom,bottom+12,1)
        for x in (26,w-39):
            self.box('dark',x,x+13,22,end,bottom+12,rim,1)
        self.box('case',39,w-39,end-13,end,bottom+12,rim,1)
        z = bottom+12
        if fill=='plates':
            # Feet, removable tray, two rails and six upright plates
            for x in (48,w-54):
                self.box('steel',x,x+6,40,end-30,z,z+20)
            for y in (122,260):
                self.box('steel',48,w-48,y,y+8,z+19,z+27)
            for x in range(84,370,48):
                self.round('milk',x,194,z+138,121,10,0)
                self.round('milk',x+7,194,z+138,78,5,0)
                for y in (125,259):
                    self.box('steel',x+19,x+23,y,y+5,z+27,z+106,1)
        elif fill=='pans':
            for x,y in [(w*.28,156),(w*.70,294)]:
                self.round('steel',x,y,z+62,107,124)
                self.round('dark',x,y,z+125,98,3)
                self.box('dark',x-130,x+130,y-10,y+10,z+91,z+110,4)
        elif fill=='bowls':
            for i in range(4):
                self.round('milk' if i%2 else 'moss',w/2,190,z+34+i*24,65,68,end=1.58)
        elif fill=='divide':
            for x in range(129,int(w)-90,110):
                self.box('case',x,x+8,23,end-14,z,z+55)
        elif fill=='bins':
            for x in (64,325):
                self.box('dark',x,x+222,62,338,z,z+302,8)
                self.box('moss',x-3,x+225,59,341,z+302,z+319,4)
        self.finish()


def uv_map(ob):
    me = ob.data
    layer = me.uv_layers.active or me.uv_layers.new()
    for face in me.polygons:
        name = me.materials[face.material_index].name
        normal = ob.matrix_world.to_3x3() @ face.normal
        axis = max(range(3),key=lambda i:abs(normal[i]))
        for i in face.loop_indices:
            x,y,z = ob.matrix_world @ me.vertices[me.loops[i].vertex_index].co
            u,v = [(y,z),(x,z),(y,x)][axis]
            if name=='F69_art':
                u,v=(y-9.38)/1.82,(z-1.23)/.91
            elif name=='F69_oak':
                u,v=u/.92,v/2.12
            elif name=='F69_linen':
                u,v=u/.39,v/.39
            elif name=='F69_stone':
                u,v=u/1.4,v/1.4
            layer.data[i].uv=(u,v)

# Fronts at x=9750. Leave the service void and the underside of the sink open.
hob = Unit('window',9750,6830,685,634)
hob.case('HobCase','Тумба під плитою')
for i,(a,b) in enumerate([(97,397),(401,683),(687,866)]):
    hob.drawer('Pan'+str(i),['Каструлі','Сковорідки','Приладдя для готування'][i],a,b,456,['pans','','divide'][i])

sink = Unit('window',9750,5695,645,634)
sink.start('Sink','Тумба під мийкою')
sink.box('dark',0,645,68,615,1,94)
for x in (0,627):
    sink.box('oak',x,x+18,24,620,94,870)
sink.box('case',18,627,25,540,94,110)
sink.box('oak',2,643,0,21,660,866,2)
sink.finish()
sink.drawer('Waste','Сортування відходів',97,656,440,'bins')
drain = Unit('window',9750,5050,450,633)
drain.case('DrainCase','Тумба для посуду')
drain.drawer('Bowls','Миски та контейнери',97,418,400,'bowls')
drain.drawer('Drainer','Сушка для тарілок',422,866,400,'plates')

dw = Unit('window',9750,6145,450,620)
dw.start('DishBody','Посудомийна машина')
dw.box('dark',0,450,76,610,1,95)
dw.box('steel',1,449,52,614,95,139)
dw.box('steel',1,449,52,614,828,858)
dw.box('dark',14,436,590,610,139,828)
for x in (1,435):
    dw.box('steel',x,x+14,52,614,139,828)
for z in [190,507]:
    for y in range(90,575,36):
        dw.box('steel',26,424,y,y+5,z,z+5)
    for x in range(32,425,36):
        dw.box('steel',x,x+5,75,580,z,z+5)
        dw.box('steel',x,x+5,76,81,z,z+103)
    for h in [z+54,z+102]:
        dw.box('steel',25,425,75,81,h,h+5)
for x in range(100,365,42):
    dw.round('milk',x,287,307,112,9,0)
dw.finish()
dw.start('Dishwasher','Посудомийна машина',dw.down(102))
dw.box('oak',2,448,0,20,102,866,2)
dw.box('steel',15,435,20,49,141,825,3)
dw.box('dark',87,296,49,63,600,690,5)
dw.grip(225,811)
dw.finish()

for i,x in enumerate((7922,8692)):
    bar = Unit('bar',x,6895,765,555)
    bar.case('BarCase'+str(i),'Півострів',base=False)
    for j,(a,b) in enumerate([(97,395),(399,687),(691,865)]):
        bar.drawer('Bar%d%d'%(i,j),[['Мала техніка','Сервірування','Столові прибори'],
            ['Запас посуду','Дошки та форми','Кухонне приладдя']][i][j],a,b,455,'divide' if j==2 else '')
coffee = Unit('tall',9696,4565,354,627)
coffee.case('CoffeeCase','Кавова зона',base=False)
for i,(a,b) in enumerate([(99,395),(400,680),(685,866)]):
    coffee.drawer('Coffee'+str(i),['Запаси кави','Горнятка','Чай та фільтри'][i],a,b,400,'divide' if i==2 else '')
coffee.start('CoffeeTray','Кавовий набір')
coffee.round('oak',191,324,915,141,20)
coffee.round('steel',204,322,978,64,106,end=.73)
coffee.round('dark',204,322,1038,39,14)
coffee.round('steel',204,322,1102,50,116,end=1.35)
coffee.round('dark',204,322,1165,15,13)
coffee.box('dark',111,154,308,336,1133,1151,3)
coffee.box('dark',105,121,308,336,1049,1151,4)
coffee.finish()

# Appliance column and full height refrigerator. Two slim sides give a 710 mm opening.
tower = Unit('tall',9338,4608,646,656)
tower.drawer('OvenBase','Дека й форми',100,327,436)
tower.start('Tall','Шафа над мікрохвильовкою',tower.hinge(True,86))
tower.box('linen',3,643,0,21,1460,2872,2)
tower.grip(43,1630,190,vertical=True)
tower.finish()
for key,label,z,h in [('Oven','Духовка',350,600),('MW','Мікрохвильовка',1050,400)]:
    oven = key=='Oven'
    unit = Unit('tall',9316,4628,602,552)
    unit.start(key+'Body',label)
    end = 556 if oven else 463
    top = z+h-(97 if oven else 15)
    unit.box('dark',3,599,48,end,z,z+19)
    unit.box('dark',3,599,48,end,top,z+h)
    unit.box('dark',3,599,end-16,end,z+19,top)
    for x in (4,580):
        unit.box('dark',x,x+18,48,end,z+19,top)
    if oven:
        unit.box('glass',3,599,0,48,top,z+h,3)
        for x in (102,498):
            unit.round('steel',x,-10,z+h-46,26,23,1)
        for x in range(75,555,24):
            unit.box('steel',x,x+4,60,513,z+216,z+220)
        unit.box('steel',20,580,63,71,z+215,z+221)
        unit.round('steel',301,533,z+255,128,16,1)
        unit.round('dark',301,522,z+255,114,12,1)
    else:
        unit.round('steel',299,252,z+31,182,19)
    unit.finish()
    unit.start(key,label,unit.down(z+3) if oven else unit.hinge(False,89))
    unit.box('glass',3,599,0,46,z+4,top-3,3)
    unit.box('dark',41,561,-2,0,z+46,top-46,1)
    unit.box('glass',47,555,-3,-2,z+52,top-52)
    unit.box('steel',3,599,-5,0,z+4,z+20,1)
    if oven:
        unit.grip(301,top-38,506,'steel')
    else:
        unit.grip(547,z+190,210,'steel',True)
    unit.finish()

cold = Unit('tall',8690,4600,740,667)
cold.case('ColdCase','Колона холодильника',high=2875,shelves=[2052,2440],back=False,side=15)
cold.start('ColdLiner','Холодильник')
cold.box('milk',17,723,80,631,110,132)
cold.box('milk',17,723,80,631,2022,2049)
cold.box('milk',17,723,600,633,132,2022)
for x in (17,700):
    cold.box('milk',x,x+23,80,600,132,2022)
for z in (342,551,767,799,1066,1297,1527,1758):
    cold.box('milk',40,700,136,600,z,z+10)
    cold.box('steel',40,700,126,136,z,z+12)
    if z<740:
        cold.box('milk',54,686,120,151,z-170,z-18,5)
        cold.box('steel',65,675,109,120,z-35,z-19,2)
for x in range(140,595,80):
    cold.round('moss',x,297,1373,26,132)
    cold.round('bronze',x,297,1454,15,30)
cold.finish()
for i,(a,b) in enumerate([(96,790),(794,2052),(2056,2872)]):
    cold.start('Cold'+str(i),['Морозильна камера','Холодильник','Шафа над холодильником'][i],cold.hinge(True,86))
    cold.box('oak',2,738,0,21,a,b,2)
    cold.grip(54,[552,1138,2224][i],268 if i<2 else 172,vertical=True)
    if i<2:
        cold.box('milk',38,702,21,46,a+28,b-33,4)
        for z in range(a+88,b-180,352):
            cold.box('milk',56,684,46,110,z,z+11)
            cold.box('steel',56,684,103,111,z+51,z+67)
            for x in (56,675):
                cold.box('milk',x,x+9,46,110,z+11,z+67)
    cold.finish()

pantry = Unit('tv',6838,6060,900,314)
pantry.case('Store','Шафа для запасів',high=2575,shelves=[444,798,1152,1506,1933,2260])
for i in range(2):
    for j,(a,b) in enumerate([(96,1950),(1956,2572)]):
        pantry.start('Store%d%d'%(i,j),'Верхня шафа' if j else 'Шафа для запасів',pantry.hinge(i,86))
        pantry.box('linen' if j else 'oak',i*450+3,i*450+447,0,21,a,b,2)
        pantry.grip(406+88*i,2110 if j else 1060,174,vertical=True)
        pantry.finish()
pantry.start('Jars','Банки для круп')
for z in (460,814,1168,1522):
    for x in range(89,845,139):
        pantry.round('milk' if x%2 else 'moss',x,151,z+93,55,186)
        pantry.round('oak',x,151,z+195,57,18)
pantry.finish()

media = Unit('tv',6900,8825,1650,265)
media.case('Media','Підвісна ТВ-тумба',low=219,high=455,base=False)
media.start('Cap','Верх ТВ-тумби')
media.box('stone',-2,1652,-3,268,455,475,3)
media.finish()
for i in range(3):
    tray = Unit('tv',6900,8825+550*i,550,265)
    tray.drawer('Media'+str(i),'ТВ-тумба · шухляда '+str(i+1),222,452,196)
art = Unit('tv',10399,9380,1820,40)
art.start('Hills','Карпати · пейзаж')
art.box('art',0,1820,0,18,1230,2140)
for x in (-16,1820):
    art.box('oak',x,x+16,-10,39,1214,2156,2)
for z in (1214,2140):
    art.box('oak',0,1820,-10,39,z,z+16,2)
art.finish()

# Use original chairs, upholstery, tabletops, fittings and both boiler fronts.
import sys
sys.path.insert(0,str(ROOT/'automation'))
from interior_finishes import finish, replace, in_room

bpy.context.view_layer.update()
for ob in list(scene.objects):
    if replace(ob.name):
        bpy.data.objects.remove(ob,do_unlink=True)
        continue
    if ob.type!='MESH' or ob.name.startswith('LIB_F69_'):
        continue
    if ob.name.startswith('R_L1_') and any(s.name=='LIBRARY_PBR_Warm_Plaster' for s in ob.material_slots):
        ob.data = ob.data.copy()
        ob.data.materials.append(mats['ivory'])
        for face in ob.data.polygons:
            p = ob.matrix_world @ face.center
            if in_room(p.x,p.y):
                face.material_index = len(ob.data.materials)-1
        continue
    slots = [finish(ob.name,s.name) for s in ob.material_slots]
    if not any(slots):
        continue
    ob.data = ob.data.copy()
    for i,key in enumerate(slots):
        if key:
            ob.data.materials[i] = mats[key]
    if ob.name.startswith(('LIB_Dining_Leaf_', 'LIB_Dining_Console_', 'LIB_Kitchen_', 'R15_', 'Kitchen_', 'R7_TV_', 'LIB_Living_Coffee_Table')):
        uv_map(ob)
    if ob.name in ('R15_Hood_Door_0','R15_Hood_Door_1','R15_Hood_Door_Handle_0','R15_Hood_Door_Handle_1'):
        ob['cabinet_motion'] = Unit('window',10022,7088,896,356).hinge(ob.name.endswith('0'),85)


# Rounded cordless accent and books leave with the console for the guest setting.
decor = Unit('tv',10390,7600,800,280)
decor.start('Accent','Декор консолі')
for i,(z,r,r2) in enumerate(((750,60,78),(787,78,82),(824,82,74),(861,74,42),(898,42,22))):
    decor.round('stone',426,170,z+18.5,r,37,end=r2/r)
decor.round('bronze',426,170,974,11,78)
decor.round('linen',426,170,1064,122,150,end=.72)
decor.box('moss',85,277,57,278,750,779,3)
decor.box('milk',91,272,62,281,779,805,2)
decor.finish()
objects[-1]['dining_stow'] = True

# Wrap a very low-poly, unlit panorama in the viewer only. Not a physical site model.
bpy.ops.mesh.primitive_uv_sphere_add(segments=48,ring_count=24,radius=1)
sky = bpy.context.object
sky.name = 'Walk_Garden'
sky.data.materials.append(mats['garden'])
objects.append(sky)
# Supply shared finish materials to the GLB patcher even if used only by retained pieces.
stub = Unit('tv',0,0,0,0)
stub.start('Palette','Palette')
for i,key in enumerate(mats):
    stub.box(key,i*5,i*5+4,1,4,1,4)
stub.finish()
bpy.ops.object.select_all(action='DESELECT')
for ob in objects:
    ob.select_set(True)
bpy.ops.export_scene.gltf(filepath=str(TMP/'F69.glb'),use_selection=True,export_extras=True,
    export_format='GLB',export_image_format='JPEG',export_jpeg_quality=88,export_yup=True,
    export_texcoords=True,export_materials='EXPORT',export_cameras=False,export_lights=False)
bpy.data.objects.remove(objects.pop(),do_unlink=True)
bpy.data.objects.remove(objects.pop(),do_unlink=True)
catalog.pop()
data = HOME/'data'
(data/'interior_F.json').write_text(json.dumps(catalog,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
images['garden'].use_fake_user = True
bpy.ops.wm.save_as_mainfile(filepath=str(TMP/'F69.blend'),relative_remap=False,compress=True)
print('Saved',len(objects),'interior assemblies')
