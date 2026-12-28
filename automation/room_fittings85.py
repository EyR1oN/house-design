"""Blender 4.5. Build the r85 gate, sedan and sink bay from the r84 backup."""
import bpy
import json
import math
from pathlib import Path

tmp = Path(__file__).resolve().parents[1] / '.local-preview'
assert Path(bpy.data.filepath).resolve() == (tmp/'before85/House_Library_Design.blend').resolve()
scene = bpy.context.scene
assert scene['room_fittings_revision'] == 84
objects = bpy.data.objects

import bmesh
from mathutils import Vector
from math import pi, cos, sin, sqrt
fittings = bpy.data.collections.new('85 · Sink service bay')
yard = bpy.data.collections.new('85 · Street and parking')
for collection in (fittings, yard):
    scene.collection.children.link(collection)
removed = ['LIB_F69_Waste']
patch, slots, rows = [], {}, []
vertices, faces, materials = [], [], []


def face(points, mat):
    i = len(vertices)
    vertices.extend(tuple(v/1000 for v in p) for p in points)
    faces.append(list(range(i, len(vertices))))
    materials.append(mat)


def block(x, X, y, Y, h, H, mat):
    assert x<X and y<Y and h<H
    pts = [(u,v,w) for w in (h,H) for v in (y,Y) for u in (x,X)]
    for ids in [(0,2,3,1),(4,5,7,6),(0,1,5,4),(3,2,6,7),(0,4,6,2),(1,3,7,5)]:
        face([pts[i] for i in ids], mat)


def finish(name, title, motion=None, **props):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    keys = list(dict.fromkeys(materials))
    slots[name] = keys
    for key in keys:
        mesh.materials.append(bpy.data.materials[key])
    uv = mesh.uv_layers.new(name='UVMap')
    for p, mat in zip(mesh.polygons, materials, strict=True):
        p.material_index = keys.index(mat)
        a,b = [(1,2),(0,2),(0,1)][max(range(3), key=lambda j:abs(p.normal[j]))]
        for k in p.loop_indices:
            v = mesh.vertices[mesh.loops[k].vertex_index].co
            uv.data[k].uv = (v[a],v[b])
    o = objects.new(name, mesh)
    site = name.startswith('LIB_Yard_')
    (yard if site else fittings).objects.link(o)
    o['level'] = o['floor'] = 1
    o['revision'] = 85
    o['design_status'] = 'PROPOSED_SITE' if site else 'PROPOSED_INTERIOR'
    o['label_uk'] = title
    for k,v in props.items():
        o[k] = v
    bounds = [[round(min(a),5), round(max(a),5)] for a in zip(*vertices)]
    if motion:
        o['cabinet_motion'] = motion
    if not site:
        rows.append(dict(label=name[4:], name=title, bounds=bounds, **(dict(motion=motion) if motion else {})))
    patch.append(o)
    vertices.clear()
    faces.clear()
    materials.clear()


oak, case, trim, dark, steel, milk, moss = (
    'F69_'+k for k in ('oak','case','bronze','dark','steel','milk','moss'))

palette = {}


def material(name, hexcode, roughness=.55, metal=0.):
    name = 'Plot85_'+name
    color = [((int(hexcode[i:i+2],16)/255+.055)/1.055)**2.4 for i in (0,2,4)]
    m = bpy.data.materials.new(name)
    m.diffuse_color = (*color,1.)
    m.roughness, m.metallic = roughness, metal
    palette[name] = [color,roughness,metal]
    return name


def bridge(a,b,mat):
    for i in range(len(a)):
        face([a[i-1],a[i],b[i],b[i-1]],mat)


def pipe(a,b,r,mat,n=16,r2=None):
    a,b = Vector(a),Vector(b)
    w = (b-a).normalized()
    u = w.orthogonal().normalized()
    v = w.cross(u)
    rays = [cos(2*pi*i/n)*u+sin(2*pi*i/n)*v for i in range(n)]
    start,end = [[p+t*k for t in rays] for p,k in ((a,r),(b,r2 or r))]
    face(start[::-1],mat)
    bridge(start,end,mat)
    face(end,mat)


def rounded(x,y,z,w,d,r):
    return [(x+sx*(w/2-r)+r*cos(a),y+sy*(d/2-r)+r*sin(a),z)
            for i,(sx,sy) in enumerate([(1,1),(-1,1),(-1,-1),(1,-1)])
            for a in [(i+j/5)*pi/2 for j in range(6)]]


