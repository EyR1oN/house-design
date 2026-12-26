"""Build the r71 first floor from a copy of the r70 Blender master."""
import bpy, bmesh, math, sys, json
from pathlib import Path
from mathutils import Vector
ROOT = Path(__file__).resolve().parents[2]
TMP = ROOT / '.local-preview'
sys.path.insert(0,str(ROOT/'automation'))
from fittings71 import replaced, IGNITION
assert Path(bpy.data.filepath).parent.name=='before71'
scene=bpy.context.scene
assert scene.get('interior_F')==70
scene['interior_F']=71
collection=bpy.data.collections.new('F · Fittings')
scene.collection.children.link(collection)
mats={m.name[4:]:m for m in bpy.data.materials if m.name.startswith(('F69_','F70_'))}
old={}
for ob in list(scene.objects):
    if ob.name=='E1_011_HOB_CONNECTION':
        ob['purpose']=IGNITION
    if replaced(ob.name):
        old[ob.name]={k:v.to_list() if hasattr(v,'to_list') else v for k,v in ob.items()}
        bpy.data.objects.remove(ob,do_unlink=True)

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
        name = self.key if self.key.startswith(('R15_','LIB_')) else 'LIB_F69_'+self.key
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
        ob['revision'] = 71
        ob['label_uk'] = self.title
        if self.motion:
            ob['cabinet_motion'] = self.motion
        objects.append(ob)
        box = [[round(min(v.co[j] for v in me.vertices),4),round(max(v.co[j] for v in me.vertices),4)] for j in range(3)]
        catalog.append(dict(label=name.removeprefix("LIB_"),name=self.title,bounds=box,motion=self.motion))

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

    def profile(self,mat,a,b,h,t,upper=False):
        # A hooked edge and a 27 mm finger channel entirely behind the face.
        # Reverse at high cabinets so the grip stays within reach.
        def section(m,y0,y1,z0,z1,r=1):
            low,high=(h+z0,h+z1) if upper else (t-z1,t-z0)
            self.box(m,a,b,y0,y1,low,high,r)
        section(mat,0,21,42,t-h,2)
        section(mat,0,8,26,42,2)
        section('bronze',8,11,27,42,1)
        section('bronze',11,21,39,42)
        section('bronze',18,21,0,39)
        section('bronze',2,18,0,3)
    def drawer(self,key,title,a,b,length,fill='',gap=36,mat='oak'):
        w = self.w
        self.start(key,title,self.slide(length))
        self.profile(mat,2,w-2,a,b)
        bottom = a+gap
        end = length+20
        rim = min(b-22,bottom+125)
        self.box('case',26,w-26,22,end,bottom,bottom+12,1)
        for x in (26,w-39):
            self.box('dark',x,x+13,22,end,bottom+12,rim,1)
        self.box('case',39,w-39,end-13,end,bottom+12,rim,1)
        z = bottom+12
        if fill=='pans':
            for x,y in [(w*.28,156),(w*.70,294)]:
                self.round('steel',x,y,z+62,107,124)
                self.round('dark',x,y,z+125,98,3)
                self.box('dark',x-130,x+130,y-10,y+10,z+91,z+110,4)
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


hob = Unit('window',9750,6830,685,634)
hob.start('HobCase','Тумба під газовою поверхнею')
hob.box('dark',5,680,68,615,1,94)
for x in (0,667):hob.box('oak',x,x+18,24,625,94,870,1)
hob.box('case',18,667,25,615,94,110)
hob.finish()
for i,(a,b) in enumerate([(97,397),(401,683),(687,866)]):
    hob.drawer('Pan'+str(i),['Каструлі','Сковорідки','Приладдя для готування'][i],a,b,384 if i==2 else 456,['pans','','divide'][i])

