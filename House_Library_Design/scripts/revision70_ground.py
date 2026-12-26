"""One-time r69 -> r70. Run on .local-preview/before70/House_Library_Design.blend.
Dimensions in mm in a right-handed local frame. Use existing packed F materials.
"""
import bpy, bmesh, math, sys, json
from pathlib import Path
from mathutils import Vector
ROOT = Path(__file__).resolve().parents[2]
TMP = ROOT / '.local-preview'
sys.path.insert(0,str(ROOT/'automation'))
from ground_finishes import finish, moves, replaced
assert Path(bpy.data.filepath).parent.name=='before70'
scene=bpy.context.scene
assert scene.get('interior_F')==69
scene['interior_F']=70
collection=bpy.data.collections.new('F · Ground floor')
scene.collection.children.link(collection)
mats={m.name[4:]:m for m in bpy.data.materials if m.name.startswith('F69_')}
for name,c in [('celadon',(.24,.305,.195)),('thyme',(.21,.26,.183)),('sage',(.285,.335,.243)),('mirror',(.355,.39,.392))]:
    m=bpy.data.materials.new('F70_'+name)
    m.use_nodes=True
    bs=m.node_tree.nodes.get('Principled BSDF')
    bs.inputs['Base Color'].default_value=(*c,1)
    bs.inputs['Roughness'].default_value=.14 if name=='mirror' else .33
    if name=='mirror':bs.inputs['Metallic'].default_value=.58
    mats[name]=m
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
        name = ('LIB_' if self.key.startswith('Door_') else 'LIB_F70_')+self.key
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
        ob['revision'] = 70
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



def stair_side(p):
    return 5.488<=p.x<=6.493 and 7.408<=p.y<=11.832

for ob in list(scene.objects):
    if ob.type=='MESH' and ob.name.startswith('R_L2_') and any('Warm_Plaster' in s.name for s in ob.material_slots):
        ob.data=ob.data.copy()
        ob.data.materials.append(mats['ivory'])
        for face in ob.data.polygons:
            if stair_side(ob.matrix_world @ face.center):face.material_index=len(ob.data.materials)-1
    if ob.name.startswith('R3_Glazed_Door_Leaf_L1_TERRACE_DOOR_') or ob.name=='R_L1_TERRACE_DOOR_GLASS_0':
        for key,value in moves('LIB_Door_L1_TERRACE_DOOR_Leaf').items():ob[key]=value
    if replaced(ob.name):
        bpy.data.objects.remove(ob,do_unlink=True)
        continue
    if ob.type!='MESH':continue
    if ob.name=='R11_Side_Pantry_Sliding_Pull_0':
        ob.dimensions.y=.002
        ob.location.y=3.515
    for key,value in moves(ob.name).items():ob[key]=value
    keys=[finish(ob.name,s.name) for s in ob.material_slots]
    if not any(keys):continue
    ob.data=ob.data.copy()
    for i,key in enumerate(keys):
        if key:ob.data.materials[i]=mats[key]
    if ob.name=='R_STAIR_Flight_61':
        ob.data.materials.append(mats['ivory'])
        for f in ob.data.polygons:
            if f.normal.z<=.55:f.material_index=len(ob.data.materials)-1
    if any(k in ('oak','stone','linen','rug','moss') for k in keys):uv_map(ob)

def door(id,title,x,y,w,face):
    # Local X follows the open slab, local Y along the opening towards the latch.
    u=Unit(face,x,y,w,40)
    u.start('Door_'+id+'_Frame','Коробка · '+title)
    for lo,hi in [(-33,-1),(w+1,w+33)]:
        u.box('oak',-121,1,lo,hi,0,2078,1)
        for a in (-129,1):
            u.box('oak',a,a+8,lo-6,hi+6,0,2078,1)
    u.box('oak',-121,1,-33,w+33,2078,2100,1)
    for a in (-129,1):u.box('oak',a,a+8,-39,w+39,2078,2113,1)
    u.box('dark',-47,-40,0,8,3,2078)
    u.box('dark',-47,-40,w-8,w,3,2078)
    u.finish()
    u.start('Door_'+id+'_Leaf',title,[x/1000,y/1000,0.,0.,1.,0.,math.pi/2])
    u.box('oak',3,w-4,0,39,10,2074,2)
    for side in (-1,1):
        v=0 if side<0 else 39
        # Small inlaid bronze line, square rosette, rounded lever.
        u.box('bronze',w-159,w-156,v-.65,v+.65,12,2072)
        u.round('dark',w-69,v+side*3,1010,25,7,1)
        u.round('bronze',w-69,v+side*24,1010,10,40,1)
        u.box('dark',w-181,w-57,v+side*47-9,v+side*47+9,1001,1019,4)
        if id=='L1_WC_DOOR':
            u.round('dark',w-69,v+side*3,931,20,7,1)
            u.round('bronze',w-69,v+side*10,931,8,10,1)
    for h in (226,1030,1840):u.round('dark',1,0,h,6,85)
    u.finish()
    objects[-1]['door_leaf']=True

