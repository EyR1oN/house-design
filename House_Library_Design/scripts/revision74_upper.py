"""Upper interior F, from an archived r73 master. All dimensions in mm AFF."""
import bpy, bmesh, json, math, sys
from mathutils import Vector, Matrix
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
TMP=ROOT/'.local-preview'
sys.path[:0]=[str(ROOT/'automation'),str(Path(__file__).resolve().parent)]
from upper_finishes import REPLACED, finish, motion, balcony
from kitchen_parts import Unit, init, uv_map
scene=bpy.context.scene
assert Path(bpy.data.filepath).parent==TMP/'before74' and scene.get('interior_F')==73
scene['interior_F']=74
collection=bpy.data.collections.new('F · 02')
scene.collection.children.link(collection)
mats={m.name[4:]:m for m in bpy.data.materials if m.name.startswith(('F69_','F70_'))}
for key,col in [('fog',(.53,.586,.44)),('porcini',(.56,.41,.294)),('honey',(.81,.472,.15)),
                ('graphite',(.059,.066,.069)),('pewter',(.166,.159,.151)),
                ('putty',(.592,.496,.406)),('mushroom',(.348,.292,.242)),
                ('fern',(.121,.212,.163)),('mist',(.396,.493,.423)),('shell',(.86,.692,.51))]:
    m=bpy.data.materials.new('F74_'+key)
    m.use_nodes=True
    bs=m.node_tree.nodes.get('Principled BSDF')
    bs.inputs['Base Color'].default_value=(*col,1)
    bs.inputs['Roughness'].default_value=.48 if key=='pewter' else .68
    if key in ('pewter','graphite'):bs.inputs['Metallic'].default_value=.35
    m.diffuse_color=(*col,1)
    mats[key]=m
objects,rows=init(collection,mats,74)

# Keep architectural openings, service points and all light sources in place.
for ob in list(scene.objects):
    n=ob.name
    if n.startswith(REPLACED+('LIB_Upper_Bath_Tub_',)):
        bpy.data.objects.remove(ob,do_unlink=True)
        continue
    if ob.type!='MESH':continue
    meta=motion(n)
    for side in ('FRONT','REAR'):
        if n.startswith(('R3_Glazed_Door_Leaf_L2_'+side+'_BALCONY_DOOR_', 'R_L2_'+side+'_BALCONY_DOOR_GLASS')):
            meta=balcony(side)
    for k,val in meta.items():ob[k]=val
    if n.startswith('LIB_Upper_Bath_Vanity_'):
        ob.data=ob.data.copy()
        bm=bmesh.new()
        bm.from_mesh(ob.data)
        bmesh.ops.delete(bm,geom=[v for v in bm.verts if (ob.matrix_world@v.co).z<3.895],context='VERTS')
        bm.to_mesh(ob.data)
        bm.free()
    keys=[finish(n,s.name) for s in ob.material_slots]
    if not any(keys):continue
    ob.data=ob.data.copy()
    for i,key in enumerate(keys):
        if key:ob.data.materials[i]=mats[key]
    if any(k in ('oak','stone','linen','moss','oat','rug') for k in keys):uv_map(ob)