sink = Unit('window',9750,5695,645,634)
sink.drawer('Waste','Сортування відходів',97,656,440,'bins')
dw = Unit('window',9750,6145,450,620)
dw.start('Dishwasher','Посудомийна машина',dw.down(102))
dw.profile('oak',2,448,102,866)
dw.box('steel',15,435,20,49,141,825,3)
dw.box('dark',87,296,49,63,600,690,5)

dw.finish()

for i,x in enumerate((7922,8692)):
    bar = Unit('bar',x,6895,765,555)

    for j,(a,b) in enumerate([(97,395),(399,687),(691,865)]):
        bar.drawer('Bar%d%d'%(i,j),[['Мала техніка','Сервірування','Столові прибори'],
            ['Запас посуду','Дошки та форми','Кухонне приладдя']][i][j],a,b,455,'divide' if j==2 else '')
coffee = Unit('tall',9696,4565,354,627)

for i,(a,b) in enumerate([(99,395),(400,680),(685,866)]):
    coffee.drawer('Coffee'+str(i),['Запаси кави','Горнятка','Чай та фільтри'][i],a,b,400,'divide' if i==2 else '')
tower = Unit('tall',9338,4608,646,656)
tower.drawer('OvenBase','Дека й форми',100,327,436)
tower.start('Tall','Шафа над мікрохвильовкою',tower.hinge(True,86))
tower.profile('linen',3,643,1460,2872,True)
tower.finish()
for key,label,z,h in [('Oven','Духовка',350,600),('MW','Мікрохвильовка',1050,400)]:
    oven = key=='Oven'
    unit = Unit('tall',9316,4628,602,552)
    top = z+h-(97 if oven else 15)
    unit.start(key,label,unit.down(z+3) if oven else unit.hinge(False,89))
    unit.profile('glass',3,599,z+4,top-3)
    unit.box('glass',3,599,21,46,z+4,top-3,3)
    unit.box('dark',41,561,-2,0,z+46,top-46,1)
    unit.box('glass',47,555,-3,-2,z+52,top-52)
    unit.box('steel',3,599,-5,0,z+4,z+20,1)
    unit.finish()
cold = Unit('tall',8690,4600,740,667)
for i,(a,b) in enumerate([(96,790),(794,2052),(2056,2872)]):
    cold.start('Cold'+str(i),['Морозильна камера','Холодильник','Шафа над холодильником'][i],cold.hinge(True,86))
    cold.profile('oak',2,738,a,b,i>0)
    if i<2:
        cold.box('milk',38,702,21,46,a+28,b-33,4)
        for z in range(a+88,b-180,352):
            cold.box('milk',56,684,46,110,z,z+11)
            cold.box('steel',56,684,103,111,z+51,z+67)
            for x in (56,675):
                cold.box('milk',x,x+9,46,110,z+11,z+67)
    cold.finish()

pantry = Unit('tv',6838,6060,900,314)
for i in range(2):
    for j,(a,b) in enumerate([(96,1950),(1956,2572)]):
        pantry.start('Store%d%d'%(i,j),'Верхня шафа' if j else 'Шафа для запасів',pantry.hinge(i,86))
        pantry.profile('linen' if j else 'oak',i*450+3,i*450+447,a,b,j==1)
        pantry.finish()
# Two independent levels. The front basket clears the entire mouth before
# the second basket moves sideways into the vacated space, even in reverse.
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
u.box('oak',450,509,-52,0,94,870,1)
for z in (129,466):
    for x in (22,386):
        u.box('dark',x,x+12,27,609,z-18,z-6,1)
u.finish()