door('L1_KITCHEN_DOOR','Двері кухні',6733,3799,934,'window')
door('L1_LAUNDRY_DOOR','Двері пральні',8339,3267,634,'tall')
door('L1_WC_DOOR','Двері душової',6511,4993,634,'bar')
door('STORAGE','Двері комори',6621,8013,634,'bar')

def pot(u,a,b,z,r,h,mat='milk'):
    u.round(mat,a,b,z+h*.39,r,h*.78,end=.90)
    u.round(mat,a,b,z+h*.855,r*.9,h*.15,end=.56)
    u.round(mat,a,b,z+h*.965,r*.56,h*.07)
    u.round('dark',a,b,z+h,r*.465,1)

def towels(u,a,b,z,width,count=3):
    for i in range(count):
        u.box(('linen','moss','oat')[i%3],a-width/2+i*3,a+width/2-i*3,b,b+254,z+i*66,z+i*66+65,20)

# Hall storage. The mirror niche is recessed, leaving the original aisle clear.
for i,y in enumerate((270,2415)):
    # The window sill projects 60 mm past the wall. Leave a 10 mm reveal.
    w=1250 if i else 1205
    u=Unit('tv',6080,y,w,580)
    u.start('WardrobeCase'+str(i),'Шафа передпокою')
    u.box('dark',12,w-12,54,569,2,82)
    for x in [0,w-18]:u.box('oak',x,x+18,19,579,82,2875,1)
    u.box('oak',18,w-18,568,579,82,2150 if i else 2875)
    for z in (82,378,2150,2640 if i else 2520,2857):u.box('oak',18,w-18,19,568,z,z+18,1)
    u.round('bronze',w/2,290,1960,14,w-36,0)
    for j in (0,1):
        if i and j==0:continue  # Network equipment on the wall behind
        x=110+j*552
        u.box('oat',x,x+490,95,525,2169,2410,9)
        u.box('case',x-5,x+495,90,530,2405,2430,3)
        u.box('bronze',x+175,x+315,91,96,2270,2302,1)
    u.finish()
    for side in range(3):
        # Maximum radial reach including the handle is <420 mm.
        a,b=w*side/3,w*(side+1)/3
        right=side==2 or (side==1 and i==1)
        pivot=u.point(b-2 if right else a+2,0,0)
        u.start('Wardrobe'+str(i)+str(side),'Шафа для одягу',
                [*pivot,0.,1.,0.,math.radians(87 if right else -87)])
        u.box('linen',a+2,b-2,0,18,84,2873,2)
        u.grip(a+37 if right else b-37,1100,584,vertical=True)
        u.finish()
u=Unit('tv',6080,1475,940,578)
u.start('Niche','Дзеркало і полиця')
u.box('oak',0,940,453,577,76,2875)
for a in range(8,940,36):
    u.box('oak',a,a+20,437,453,790,2864,2)
u.box('oak',0,940,28,453,2860,2875)
u.box('dark',1,939,52,578,0,80)
for x in (0,922):u.box('oak',x,x+18,20,453,80,737)
for h in (80,731):u.box('oak',0,940,20,453,h,h+18)
u.box('stone',0,940,-5,456,750,790,4)
# Capsule mirror with a continuous thin metal surround.
for k,v,r in [('bronze',424,367),('mirror',402,357)]:
    # A single capsule face avoids depth seams between intersecting discs.
    ring=[]
    for h,angle in [(2080,0),(1270,math.pi)]:
        for j in range(33):
            t=angle+j*math.pi/32
            ring.append((470+r*math.cos(t),h+r*math.sin(t)))
    if k not in u.used:u.used.append(k)
    sides=[[u.bm.verts.new(u.point(a,b,c)) for a,c in ring] for b in (v-7,v+14)]
    for face in [sides[0],sides[1][::-1]]+[[sides[0][i],sides[1][i],sides[1][i-1],sides[0][i-1]] for i in range(len(ring))]:
        u.bm.faces.new(face).material_index=u.used.index(k)