class U(Unit):
    def __init__(self,side,x,y,width=0,depth=0):
        super().__init__(side,x,y,width,depth)
        self.room=room
    def begin(self,name,title,travel=None):
        key='LIB_'+name if name.startswith('Door_') else 'LIB_F74_'+name
        self.start(key,title,travel)
    def end(self,**kwargs):
        if self.u.cross(self.v).z<0:
            bmesh.ops.reverse_faces(self.bm,faces=list(self.bm.faces))
        self.finish()
        ob=objects[-1]
        ob.location.z=3.2
        ob['floor']=ob['level']=2
        for key,val in kwargs.items():ob[key]=val
        row=rows[-1]
        row['group']=self.room
        row['bounds'][2]=[round(z+3.2,4) for z in row['bounds'][2]]
        row.update(kwargs)
    def knob(self,x,h):
        self.round('bronze',x,-7,h,7,15,1)
        self.round('bronze',x,-17,h,17,9,1)
    def handle(self,x,h,len_=130):
        self.box('pewter',x-len_/2,x+len_/2,-25,-16,h-5,h+5,2)
        for a in (x-len_/2+9,x+len_/2-9):self.box('pewter',a-4,a+4,-17,0,h-4,h+4,1)
    def basket(self,x,y,z,w,d=330,h=200,mat='linen'):
        self.box(mat,x,x+w,y,y+d,z,z+h,9)
        self.box('oat',x-2,x+w+2,y-2,y+d+2,z+h-19,z+h+2,6)
        self.box('case',x+w/2-40,x+w/2+40,y-4,y,z+h-80,z+h-53,3)
    def drawer(self,name,title,a,b,h,t,deep,mat='oak',travel=None,grooved=False,notch=False):
        self.begin(name,title,self.slide(travel or deep-60))
        self.box(mat,a,b,0,19,h,t,3)
        if grooved:
            for i in range(int((b-a-18)/22)):
                x=a+12+i*22
                self.box(mat,x,x+10,-5,0,h+7,t-7,2)
        self.handle((a+b)/2,t-42,min(156,(b-a)*.43))
        for left,right in ([(a+22,(a+b)/2-92),((a+b)/2+92,b-22)] if notch else [(a+22,b-22)]):
            self.box('oak',left,right,19,deep,h+18,h+30,1)
            for x in (left,right-12):self.box('oak',x,x+12,19,deep,h+30,t-28,1)
            self.box('oak',left+12,right-12,deep-12,deep,h+30,t-28,1)
        self.end()
    def shell(self,w,d,h,t):
        for x in [0,w-18]:self.box('oak',x,x+18,22,d,h,t,1)
        for z in (h,t-18):self.box('oak',18,w-18,22,d,z,z+18,1)
        self.box('case',18,w-18,d-13,d,h+18,t-18,1)
    def battens(self,a,b,v,h,t,spacing=32,mat='oak'):
        for i in range(int((b-a)/spacing)):
            x=a+i*spacing
            self.box(mat,x,x+spacing*.68,v-10,v,h,t,2)
    def books(self,x,v,z,cols):
        for i,m in enumerate(cols):
            w=21+i%3*7
            self.box(m,x,x+w,v+i%2*4,v+143,z,z+169+i%4*14,3)
            self.box('shell',x+2,x+w-2,v-1+i%2*4,v+i%2*4,z+26,z+31)
            x+=w+2

room='Upper_Hall'
# Right and left hung versions of the oak doors downstairs.
def door(id,title,x,y,w,ux,uy,vx,vy):
    u=U('bar',x,y)
    u.u=Vector((ux,uy,0))
    u.v=Vector((vx,vy,0))
    name='Door_L2_'+id+'_DOOR'
    u.begin(name+'_Frame','Коробка · '+title)
    for a in (-33,w+1):
        u.box('oak',-121,1,a,a+32,0,2078,1)
        for b in (-129,1):u.box('oak',b,b+8,a-6,a+38,0,2078,1)
    u.box('oak',-121,1,-33,w+33,2078,2100,1)
    for a in (-129,1):u.box('oak',a,a+8,-39,w+39,2078,2113,1)
    for a in (0,w-8):u.box('dark',-47,-40,a,a+8,3,2078)
    u.end()
    u.begin(name+'_Leaf',title,[x/1000,y/1000,0.,0.,1.,0.,u.u.cross(u.v).z*math.pi/2])
    u.box('oak',3,w-4,0,39,10,2074,2)
    for s in (-1,1):
        v=0 if s<0 else 39
        u.box('bronze',w-159,w-156,v-.65,v+.65,12,2072)
        u.round('dark',w-69,v+s*3,1010,25,7,1)
        u.round('bronze',w-69,v+s*24,1010,10,40,1)
        u.box('dark',w-181,w-57,v+s*47-9,v+s*47+9,1001,1019,4)
        if id=='BATHROOM':
            u.round('dark',w-69,v+s*3,931,20,7,1)
            u.round('bronze',w-69,v+s*10,931,8,10,1)
    for h in (226,1030,1840):u.round('dark',1,0,h,6,85)
    u.end(door_leaf=True)
door('REAR_BEDROOM','Двері спальні',6773,8520,834,0,1,1,0)
door('FRONT_BEDROOM','Двері дитячої',8177,4180,834,0,-1,-1,0)
door('SIDE_BEDROOM','Двері кабінету',8460,5167,834,1,0,0,-1)
door('BATHROOM','Двері ванної',8460,5773,634,1,0,0,1)
door('WARDROBE','Двері гардеробної',7030,5233,634,1,0,0,1)