for key,title,a,b,z in [('Bowls','Нижні кошики для посуду',97,423,129),
                        ('Drainer','Сушка для тарілок',428,866,466)]:
    # Telescoping longitudinal rails and transverse carriage under the first
    # basket. Their nested stages retract in reverse order on closing.
    for stage in range(3):
        u.start(key+'Track'+str(stage),title,u.slide(295 if stage==0 else 590))
        if stage==0:
            for x in (34,374):u.box('steel',x,x+12,28,609,z-18,z-6,1)
        elif stage==1:
            for x in (46,362):u.box('dark',x,x+12,29,610,z-18,z-6,1)
            for v in (60,449):u.box('steel',42,376,v,v+29,z-6,z-1,1)
        else:
            for v in (60,449):u.box('bronze',37,385,v+29,v+55,z-6,z,1)
        u.finish()
        objects[-1]['cabinet_group']='LIB_F69_'+key
        objects[-1]['cabinet_phase']=[0.,.34]
        catalog[-1].update(group=key,phase=[0.,.34])
        if stage==2:
            objects[-1]['cabinet_shift']=[0.,.23,0.]
            catalog[-1]['shift']=[0.,.23,0.]
    for rear in (False,True):
        start=546 if rear else 26
        u.start(key+('Rear' if rear else ''),title,
                [0.,.52,0.,0.,0.,0.,0.] if rear else u.slide(590))
        if not rear:
            u.profile('oak',2,401,a,b)
        x=start
        # Trays with raised edges and two sets of shallow runners.
        u.box('steel',x,x+368,20,568,z,z+10,2)
        for v in (60,449):
            u.box('dark',x+6,x+362,v+55,v+80,z-6,z,1)
        for s in (x,x+362):
            u.box('steel',s,s+6,22,568,z+10,z+30,1)
            u.box('bronze',s,s+6,22,568,z+84,z+91,2)
            for v in (26,557):
                u.box('bronze',s,s+6,v,v+5,z+30,z+84)
        for v in (22,562):
            u.box('steel',x+6,x+362,v,v+6,z+10,z+30)
        if key=='Drainer':
            for s in (x+68,x+221):
                u.box('steel',s,s+6,32,556,z+24,z+32)
                for v in range(52,550,44):
                    u.box('steel',s,s+5,v,v+5,z+31,z+111,1)
            for v in range(74,549,44):
                r=119 if not rear else 95
                u.round('milk' if not rear else 'sage',x+146,v,z+r+12,r,10,1)
                u.round('milk',x+146,v+7,z+r+12,r*.69,5,1)
            for v in range(86,540,112):
                u.round('case' if rear else 'steel',x+312,v,z+67,40,110,end=.83)
        else:
            for v in (168,419):
                for i in range(4):
                    u.round('milk' if i%2 else 'moss',x+184,v,z+46+i*30,69,71,end=1.56)
        u.finish()
        objects[-1]['cabinet_group']='LIB_F69_'+key
        # Move the front tray to the sink side. The other one follows
        # on its own runners. No need to reach behind the front plates.
        phase=[.34,.68] if rear else [0.,.34]
        shift=[-.555,0.,0.] if rear else [0.,.46,0.]
        objects[-1]['cabinet_phase']=phase
        objects[-1]['cabinet_shift']=shift
        catalog[-1].update(group=key,phase=phase,shift=shift)

# Flush upper fronts, with existing hinge pivots retained.
for i in (0,1):
    key='R15_Hood_Door_'+str(i)
    u=Unit('window',10022,6634+i*454,442,18)
    u.start(key,'Шафа витяжки',old[key].get('cabinet_motion',
            [10.022,7.086 if i else 6.194,0.,0.,1.,0.,math.radians(-85 if i else 85)]))
    u.profile('linen',0,442,1914,2875,True)
    u.finish()
    objects[-1]['cabinet_group']='Hood'+str(i)
    key='LIB_Kitchen_Boiler_Front_'+str(i)
    u=Unit('tall',9859+i*501,4606,494,21)
    u.start(key,'Шафа котла')
    u.profile('linen',0,494,1356,2872,True)
    u.finish()
    objects[-1]['boiler_hinge']=[9.365 if not i else 10.36,0.,-4.585,math.pi/2 if not i else -math.pi/2]