# Keep the milled grip and oak face, discard drawer runners, tub and old sorting inserts.
leaf = objects['LIB_F69_Waste']
bm = bmesh.new()
bm.from_mesh(leaf.data)
front_mats = [m.name for m in leaf.data.materials]
bmesh.ops.delete(bm,geom=[f for f in bm.faces if front_mats[f.material_index] not in (oak, trim)],context='FACES')
bm.to_mesh(leaf.data)
bm.free()
slots[leaf.name] = [m for m in front_mats if m in (oak,trim)]
assert slots[leaf.name] == [oak,trim]
while len(leaf.data.materials)>2:
    leaf.data.materials.pop(index=2)
leaf['cabinet_motion']=[9.751,5.053,0.,0.,1.,0.,math.radians(89)]
leaf['revision']=85
leaf['label_uk']='Дверцята під мийкою'
patch.append(leaf)
rows.append(dict(label='F69_Waste',name=leaf['label_uk'],motion=list(leaf['cabinet_motion']),
                 bounds=[[9.75,9.771],[5.052,5.693],[.097,.656]]))
# Basket strainer centres on the two bowls. Join them at the back, leaving the front clear.
white = material('PVC','e2dfd6')
seal = material('Seal','454846')
for y,h in [(5264,700),(5440,780)]:
    for a,b,r,mat in [(h-26,h,34,steel),(h-39,h-26,29,white),(620,h-39,20,white),(604,633,26,white)]:
        pipe((10060,y,a),(10060,y,b),r,mat)
    pipe((10060,y,617),(10212,y,617),20,white)
    pipe((10097,y,617),(10113,y,617),26,white)
pipe((10210,5244,617),(10210,5460,617),22,white)
for y in (5264,5440):
    pipe((10191,y,617),(10226,y,617),25,white)
for a,b,r,mat in [(491,618,21,white),(570,591,29,white),(370,513,48,white),(351,370,46,white),
                   (377,394,51,seal),(386,405,53,white),(506,525,36,white)]:
    pipe((10210,5350,a),(10210,5350,b),r,mat,24)
pipe((10236,5350,450),(10320,5350,450),22,white)
pipe((10277,5350,450),(10297,5350,450),28,white)
pipe((10315,5350,450),(10321,5350,450),44,seal)
finish('LIB_F69_Siphon','Сифон мийки',proposal=True)

# Free-standing, tapered open bin on the fixed cabinet floor, removable straight forward.
binmat = material('Bin','647466')
rim = material('Rim','343c39')
liner = material('Liner','292f2f')
rings = [rounded(9960,5380,z,w,d,29) for z,w,d in (
    (110,246,329),(117,258,341),(416,291,385),(419,305,399),
    (438,305,399),(438,276,369),(412,275,368),(125,244,325))]
for a,b,m in zip(rings,rings[1:],(rim,binmat,rim,rim,rim,liner,liner)):
    bridge(a,b,m)
face(rings[-1],liner)
block(9803,9811,5325,5435,413,432,rim)
finish('LIB_F69_SinkBin','Смітник під мийкою')

# Horizontal metal slats, slim gravel boards and individual posts along the three exposed sides.
rail = material('Graphite','393b3b',.43,.32)
slat = material('Louver','555651',.48,.22)
stone = material('Plinth','a99e8c',.87)
cap = material('Coping','787571')
z0=-475


def site(name,title,motion=None,**props):
    finish('LIB_Yard_'+name,title,motion,viewer_exterior_navigation='obstacle',
           viewer_fixed_finish=True,proposal=True,**props)


def fence(name,a,b,c,side=False):
    def panel(l,r,d,D,h,H,m):
        args=(d,D,l,r) if side else (l,r,d,D)
        block(*args,h+z0,H+z0,m)
    panel(a,b,c-62,c+62,0,172,stone)
    panel(a-1,b+1,c-66,c+66,172,197,cap)
    count=math.ceil((b-a)/1950)
    for i in range(count+1):
        u=a+34+(b-a-68)*i/count
        panel(u-34,u+34,c-41,c+41,197,1630,rail)
    for i in range(13):
        panel(a+8,b-8,c-19,c+19,215+109*i,310+109*i,slat)
    panel(a,b,c-43,c+43,1630,1650,rail)
    site(name,'Секція огорожі')