def art(u,name,w,h,z,child=False):
    """Thin layers of cut coloured relief, with a timber shadow frame."""
    u.begin(name,'Панно · пагорби')
    u.box('oak',0,w,9,30,z,z+h,4)
    u.box('shell',16,w-16,6,9,z+16,z+h-16)
    for a in (0,w-16):u.box('oak',a,a+16,-4,9,z,z+h,2)
    for a in (z,z+h-16):u.box('oak',16,w-16,-4,9,a,a+16,2)
    if child:
        for i,m in enumerate(['clay','shell','honey','shell','sage','shell','mist','shell']):
            radius=w*(.322-.037*i)
            # Cut off the lower half at the horizon, inside the frame.
            start=len(u.bm.verts)
            u.round(m,w*.51,5.4-i*.65,z+h*.35,radius,.6,1)
            u.bm.verts.ensure_lookup_table()
            vs=list(u.bm.verts)[start:]
            geo=vs+list({e for p in vs for e in p.link_edges})+list({f for p in vs for f in p.link_faces})
            bmesh.ops.bisect_plane(u.bm,geom=geo,plane_co=u.point(0,0,z+h*.26),plane_no=(0,0,1),clear_inner=True)
    else:u.round('clay',w*.68,5,z+h*.697,h*.134,1,1)
    for j,m in enumerate(['fog','mist','sage','fern']):
        if m not in u.used:u.used.append(m)
        k=u.used.index(m)
        last=None
        for i in range(41):
            t=i/40
            f=.50-j*.085+.092*math.sin(t*5.4+j*2.3)+.03*math.cos(t*10-j)
            if child:f=.34-j*.055+.034*math.sin(6*t+j*2)
            x=17+(w-34)*t
            pair=[u.bm.verts.new(u.point(x,(-.1 if child else 4)-j*.7,y)) for y in (z+17,z+h*f)]
            if last:u.bm.faces.new([last[0],pair[0],pair[1],last[1]]).material_index=k
            last=pair
    u.end()

def stand(side,x,center,name):
    # Keep the bedside lamp, socket and table on a single centre line.
    child=name=='ChildNight'
    w=350 if child else 310
    u=U(side,x,center-w/2 if child else center+w/2)
    u.begin(name,'Приліжкова тумба')
    # Open shelf, inset back and softly rounded timber top. The front is
    # separate from the drawer box, with enough room for a recessed apron.
    for a in (5,w-23):u.box('oak',a,a+18,15,351,118,457,5)
    u.box('oak',22,w-22,19,351,120,138,3)
    u.box('oak',22,w-22,339,352,138,455,2)
    u.box('oak',22,w-22,20,341,272,287,2)
    u.box('oak',0,w,0,360,456,480,8)
    for xx in (31,w-31):
        for yy in (45,307):u.round('oak',xx,yy,60,13,120,end=1.34)
    u.end()
    u.begin(name+'Box','Приліжкова шухляда',u.slide(245))
    u.box('fog' if child else 'putty',24,w-24,1,19,292,451,5)
    u.round('oak' if child else 'pewter',w/2,-6,371,8,15,1)
    u.round('oak' if child else 'pewter',w/2,-17,371,20 if child else 14,9,1)
    u.box('oak',30,w-30,19,312,300,312,2)
    for a in (30,w-42):u.box('oak',a,a+12,19,312,312,426,1)
    u.box('oak',42,w-42,300,312,312,426,1)
    u.end()