# The gas fitting is a schematic appliance inlet, not a routing proposal.
u=hob
u.start('LIB_Kitchen_Hob','Газова поверхня · 4 конфорки')
u.box('glass',45,635,60,550,911,924,6)
u.box('dark',61,619,77,533,870,911,5)
for x,v,r in [(205,203,50),(477,203,34),(205,423,39),(477,423,45)]:
    u.round('dark',x,v,927,r+23,7)
    u.round('steel',x,v,937,r,14)
    u.round('dark',x,v,946,r+4,6)
    for s in (-1,1):
        L=103
        u.box('dark',x-107,x+107,v+s*L-5,v+s*L+5,924,939,2)
        u.box('dark',x+s*L-5,x+s*L+5,v-99,v+99,924,939,2)
        u.box('dark',x-6,x+6,min(v+s*38,v+s*107),max(v+s*38,v+s*107),938,963,2)
        u.box('dark',min(x+s*38,x+s*107),max(x+s*38,x+s*107),v-6,v+6,938,963,2)
for x in (269,317,365,413):
    u.round('steel',x,79,935,16,23)
    u.box('dark',x-4,x+4,65,93,945,953,2)
u.finish()
u.start('GasInlet','Умовний ввід газу · місце уточнити')
u.round('bronze',148,507,799,13,143)
for z in (738,759,855):
    u.round('bronze',148,507,z,21,12)
u.round('dark',148,507,724,14,12)
u.finish()
objects[-1]['design_status']='PROPOSED_ONLY'
# Open cloak bay on the left and a 1+2 hinged bank beside the entrance.
for i,y in enumerate((270,2415)):
    w=1250 if i else 1205
    u=Unit('tv',6080,y,w,580)
    u.start('LIB_F70_WardrobeCase'+str(i),'Шафа для одягу' if i else 'Ніша для верхнього одягу та взуття')
    u.box('dark',12,w-12,54,569,2,82)
    for x in (0,w-18):u.box('oak',x,x+18,20,579,82,2875,1)
    u.box('oak',18,w-18,568,579,82,2150 if i else 2875)
    for z in (82,2150,2857):u.box('oak',18,w-18,20,568,z,z+18,1)
    if i:
        # One full-depth partition supports the centre hinge. Do not
        # divide the network service bay above the wardrobe.
        d=w/3
        u.box('oak',d-9,d+9,20,568,100,2150)
        for z in (390,725,1060,1395,1730):
            u.box('oak',18,d-9,26,562,z,z+18,1)
        u.box('oak',d+9,w-18,26,562,390,408,1)
        u.round('bronze',(w+d-9)/2,290,1910,14,w-d-27,0)
        for x in (d+23,w-32):
            u.round('bronze',x,290,1910,23,27,0)
        for x in (602,897):
            u.box('oat',x,x+270,80,523,2169,2410,8)
            u.box('case',x-4,x+274,76,527,2405,2430,3)
            u.box('bronze',x+88,x+182,75,81,2270,2302,1)
    else:
        # Two open shoe tiers next to an unbroken 492 mm tall boot bay.
        u.box('stone',19,w-19,34,566,100,116,2)
        u.box('oak',18,w-18,20,566,608,632,2)
        u.box('oak',526,544,22,566,116,608,1)
        for v in range(70,548,52):
            u.box('oak',544,w-18,v,v+34,339,360,2)
        for x in (550,w-30):
            u.box('bronze',x,x+9,70,573,319,339)
        u.box('sage',18,w-18,361,568,632,2030)
        for x in range(32,w-29,42):
            u.box('oak',x,x+30,343,361,633,2029,2)
        for j,x in enumerate((131,319,507,695,883,1071)):
            h=1800 if j%2==0 else 1605
            u.round('bronze',x,286,h,12,128,1)
            u.round('bronze',x,220,h,30,16,1)
        u.box('oak',18,w-18,32,567,2030,2052)
        u.round('bronze',w/2,169,1987,12,w-36,0)
    u.finish()
    for top in ([False,True] if i else [True]):
        count=2 if top else 3
        for side in range(count):
            a,b=w*side/count,w*(side+1)/count
            right=side==count-1
            pivot=u.point(b-3 if right else a+3,0,0)
            key=('LIB_F70_Loft' if top else 'LIB_F70_Wardrobe')+str(i)+str(side)
            title=('Доступ до мережевої шафи' if i and not side else 'Антресоль') if top else ('Полиці' if not side else 'Шафа для одягу')
            u.start(key,title,[*pivot,0.,1.,0.,math.radians(87 if right else -87)])
            if top:
                u.profile('linen',a+3,b-3,2162,2873,True)
            else:
                u.box('linen',a+3,b-3,0,18,84,2156,2)
                # Recessed pulls leave clearance beside the mirror drawers.
                x=a+36 if right else b-36
                u.box('bronze',x-9,x+9,-2,0,853,1347,1)
            u.finish()