fence('Right',-3470,16050,15225,True)
fence('Rear',5302,15298,16126)
fence('SharedFront',-3530,-340,5374,True)
fence('SharedRear',12370,16050,5374,True)
fence('StreetLeft',5302,6150,-3675)
fence('StreetRight',7630,11240,-3675)
for i,(a,b) in enumerate(((6150,6410),(7470,7630),(11240,11540),(15140,15300))):
    block(a,b,-3795,-3540,z0,1220,stone)
    block(a,b,-3797,-3538,1220,1244,cap)
    if i==1:
        block(a+22,b-22,-3800,-3794,655,860,rail)
        pipe((7550,-3799,720),(7550,-3800,720),21,steel)
    site('Pier'+str(i),'Стовп огорожі')

# One 3.60 m clear opening on the right. The sliding leaf parks behind the fixed
# bay, clear of the pedestrian leaf even with both fully open.
for x in (11476,13300,15102):
    block(x,x+50,-3475,-3415,-417,1150,rail)
for z in (-419,1100):
    block(11476,15152,-3476,-3414,z,z+50,rail)
for i in range(13):
    block(11526,15102,-3466,-3424,-356+i*112,-258+i*112,slat)
site('Gate','Відкатні ворота · 3,60 м',[-3.70,0.,0.,0.,0.,0.,0.])
block(7740,15155,-3457,-3433,-474,-466,rail)
finish('LIB_Yard_Track','Напрямна воріт',viewer_fixed_finish=True,viewer_exterior_navigation='ignore')
for x in (6420,7412):
    block(x,x+48,-3700,-3634,-425,1150,rail)
for z in (-425,1102):
    block(6468,7412,-3700,-3634,z,z+48,rail)
for i in range(11):
    x=6474+85*i
    block(x,x+78,-3693,-3641,-377,1102,oak)
for sign in (-1,1):
    y=-3667+sign*82
    pipe((7315,y,330),(7315,y,850),14,rail)
    for z in (365,815):
        pipe((7315,y,z),(7315,-3667,z),12,rail)
site('Wicket','Хвіртка',[6.424,-3.636,0.,0.,1.,0.,math.radians(90)])


# Original HD sedan study in vehicle coordinates, millimetres from the nose.
# Hyundai 2010 HD owner's manual, section 8, 4505 x 1775 x 1480, wheelbase 2650.
paint = material('Titanium','84939b',.27,.38)
glass = material('Smoked','293842',.17,.38)
rubber = material('Rubber','252629',.83)
black = material('Trim','161b22',.4)
silver = material('Alloy','bec3c5',.28,.52)
red = material('Stop','a32525',.23,.23)
amber = material('Indicator','e5892e',.27)
lamp = material('Lens','d8e2e6',.21,.18)


def interp(keys,y):
    for (a,l),(b,r) in zip(keys,keys[1:]):
        if y <= b:
            return l+(r-l)*max(0,(y-a)/(b-a))
    return keys[-1][1]


def width(y):
    return interp([(0,685),(57,760),(174,821),(401,862),(781,887.5),(1060,882),
                   (1470,871),(2240,870),(3060,878),(3545,887.5),(4000,866),
                   (4320,834),(4445,775),(4505,685)],y)


def belt(y):
    return interp([(0,682),(128,744),(377,792),(725,839),(1150,884),(1450,904),
                   (1850,907),(2330,916),(2900,960),(3420,1022),(3910,1040),
                   (4270,1038),(4420,1010),(4505,925)],y)


def span(y,x):
    # Bumpers curve around the ends.
    return y+(max(0,1-y/630)*100-max(0,1-(4505-y)/500)*86)*(x/887.5)**2


def arch(y):
    d=min(abs(y-905),abs(y-3555))
    if d>347:
        return 166
    return 312+sqrt(347**2-d**2)


def body(y):
    w,h=width(y),belt(y)
    foot=arch(y)
    edge=12 if foot>200 else 0
    section=[(w-95,foot+16),(w-37+edge,foot),(w-25+edge,foot+34),
             (w-10,max(foot+44,323)),(w-5,max(foot+52,h-235)),
             (w,max(foot+60,h-123)),(w-5,h-70),(w-20,h-24),
             (w-53,h),(w-126,h+16),(w*.60,h+33),(w*.31,h+44)]
    return [(s*x,span(y,x),z) for s in (-1,1)
            for x,z in (section if s==-1 else [(0,h+48)]+section[::-1])]


ys={0,22,57,110,174,270,401,480,1230,1400,1550,1900,2250,2630,2910,
    3020,4000,4160,4320,4390,4445,4484,4505}