def wardrobe(u,name,w,count,depth,child=False):
    bay=w/count
    u.begin(name+'Case','Шафа дитячої' if child else 'Шафа спальні')
    u.box('dark',0,w,47,depth,1,56)
    u.box('oak',0,w,0,depth,56,78,2)
    u.box('oak',0,w,0,depth,2648,2675,2)
    u.box('case',0,w,depth-13,depth,78,2648)
    for i in range(count+1):
        x=max(0,min(w-19,i*bay-9))
        u.box('oak',x,x+19,77,depth-14,78,2648,1)
    for i in range(count):
        a=i*bay+20
        b=(i+1)*bay-20
        for z in ([480,894,1308,1722,2136] if i%2 else [480,2136]):
            u.box('oak',a-2,b+2,83,depth-15,z,z+19,2)
        for z in (100,2180):u.basket(a+48,132,z-21,b-a-96,depth-170,270)
        if i%2:
            for z in (914,1742):u.basket(a+72,125,z,b-a-144,depth-170,236,'rug')
            u.books(a+65,121,1327,['milk','moss','clay','linen','sage'])
        else:hanging(u,a,b,depth*.56,1980,6)
    u.end()
    for i in range(count):
        # Each pair stacks on two parallel tracks. Flush pulls clear the outer leaf.
        back=i in (0,3)
        x=i*bay
        a=x+(2 if i==0 or i==2 else -12)
        b=x+bay+(-2 if i==count-1 or i==1 else 12)
        if count==2:b=x+bay+(12 if i==0 else -2)
        v=38 if back else 5
        travel=bay-35
        axis=u.u*(.001*travel*(1 if i%2==0 else -1))
        u.begin(name+str(i),'Розсувні дверцята · '+('дитяча' if child else 'спальня'),[*axis,0.,0.,0.,0.])
        u.box('fog' if child else 'linen',a,b,v,v+21,83,2642,3)
        edge=b-48 if i%2==0 else a+48
        if child:
            # A pair of slim, matched wood grips within the bypass clearance.
            u.box('oak',edge-17,edge+17,v-9,v,719,1119,4)
        else:
            u.box('oak',edge-20,edge+20,v-4,v,84,2640,1)
            u.box('pewter',edge-8,edge+8,v-8,v-3,782,1322,2)
        u.end()

def hanging(u,a,b,v,z,count):
    u.round('bronze',(a+b)/2,v,z,12,b-a+22,0)
    for i in range(count):
        x=a+(b-a)*(i+1)/(count+1)
        h=z-120
        mat=['oat','milk','sage','linen','moss','porcini'][i%6]
        u.round('bronze',x,v,z-40,3,75)
        # Tailored hanging silhouettes with curved shoulders.
        for sign in [-1,1]:
            y=v+sign*90
            u.box('oak',x-7,x+7,y-88,y+88,h+24,h+38,4)
        bottom=h-795-(i%3)*95
        u.box(mat,x-31,x+31,v-166,v+166,bottom,h+29,20)
        for sign in [-1,1]:
            y=v+sign*168
            u.box(mat,x-31,x+31,y-33,y+33,bottom+158,h+5,20)
        u.box(mat,x-27,x+27,v-52,v+52,h,h+64,14)

room='Bedroom'
stand('window',11024,8780,'NightA')
stand('window',11024,11320,'NightB')
wardrobe(U('tall',11380,8088),'Suite',2900,4,578)
u=U('window',11374,11110)
u.begin('Headwall','Узголів’я · дуб і шавлія')
u.box('sage',0,2120,0,25,95,2696,3)
for a in (8,1824):u.battens(a,a+288,0,95,2696,24)
for a in (297,1818):u.box('pewter',a,a+5,-4,0,95,2696)
u.end()
art(U('window',11343,10660),'Valley',1220,698,1475)
# Wall-mounted relief above the clear robot parking bay.
# The library screen measures 1400 x 810 and projects 38 mm from the wall.
# Register the reveal to the actual panel, not the wall or the outlet.
screen=[ob for ob in scene.objects if ob.name.startswith('LIB_Bedroom_TV') and ob.type=='MESH']
pts=[(ob.matrix_world @ Vector(p))*1000 for ob in screen for p in ob.bound_box]
mid_y=round((min(p.y for p in pts)+max(p.y for p in pts))/2)
mid_z=round((min(p.z for p in pts)+max(p.z for p in pts))/2)-3200
assert abs(mid_y-10020)<=1 and abs(mid_z-1565)<=1
u=U('tv',6610,mid_y-756)
u.begin('Screen','Панель за телевізором')
u.box('graphite',20,1492,-10,0,mid_z-441,mid_z+441,3)
u.box('oak',0,1512,-30,-10,mid_z-461,mid_z+461,6)
u.box('mushroom',6,1506,-33,-30,mid_z-455,mid_z+455,1)
u.box('graphite',450,1062,-38,-33,mid_z-200,mid_z+200)
u.end()

room='Child_Room'
stand('tv',5880,425,'ChildNight')
wardrobe(U('bar',5550,3580),'Junior',1600,2,580,True)
art(U('tv',5522,1090),'Rainbow',939,680,1250,True)
u=U('tv',5502,702)
u.begin('Cove','Панель над ліжком')
for i in range(19):
    h=982+round(112*math.cos((i-8)*.30))
    u.box('fog',i*106,i*106+104,0,12,60,h-37,3)
    u.round('fog',i*106+52,6,h-37,52,12,1)