u.round('case',290,187,805,129,29,end=1.12)
u.round('bronze',290,187,819,126,2)
pot(u,754,294,790,80,199,'moss')
pot(u,620,223,790,52,106,'milk')
# A few olive sprigs, with no per-leaf textures or draw calls.
def sprig(start,end,mat,r):
    a=u.point(*start);b=u.point(*end)
    length=(b-a).length
    basis=(b-a).to_track_quat('Z','Y').to_matrix()
    if mat not in u.used:u.used.append(mat)
    stem=bmesh.ops.create_cone(u.bm,cap_ends=True,segments=6,radius1=r*.001,radius2=r*.0004,depth=length)
    for v in stem['verts']:
        v.co=basis @ v.co + (a+b)/2
        for f in v.link_faces:f.material_index=u.used.index(mat)
for i in range(4):
    dx,dz=((-120,195),(-54,307),(19,222),(72,272))[i]
    sprig((754,294,983),(754+dx,294,983+dz),'case',2)
    for j in range(6):
        x,z=754+dx*(j+4)/10,983+dz*(j+4)/10
        sprig((x,294,z),(x+(-1)**j*39,272+9*j,z+42),'thyme' if j%3 else 'moss',12)
u.finish()
for i in range(2):
    h=82+334*i
    u.start('Keys'+str(i),'Шухляда передпокою',u.slide(356))
    u.box('oak',3,937,0,18,h,h+330,2)
    u.grip(470,h+263)
    u.box('case',26,914,18,420,h+26,h+44)
    for x in (26,898):u.box('oak',x,x+16,18,420,h+44,h+242)
    u.box('oak',42,898,404,420,h+44,h+242)
    u.finish()

# Hook rail above the bench, away from the distribution board.
u=Unit('tall',7450,226,920,26)
u.start('HookRail','Панель із гачками')
u.box('oak',0,920,0,25,512,1660,3)
for x in range(10,910,32):u.box('case',x,x+5,-2,0,515,1657)
for a,h in ((131,1460),(350,1225),(570,1460),(792,1225)):
    u.round('dark',a,-24,h,11,50,1)
    u.round('bronze',a,-52,h,26,10,1)
u.finish()

# Folded wave linen on the fixed-glass side. Keep the terrace exit free.
def curtain():
    verts=[];faces=[]
    samples=112
    for j in range(7):
        for i in range(samples+1):
            a=2*math.pi*i/14
            verts.append((9.91-(.79+.15*(1-j/6))*i/samples,
                          11.678+(.062-.019*j/6)*math.sin(a+.10*j),
                          .019+2.798*j/6+.004*math.cos(a)))
    for j in range(6):
        for i in range(samples):
            p=j*(samples+1)+i
            faces.append((p,p+samples+1,p+samples+2,p+1))
    me=bpy.data.meshes.new('Waves')
    me.from_pydata(verts,[],faces)
    for f in me.polygons:f.use_smooth=True
    me.materials.append(mats['oat'])
    ob=bpy.data.objects.new('LIB_F70_Drape',me)
    ob['level']=ob['floor']=1
    ob['label_uk']='Лляна штора'
    collection.objects.link(ob)
    uv_map(ob)
    objects.append(ob)
    catalog.append(dict(label='F70_Drape',name=ob['label_uk'],bounds=[[8.97,9.91],[11.616,11.74],[.015,2.821]],motion=None))
curtain()
u=Unit('bar',8930,11657,1000,24)
u.start('CurtainRail','Карниз')
u.box('ivory',0,1000,0,30,2815,2876,3)
u.finish()

# Shower: small-format satin accent tiles on the back wall of the enclosure.
u=Unit('tall',6368,3952,858,10)
u.start('Ceramic','Керамічна плитка душової')
for col in range(13):
    for row in range(9):
        start=24+row*231
        u.box(('sage','celadon','thyme','celadon','sage','celadon','celadon')[(col*13+row*11+row*col)%7],
              col*66+1,col*66+65,0,9,start,start+229,1)