for axle in (905,3555):
    ys.update((axle-348,axle+348))
    ys.update(axle+347*cos(i*pi/20) for i in range(21))
ys=sorted(ys)
for a,b in zip(ys,ys[1:]):
    bridge(body(a),body(b),paint)
face(body(0)[::-1],paint)
face(body(4505),paint)

# Glazed cabin, separate windscreens and B pillars, rising HD belt line.
roof=[(1170,894,811),(1280,978,796),(1550,1186,743),(1770,1337,683),
      (1870,1382,656),(2010,1410,640),(2220,1423,635),(2345,1425,632),
      (2455,1424,632),(2680,1415,640),(2910,1392,656),(3070,1345,673),
      (3270,1243,708),(3370,1176,725),(3530,1085,750),(3660,1042,786)]


def cabin(y,h,w):
    side=[(width(y)-43,belt(y)-15),(width(y)-56,belt(y)+10),
          (width(y)-68,belt(y)+20),(w+22,h-24),(w,h),(w-46,h+22),
          (w*.60,h+42),(w*.30,h+52)]
    return [(-x,y,z) for x,z in side]+[(0,y,h+55)]+[(x,y,z) for x,z in side[::-1]]


for a,b in zip(roof,roof[1:]):
    y=a[0]
    l,r=cabin(*a),cabin(*b)
    for i in range(16):
        k=min(i,15-i)
        mat=paint
        if k==1: mat=black
        if k==2 and 1280<=y<3370: mat=black if y in (2345,3070) else glass
        if k>=5 and (1280<=y<1870 or 3070<=y<3530): mat=glass
        face([l[i],l[i+1],r[i+1],r[i]],mat)
face(cabin(*roof[0]),paint)
face(cabin(*roof[-1])[::-1],paint)


def ellipse(x,y,z,rx,rz,mat,n=24):
    face([(x+rx*cos(i*2*pi/n),y,z+rz*sin(i*2*pi/n)) for i in range(n)],mat)


# Chrome bar and oval grille badge, tapered lights, lower air intake.
for y,z,w,h in [(-3.,583,382,74),(-3.,326,428,54),(4507.,673,297,89)]:
    face([(-w,y,z+h),(-w+59,y,z-h),(w-59,y,z-h),(w,y,z+h)],black)
    if z==583:
        for dz in (-45,-13,20,54):
            block(-312,312,-5,-2,z+dz,z+dz+(13 if dz==54 else 5),silver if dz==54 else slat)
for y,s,z in [(-5,-1,593),(4508,1,847)]:
    ellipse(0,y+s*2,z,69,34,silver)
    ellipse(0,y+s*3,z,61,26,glass)
    for x in (-30,30):
        pipe((x-11,y+s*4,z-23),(x+11,y+s*4,z+23),5,silver,8)
    pipe((-31,y+s*4,z-8),(31,y+s*4,z+8),5,silver,8)
    plate_z=393 if s<0 else 643
    block(-248,248,y-1,y+1,plate_z-8,plate_z+108,black)
    block(-236,236,y+s*2-1,y+s*2+1,plate_z,plate_z+100,lamp)
    if s>0:
        block(-310,310,4507,4511,776,799,silver)