u.end()
u=U('window',8157,1925)
u.begin('Study','Полиця для книжок і малювання')
u.box('oak',0,1080,0,177,1450,1474,4)
u.box('fog',0,1080,152,178,968,1449,7)
for i in range(6):u.round('oak',96+i*172,127,1330,17,55,1)
u.books(55,20,1475,['moss','oat','clay','milk','honey','sage'])
for i,m in enumerate(('clay','sage','honey')):
    u.box(m,785+i*64,844+i*64,42,101,1474,1534,5)
u.round('honey',876,73,1566,31,57,1)
u.end()

# A small pair of framed botanical prints beside the desk.
u=U('window',8309,3030)
u.begin('Leaves','Ботанічні мініатюри')
for i in range(2):
    x=i*360
    u.box('oak',x,x+303,3,30,1260,1680,4)
    u.box('shell',x+10,x+293,0,3,1270,1670)
    u.box('sage',x+149,x+153,-2,0,1320,1550)
    for j in range(4):
        a=x+151+(-36 if j%2 else 36)
        h=1371+j*50
        u.round(('fern','sage','mist','clay')[(i+j)%4],a,-3,h,38,3,1)
    u.round('honey',x+151,-4,1581,33,4,1)
u.end()

room='Office'
def sideboard(u,key,w,d,t):
    u.begin(key,'Тумба для принтера' if key=='Print' else 'Тумба біля дзеркала')
    for x in (36,w-36):
        for y in (46,d-45):u.round('dark',x,y,60,13,120)
    u.shell(w,d,120,t-28)
    u.box('oak',0,w,-2,d,t-28,t,4)
    u.box('case',w/2-9,w/2+9,26,d-18,140,t-48)
    u.end()
    for i in range(2):
        for j in range(2):
            h=120+j*(t-148)/2
            u.drawer(key+str(i)+str(j),'Шухляда · '+('3D-принтер' if key=='Print' else 'спортивне приладдя'),
                     3+i*w/2,(i+1)*w/2-3,h+3,h+(t-148)/2-3,d-36,
                     'mushroom' if key=='Print' else 'thyme',min(400,d-45))
sideboard(U('window',10800,4020),'Print',1380,580,875)
sideboard(U('tv',8860,2790),'Gym',1160,360,700)
u=U('window',11355,4960)
u.begin('Felt','Акустична панель')
for i in range(10):
    x=4+212*i
    u.box('sage' if i<7 else 'thyme',x,x+204,0,19,1455,2205,6)
u.box('oak',0,2120,-4,17,1429,1450,2)
u.battens(2120,2296,38,900,2210,22)
u.end()
u=U('tall',9580,211)
u.begin('Work','Панель робочого місця')
# Keep the row of sockets below the desktop exposed.
for h,t in ((976,1605),(1646,2015),(2056,2430)):
    u.box('sage',0,1080,-6,10,h,t,3)
    for x in (0,948):u.battens(x,x+132,-7,h,t,22)
u.end()

room='Closet'
# Open shelves meet in the deep corners. No central posts in front of the LED strips.
u=U('tv',6038,4320)
u.begin('West','Гардеробна · відкриті полиці')
u.box('case',0,2690,528,548,0,2675)
for x in (0,882,1778,2672):u.box('oak',x,x+18,0,528,0,2675,1)
for z in (48,600,1120,1640,2160,2652):
    for a,b in [(18,882),(900,1778),(1796,2672)]:
        u.box('oak',a,b,0,528,z,z+22,2)
for a in (18,900,1796):
    for j in (1,3,4):
        u.basket(a+82,76,622+520*(j-1),675,360,230,'linen' if j!=3 else 'rug')
    for k in range(4):u.box(['oat','moss','milk','linen'][k],a+284,a+634,69,413,1142+k*65,1207+k*65,18)
u.end()
for i in (0,1):
    u.drawer('West'+str(i),'Гардеробна · білизна',904,1774,74+262*i,331+262*i,484,'oak',347,True)
for k,u in enumerate((U('tall',6910,4870),U('bar',6040,6460))):
    u.begin('Closet'+str(k),'Секція для верхнього одягу')
    u.shell(870,550,44,2675)
    for z in (586,2090):u.box('oak',18,852,0,531,z,z+22,2)
    for i in (0,1):u.basket(40+410*i,60,2112,374,405,331)
    hanging(u,18,852,270,1940,8)
    u.end()
    for i in (0,1):u.drawer('Closet'+str(k)+str(i),'Гардеробна · аксесуари',20,850,68+i*258,321+i*258,458,'linen',328)