u.finish()
objects[-1]['viewer_fixed_finish']=True
objects[-1]['viewer_clip_with_walls']=True

# Recessed storage above the cistern. Keep the flush button clear.
u=Unit('bar',5670,6750,540,274)
u.start('WCcase','Шафа над інсталяцією')
for x in (0,524):u.box('oak',x,x+16,19,272,1495,2105)
for z in (1495,1775,2089):u.box('oak',16,524,19,272,z,z+16)
u.box('oak',16,524,259,272,1511,2089)
for x in (123,268,416):u.round('milk',x,146,1570,64,118)
u.finish()
u.start('WCfront','Шафа над унітазом',u.hinge(False,88))
u.box('oak',1,539,0,18,1496,2104,3)
u.grip(494,1644,132,vertical=True)
u.finish()
# Basin and towels retain their original positions.
u=Unit('bar',5540,6739,800,258)
u.start('WCtray','Полиця над інсталяцією')
u.box('stone',-20,820,0,263,1170,1192,2)
pot(u,610,160,1192,54,175,'moss')
u.round('milk',170,117,1260,56,136)
u.round('oak',170,117,1334,58,12)
u.finish()
u=Unit('tv',5508,5355,450,18)
u.start('MirrorTrim','Обрамлення дзеркала')
for x in (-8,451):u.box('bronze',x,x+7,0,17,1092,1868,1)
for h in (1092,1861):u.box('bronze',-1,451,0,17,h,h+7,1)
u.finish()

# Low cotton mat clear of the door threshold and the WC.
u=Unit('bar',5610,4900,587,370)
u.start('BathMat','Килимок')
u.box('oat',0,587,0,370,1,11,5)
for j in (27,43,535,551):u.box('moss',j,j+8,5,365,11,12)
u.finish()

# Narrow utility room: replace the solid dummy upper with a carcass and shelf.
u=Unit('window',9910,3100,474,458)
u.start('LinenCase','Шафа для рушників')
for x in (0,458):u.box('oak',x,x+16,0,458,1801,2619)
for h in (1801,2190,2603):u.box('oak',16,458,0,458,h,h+16)
u.box('oak',16,458,443,458,1817,2603)
towels(u,223,87,1818,315)
towels(u,223,87,2207,315,4)
u.finish()
u=Unit('window',9737,3104,480,636)
u.start('Care','Засоби для прання')
u.box('oak',38,394,293,548,905,923,5)
for i,(x,h) in enumerate(((125,221),(244,173),(331,132))):
    r=55-5*i
    u.round(('milk','moss','linen')[i],x,404,923+h/2,r,h)
    u.round('bronze',x,404,937+h,r*.7,28)
    u.round('linen',x,404,916+h*.54,r+.6,53)
u.finish()
u=Unit('window',9691,3754,611,659)
u.start('WashSupply','Запас текстилю')
towels(u,267,153,1820,387,4)
u.finish()

# Fabric containers on the under-stair shelves, clear of the vacuum base.
u=Unit('tv',5820,8590,460,290)
u.start('Baskets','Органайзери комори')
for z in (22,693,1031):
    u.box('oat',48,408,5,261,z,z+194,10)
    u.box('case',45,411,2,264,z+175,z+204,5)
    u.box('bronze',171,283,2,5,z+80,z+112,2)
u.finish()

# A separate export avoids repacking untouched rooms. Palette references
# are deduplicated by the patcher before writing either floor.
bpy.ops.object.select_all(action='DESELECT')
for ob in objects:ob.select_set(True)
bpy.ops.export_scene.gltf(filepath=str(TMP/'F70.glb'),use_selection=True,export_extras=True,
    export_format='GLB',export_image_format='JPEG',export_jpeg_quality=88,export_yup=True,
    export_texcoords=True,export_materials='EXPORT',export_cameras=False,export_lights=False)
(TMP/'ground_F.json').write_text(json.dumps(catalog,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
bpy.ops.wm.save_as_mainfile(filepath=str(TMP/'F70.blend'),relative_remap=False,compress=True)
print('Saved',len(objects),'assemblies')