for sign in (-1,1):
    def panel_face(points,mat):
        face([(sign*x,y,h) for x,y,h in points],mat)

    for m in (0,1):
        curve=[(365,8,534,655),(474,13,522,674),(616,29,533,703),
               (735,78,577,727),(796,179,629,749),(835,320,718,746)] if not m else [
               (390,4498,724,881),(624,4474,706,927),(705,4455,706,937),
               (781,4399,724,954),(827,4308,752,967),(855,4170,790,963),(871,4055,870,946)]
        for j,((x,y,z,h),(X,Y,Z,H)) in enumerate(zip(curve,curve[1:])):
            panel_face([(x,y,z),(X,Y,Z),(X,Y,H),(x,y,h)],red if m else amber if j==4 else lamp)
            pipe((sign*x,y,z),(sign*X,Y,Z),4,black)
            pipe((sign*x,y,h),(sign*X,Y,H),5,black)
            if m:
                panel_face([(x+3,y+3,z+44),(X+3,Y+3,Z+44),(X+3,Y+3,Z+75),(x+3,y+3,z+75)],lamp)
    for x,y,z,r in [(483,7,599,54),(612,22,614,62),(606,31,339,41)]:
        ellipse(sign*x,y,z,r,r*.94,silver)
        ellipse(sign*x,y-1,z,r*.78,r*.76,glass)
        ellipse(sign*x,y-2,z,r*.57,r*.56,lamp)
        ellipse(sign*x,y-3,z,r*.41,r*.40,paint)
        ellipse(sign*x-6,y-4,z+7,r*.22,r*.21,lamp)
    # Rocker mouldings, door shuts ending at the rear arch, and hood creases.
    for a,b in zip(ys,ys[1:]):
        if 110<=a<1230:
            def ridge(u):
                x=width(u)-129
                return (sign*x,span(u,x),belt(u)+18)
            pipe(ridge(a),ridge(b),2.1,slat,6)
    for h,r,mat in [(215,12,paint),(199,6,slat)]:
        pipe((sign*855,1270,h),(sign*855,3200,h),r,mat,8)
    for y in (1360,2400,3295):
        for z,Z in [(224,331),(331,576),(576,belt(y)-125),(belt(y)-125,belt(y)-63),(belt(y)-63,belt(y)-8)]:
            z=max(z,arch(y)+50)
            if Z<=z:
                continue
            def seam(h):
                x=interp([(220,-23),(331,-9),(576,-4),(belt(y)-125,0),
                          (belt(y)-63,-6),(belt(y)-8,-37)],h)
                return (sign*(width(y)+x+2),y,h)
            pipe(seam(z),seam(Z),3,black,6)
    for y in (2160,3050):
        x=sign*(width(y)+2)
        pipe((x,y,belt(y)-103),(x,y+142,belt(y)-103),15,paint)
    pipe((sign*808,1535,955),(sign*947,1560,1002),23,black)
    pipe((sign*883,1560,1010),(sign*994,1560,1010),58,paint,16,47)
    pipe((sign*994,1560,1010),(sign*1015,1560,1010),47,paint,16,21)
    pipe((sign*898,1595,1011),(sign*982,1595,1011),30,glass)
    for y,tread in [(905,1543),(3555,1541)]:
        x=tread*.5
        def hub(a,b,r,mat,R=None):
            pipe((sign*(x+a),y,311),(sign*(x+b),y,311),r,mat,32,R)
        hub(-98,-75,286,rubber,311)
        hub(-75,77,311,rubber)
        hub(77,99,311,rubber,286)
        hub(99,102,218,silver)
        hub(102,103,191,black)
        hub(103,104,146,slat)
        hub(104,112,65,silver)
        hub(112,114,38,rail)
        for j in range(5):
            a=j*2*pi/5
            for t in (-1,1):
                panel_face([(x+109,y+r*cos(a+f*t),311+r*sin(a+f*t))
                       for r,f in [(44,0),(48,.5),(199,.31),(199,.13)]],silver)
            pipe((sign*(x+112),y+49*cos(a),311+49*sin(a)),
                 (sign*(x+115),y+49*cos(a),311+49*sin(a)),8,black,8)
# Keep the measured length including front and rear trim.
lo,hi = min(p[1] for p in vertices),max(p[1] for p in vertices)
def distance(y):
    return interp([(lo,0),(.55,.55),(3.9,3.9),(hi,4.505)],y)
vertices[:]=[(13.10+x,.979+distance(y),z-.475) for x,y,z in vertices]
site('Elantra','Hyundai Elantra HD · 2010',vehicle=True)

# Weld adjacent body panels and smooth only gently curved areas.
car_mesh=patch[-1].data
bm=bmesh.new()
bm.from_mesh(car_mesh)
bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=.00001)
bm.normal_update()
for poly in bm.faces:
    poly.smooth=True
for edge in bm.edges:
    edge.smooth=(edge.is_manifold and edge.calc_face_angle(3.14)<.72
                 and edge.link_faces[0].material_index==edge.link_faces[1].material_index)
bm.to_mesh(car_mesh)
bm.free()

bpy.context.view_layer.update()
bpy.ops.object.select_all(action='DESELECT')
for ob in patch:
    ob.select_set(True)
bpy.ops.export_scene.gltf(filepath=str(tmp/'fittings85.glb'), use_selection=True, export_extras=True,
                          export_format='GLB', export_materials='PLACEHOLDER', export_texcoords=True)
bpy.ops.object.select_all(action='DESELECT')
(tmp/'fittings85.json').write_text(json.dumps(dict(removed=removed, rows=rows, slots=slots, palette=palette)))
scene['room_fittings_revision'] = 85
bpy.ops.wm.save_as_mainfile(filepath=str(tmp/'master85.blend'), relative_remap=False, compress=True)