room='Upper_Bath'
# Fitted bath. Finished wall planes Y 5500 / 7370, tiled return X 11366.
# Coordinates are relative to the front right corner of the deck.
def inset_bath():
    u=U('bar',10576,5500)
    u.start('LIB_Upper_Bath_Tub','Вбудована ванна')
    u.used.append('milk')
    def rim(a,b,c,d,r,z):
        loop=[]
        for x,y,j in [(b-r,d-r,0),(a+r,d-r,1),(a+r,c+r,2),(b-r,c+r,3)]:
            for i in range(11):
                angle=(j+i/10)*math.pi/2
                loop.append(u.bm.verts.new(u.point(x+r*math.cos(angle),y+r*math.sin(angle),z)))
        return loop
    # Continuous rim, sloped back and rounded transition into the bowl.
    sections=[(0,790,0,1870,.1,529),(0,790,0,1870,.1,554),
              (1,790,0,1870,.1,558),(5,790,0,1870,.1,560),
              (63,727,69,1714,114,560),(68,722,74,1709,110,557),
              (72,718,78,1705,108,550),(76,714,84,1701,106,527),
              (106,684,195,1650,115,204),(113,677,214,1644,118,175),
              (126,664,235,1632,119,151),(147,643,255,1611,118,136),
              (170,620,280,1588,112,130)]
    prev=None
    for spec in sections:
        loop=rim(*spec)
        if prev:
            for k in range(len(loop)):
                f=u.bm.faces.new((prev[k-1],prev[k],loop[k],loop[k-1]))
                f.smooth=True
        prev=loop
    u.bm.faces.new(loop)
    # A stone apron with a recessed plinth and a service panel near the tap.
    u.box('graphite',66,782,0,1870,0,75,1)
    u.box('case',30,56,0,1870,73,530)
    for a,b in [(0,625),(627,1251),(1253,1870)]:
        u.box('stone',8,30,a,b,74,526,2)
    # Drain, overflow and low deck-mounted mixer on the accessible end.
    u.round('graphite',395,1480,131,39,2)
    u.round('pewter',395,1480,134,35,5)
    u.round('pewter',395,1690,444,36,20,1)
    u.box('graphite',373,417,1679,1683,436,441,1)
    for x in (248,395):
        u.round('pewter',x,1788,563,31,7)
    u.round('pewter',395,1788,639,21,149)
    u.box('pewter',374,416,1566,1809,696,723,8)
    u.round('pewter',395,1587,693,16,15)
    u.round('graphite',395,1587,685,12,2)
    u.round('pewter',248,1788,609,25,87)
    u.round('graphite',248,1788,653,23,3)
    u.box('pewter',226,270,1712,1810,654,665,3)
    # Removable oak bridge resting only on the rim.
    for x in (22,733):u.box('oak',x,x+35,262,451,560,575,3)
    for j in range(6):u.box('oak',11,779,259+j*33,287+j*33,575,590,4)
    for j,m in enumerate(('sage','oat')):
        u.box(m,343+j*5,632-j*5,281,431,590+32*j,622+32*j,10)
    u.round('putty',193,351,634,42,88)
    u.round('oak',193,351,686,43,16)
    u.end()

inset_bath()

u=U('tall',10139,6006)
u.begin('Basin','Підвісна тумба під умивальником')
u.shell(778,481,340,697)
u.end()
for j in range(2):
    u.drawer('Basin'+str(j),'Ванна · шухляда під умивальником',2,776,344+177*j,517+177*j,425,'oak',350,True,True)
u=U('tall',10165,5532)
u.begin('MirrorTrim','Рамка дзеркала · сатин')
for a in (0,819):u.box('pewter',a,a+11,0,27,1106,1984,2)
for h in (1106,1973):u.box('pewter',11,819,0,27,h,h+11,2)
u.end()
u=U('window',11366,7360)
u.begin('Glaze','Шавлієва плитка біля ванни')
for a,b,h,t,count in [(0,530,0,2690,7),(1330,1870,0,2690,7),(530,1330,0,882,10),(530,1330,2512,2690,10)]:
    w=(b-a)/count
    for i in range(count):
        for z in range(h,t,448):
            if t-z<15:continue
            u.box(('mist','mist','fog','mist','mist','sage','mist')[i%7],
                  a+i*w+1,a+(i+1)*w-1,0,6,z+1,min(z+446,t-1),1)