# Compact D-shaped ceramic basin. All dimensions include the rim and fronts.
def loft(u,mat,rings,cap=True):
    if mat not in u.used:u.used.append(mat)
    idx=u.used.index(mat)
    rows=[[u.bm.verts.new(u.point(*p)) for p in ring] for ring in rings]
    faces=[]
    for a,b in zip(rows,rows[1:]):
        for j in range(len(a)):
            faces.append([a[j-1],a[j],b[j],b[j-1]])
    if cap:faces.extend([rows[0][::-1],rows[-1]])
    for f in faces:u.bm.faces.new(f).material_index=idx

def rim(w,d,z,center=151):
    def curve(x):return math.copysign(abs(x)**.62,x)
    return [(225+w*curve(math.cos(t)),center+d*curve(math.sin(t)),z)
            for t in [i*math.pi/24 for i in range(48)]]

u=Unit('window',5492,5805,450,298)
u.start('LIB_Ground_Round_Vanity_Ceramic','Керамічний умивальник')
loft(u,'milk',[rim(191,119,747),rim(204,130,751),rim(223,147,834),rim(225,147,851),
               rim(222,145,858),rim(216,142,860),rim(186,105,860,171),
               rim(181,100,856,171),rim(169,92,809,171),rim(143,77,790,171),rim(89,48,781,171),rim(24,24,777,171)])
u.round('bronze',225,171,781,20,6)
u.finish()
u.start('LIB_Ground_Round_Vanity_Tap','Змішувач')
u.round('bronze',225,35,864,22,8)
u.round('bronze',225,35,941,16,152)
u.box('bronze',212,238,29,156,976,995,4)
u.round('dark',225,142,975,10,5)
u.round('bronze',225,35,1026,16,13)
u.box('bronze',217,233,35,106,1025,1033,3)
u.finish()
u.start('LIB_Ground_Round_Vanity_Base','Тумба під умивальником')
u.box('oak',39,411,0,118,396,746,5)
u.box('dark',188,262,118,208,403,734,4)
loft(u,'bronze',[rim(202,132,724,142),rim(202,132,747,142)])
loft(u,'bronze',[rim(202,132,553,142),rim(202,132,568,142)])
u.finish()
for i,h in enumerate([400,570]):
    u.start('LIB_Ground_Round_Vanity_Drawer_'+str(i+1),'Шухляда умивальника',u.slide(-114))
    # A curved wall, open at the back. Two side pockets clear the trap.
    arc=[(225+212*math.cos(t),105+181*math.sin(t)) for t in [j*math.pi/40 for j in range(41)]]
    edge=arc+[(225+(x-225)*.91,105+(v-105)*.91) for x,v in arc[::-1]]
    loft(u,'oak',[[(x,v,z) for x,v in edge] for z in (h,h+151)])
    for x in (13,418):u.box('oak',x,x+19,2,106,h,h+151,2)
    for x,v in arc[1:-1]:
        u.round('oak',x,v,h+75,5,148)
    for x in (98,267):
        u.box('sage',x,x+85,122,243,h+14,h+26)
        u.box('oak',x+25,x+55,224,263,h+14,h+26)
        for s in (x,x+78):u.box('sage',s,s+7,122,237,h+26,h+112)
        u.box('sage',x,x+85,122,128,h+26,h+112)
    u.finish()