u.end(viewer_fixed_finish=True)

room='Upper_Hall'
# Wall opposite the stair, above the outlet. Stay clear of both switch banks.
art(U('window',8306,7160),'Horizon',426,664,1270)
# The library lights originally had screw clamps sitting in mid-air on
# top of the desks. Keep their articulated arms and replace just the mount.
def task_light(name,x,y,h,r,offset,mat):
    parts=[ob for ob in scene.objects if ob.type=='MESH' and ob.name.startswith(name+'_')]
    assert parts
    child=name=='LIB_Child_Task_Lamp'
    u=U('bar',x,y)
    u.start(name,'Настільна лампа')
    u.round(mat,0,0,h+2,r-5,4)
    u.round(mat,0,0,h+8,r,9,end=.946)
    u.round(mat,0,0,h+14,r-4,4,end=.93)
    u.round(mat,0,0,h+24,14,18,end=.82)
    skip=(name+'_0',name+'_23') if child else (name+'_vise_',name+'_clamp_')
    for ob in parts:
        remove=ob.name in skip if child else ob.name.startswith(skip)
        if not remove:
            mesh=ob.data.copy()
            mesh.transform(ob.matrix_world)
            mesh.transform(Matrix.Translation(Vector(offset)*.001-Vector((0,0,3.2))))
            if ('bulb_low.' in ob.name or ob.name==name+'_27'):
                lens=[round((min(v.co[k] for v in mesh.vertices)+max(v.co[k] for v in mesh.vertices))*.5,5) for k in range(3)]
            u.bm.from_mesh(mesh)
            bpy.data.meshes.remove(mesh)
        bpy.data.objects.remove(ob,do_unlink=True)
    for f in u.bm.faces:f.material_index=0
    u.end(task_lens=lens)
    assert len(objects[-1].data.materials)==1

room='Child_Room'
task_light('LIB_Child_Task_Lamp',5694,391,480,55,(-80,16,-54),'thyme')
room='Office'
task_light('LIB_Office_Task_Lamp_1',8554,580,801,66,(22,40,-86),'graphite')
task_light('LIB_Office_Task_Lamp_2',11023,4173,801,66,(-35,18,-86),'graphite')

# Bring all shared finishes into the patch. The swatches are discarded after export.
u=U('bar',0,0)
u.begin('Palette','Палітра')
for i,m in enumerate(['graphite','pewter','putty','ivory','stone','oak','linen','moss','clay','oat','rug','steel','milk','bronze','dark','sage','case']):
    u.box(m,i*3,i*3+1,0,1,0,1)
u.end()
# The library arm springs are very dense. Use a web-only proxy for each
# lamp. Retain the full original geometry in the Blender master.
full_mesh={}
for ob in objects:
    if 'task_lens' not in ob:continue
    full_mesh[ob]=ob.data
    modifier=ob.modifiers.new('Viewer','DECIMATE')
    modifier.ratio=.075
    deps=bpy.context.evaluated_depsgraph_get()
    mesh=bpy.data.meshes.new_from_object(ob.evaluated_get(deps))
    ob.modifiers.remove(modifier)
    while mesh.uv_layers:mesh.uv_layers.remove(mesh.uv_layers[0])
    ob.data=mesh
bpy.ops.object.select_all(action='DESELECT')
for ob in objects:ob.select_set(True)
bpy.ops.export_scene.gltf(filepath=str(TMP/'F74.glb'),use_selection=True,export_extras=True,
    export_format='GLB',export_image_format='JPEG',export_jpeg_quality=88,export_yup=True,
    export_texcoords=True,export_materials='EXPORT',export_cameras=False,export_lights=False)
for ob,mesh in full_mesh.items():
    proxy=ob.data
    ob.data=mesh
    bpy.data.meshes.remove(proxy)
bpy.data.objects.remove(objects[-1],do_unlink=True)
(TMP/'F74.json').write_text(json.dumps(rows[:-1],ensure_ascii=False,indent=2)+'\n',encoding='utf8')
bpy.ops.wm.save_as_mainfile(filepath=str(TMP/'F74.blend'),relative_remap=False,compress=True)
print('Saved',len(rows)-1,'upper assemblies')