# Continuous connected shower kit with wall sockets, riser, head and handset.
def rod(a,b,r,mat='bronze',sides=12):
    p=u.point(*a)
    q=u.point(*b)
    if mat not in u.used:u.used.append(mat)
    basis=(q-p).to_track_quat('Z','Y')
    mesh=bmesh.ops.create_cone(u.bm,cap_ends=True,segments=sides,radius1=r*.001,radius2=r*.001,depth=(p-q).length)
    for v in mesh['verts']:
        v.co=basis@v.co+(p+q)/2
        for f in v.link_faces:f.material_index=u.used.index(mat)
u=Unit('window',5510,4800,850,870)
u.start('LIB_Ground_Shower','Душова система')
for x in (355,505):
    u.round('bronze',x,6,1050,34,16,1)
    u.round('bronze',x,48,1050,17,78,1)
u.round('bronze',430,80,1050,28,284,0)
for x in (306,554):
    u.round('dark',x,80,1050,29,6,0)
u.round('bronze',430,80,1633,11,1166)
u.round('bronze',430,41,2010,15,82,1)
u.round('bronze',430,257,2207,11,370,1)
u.round('bronze',430,431,2177,11,63)
u.round('bronze',430,431,2144,137,14)
u.round('dark',430,431,2136,131,4)
for r in range(23,124,24):
    for j in range(r//4):
        t=2*math.pi*j/(r//4)
        u.round('steel',430+r*math.cos(t),431+r*math.sin(t),2133,2,3)
u.round('bronze',358,80,1620,15,154,0)
u.round('bronze',282,80,1620,22,43)
u.round('bronze',282,80,1630,14,246)
u.round('bronze',282,94,1770,55,33,1)
u.round('dark',282,111,1770,51,4,1)
u.round('bronze',393,80,1017,14,37)
def hose(t):
    # Smooth U loop to the hand shower, clear of the diverter.
    return (393-111*t+57*math.sin(2*math.pi*t),80+93*math.sin(t*math.pi),
            1005-1920*t*(1-t)+505*t*t)
for i in range(36):
    rod(hose(i/36),hose((i+1)/36),8)
u.finish()
u=Unit('tall',6368,3952,858,10)
u.start('LIB_F70_Ceramic','Оливкова кераміка')
u.box('case',0,858,1,9,32,2210)
for i in range(11):
    for j in range(5):
        z=32+j*436
        u.box(('sage','celadon','thyme','celadon','sage')[(i*7+j*3)%5],i*78+1,i*78+77,-3,1,z,z+434,1)
u.finish()
objects[-1]['viewer_fixed_finish']=True
objects[-1]['viewer_clip_with_walls']=True
# A separate export avoids repacking untouched rooms. Palette references
# are deduplicated by the patcher before writing either floor.
bpy.ops.object.select_all(action='DESELECT')
for ob in objects:ob.select_set(True)
bpy.ops.export_scene.gltf(filepath=str(TMP/'F71.glb'),use_selection=True,export_extras=True,
    export_format='GLB',export_image_format='JPEG',export_jpeg_quality=88,export_yup=True,
    export_texcoords=True,export_materials='EXPORT',export_cameras=False,export_lights=False)
(TMP/'F71.json').write_text(json.dumps(catalog,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
bpy.ops.wm.save_as_mainfile(filepath=str(TMP/'F71.blend'),relative_remap=False,compress=True)
print('Saved',len(objects),'assemblies')
