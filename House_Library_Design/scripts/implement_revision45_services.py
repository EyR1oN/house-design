"""Build proposed equipment from a preserved revision 44 checkout, then export add-only patches."""
import bpy
import json
from math import pi
from mathutils import Vector, Matrix
from pathlib import Path

P = Path(__file__).resolve().parents[1]
work = P.parent / '.local-preview'
base = work / 'pre-revision45'
master = 'House_Library_Design.blend'
bpy.ops.wm.open_mainfile(filepath=str(base / master))
scene = bpy.context.scene
assert scene['electrical_revision'] == 44
items = json.loads((base / 'placements.json').read_text(encoding='utf8'))
points = json.loads((base / 'electrical_points.json').read_text(encoding='utf8'))
patch = {1: [], 2: []}
library = {}
angles = {'N':0, 'E':-pi/2, 'W':pi/2, 'S':pi, 'DOWN':0}


def layer(f):
    bpy.context.window.view_layer = scene.view_layers[['Ground_Design','Upper_Design'][f-1]]
    bpy.context.view_layer.update()


def finish(name, rgb, metallic=0, rough=.43):
    m = bpy.data.materials.new('R45 '+name)
    m.diffuse_color = (*rgb,1)
    m.metallic = metallic
    m.roughness = rough
    return m


ivory = finish('Porcelain',(.85,.83,.78))
pearl = finish('Pearl',(.64,.64,.61),.18)
slate = finish('Graphite',(.046,.054,.063),.18)
ink = finish('Soft black',(.011,.015,.019))
glass = finish('Smoked glass',(.009,.024,.037),.34,.16)
alum = finish('Aluminium',(.28,.31,.33),.72)
aqua = finish('Jade',(.08,.63,.52),.1)
amber = finish('Warm diffuser',(.87,.68,.42))
brass = finish('Satin brass',(.39,.26,.14),.63)
led = bpy.data.objects['R3_LED_Living_East']
# Reuse the house's linear LED mesh, normalized for the two short cabinet strips.
strip = led.data.copy()
extent = [max(v.co[i] for v in strip.vertices)-min(v.co[i] for v in strip.vertices) for i in range(3)]
for v in strip.vertices:
    v.co = Vector((v.co.y/extent[1], v.co.x/extent[0], -v.co.z/extent[2]))
strip.materials.clear()
strip.materials.append(amber)


class Fixture:
    """Local +Y points out of the mounting surface. All scene parts are independent GLB roots."""
    def __init__(self, key, room, pos, face, kind, purpose, group, *, portable=0):
        self.key, self.room, self.face, self.kind = key, room, face, kind
        self.f = portable or int(key[1])
        self.parts = []
        self.rot = Matrix.Rotation(angles[face],4,'Z')
        x,y,z = pos
        self.origin = Vector((x,y,z+3.2*(self.f-1)))
        self.collection = bpy.data.collections['Electrical_L'+str(self.f) if not portable else
                                               ('DESIGN_Lighting_Decor' if self.f==1 else 'DESIGN_Office')]
        self.row = None
        if not portable:
            self.row = dict(id=key,level=self.f,room=room,x_m=x,y_m=y,height_aff_m=z,
                            type=kind,modules=1,face=face,purpose=purpose,proposed_group=group,
                            status='PROPOSED_NOT_AS_BUILT')
            points.append(self.row)

    def add(self, obj, suffix):
        obj.name = self.key + ('_'+suffix if suffix else '')
        self.collection.objects.link(obj)
        if self.row:
            r = self.row
            for k,v in dict(point_id=self.key,room=self.room,device_type=self.kind,
                    electrical_point=True,level=self.f,purpose=r['purpose'],modules=1,
                    wall_face=self.face,circuit_group_proposed=r['proposed_group'],
                    height_above_finished_floor_m=r['height_aff_m'],revision=45).items():
                obj[k] = v
            if self.kind=='LIGHT_POINT':
                obj['viewer_fixed_light'] = True
        self.parts.append(obj)
        patch[self.f].append(obj)
        return obj

    def clone(self, template, normal):
        src = sorted((o for o in scene.objects if o.name==template or o.name.startswith(template+'_')),
                     key=lambda o:o.name)
        root = bpy.data.objects[template]
        transform = (Matrix.Translation(self.origin) @ self.rot @ Matrix.Rotation(-angles[normal],4,'Z')
                     @ Matrix.Translation(-root.location))
        for old in src:
            obj = self.add(old.copy(),old.name[len(template):].lstrip('_'))
            obj.matrix_world = transform @ old.matrix_world
            if 'installation_detail' in obj:
                del obj['installation_detail']
        return self

    def geom(self, tag, local, dims, mat, edge=.002, shape='box', rot=None):
        if shape=='strip':
            ob = bpy.data.objects.new(tag,strip)
        else:
            if shape=='box':
                bpy.ops.mesh.primitive_cube_add(size=1)
            elif shape=='ball':
                bpy.ops.mesh.primitive_uv_sphere_add(segments=32,ring_count=16,radius=.5)
            else:
                bpy.ops.mesh.primitive_cylinder_add(vertices=48,radius=.5,depth=1)
            ob = bpy.context.object
            for c in list(ob.users_collection):
                c.objects.unlink(ob)
            ob.data.materials.append(mat)
            if shape!='box':
                for poly in ob.data.polygons:
                    poly.use_smooth = shape=='ball' or len(poly.vertices)==4
        self.add(ob,tag)
        if shape=='strip':
            ob.scale = dims
        else:
            ob.data.transform(Matrix.Diagonal((*dims,1)))
        ob.location = self.origin + self.rot.to_3x3() @ Vector(local)
        ob.rotation_euler = (self.rot @ (rot or Matrix.Identity(4))).to_euler()
        if edge and shape not in ('ball','strip'):
            bev = ob.modifiers.new('Round edges','BEVEL')
            bev.width, bev.segments, bev.harden_normals = edge, 4, True
        return ob

    def disk(self,tag,pos,dia,depth,mat,edge=.001,normal=(0,0,1)):
        return self.geom(tag,pos,(dia,dia,depth),mat,edge,'round',
                         Vector(normal).to_track_quat('Z','Y').to_matrix().to_4x4())

    def register(self, label, role, asset=None, **meta):
        bpy.context.view_layer.update()
        verts=[o.matrix_world@Vector(v) for o in self.parts for v in o.bound_box]
        bounds=[[round(min(v[i] for v in verts),5),round(max(v[i] for v in verts),5)] for i in range(3)]
        items.append(dict(label=label,role=role,level=self.f,group=self.room,bounds=bounds,
                          objects=[o.name for o in self.parts],**meta))
        if asset and asset not in library:
            col=bpy.data.collections.new('House • '+asset)
            col.asset_mark()
            for part in self.parts:
                ob=part.copy()
                for prop in list(ob.keys()):
                    del ob[prop]
                col.objects.link(ob)
                ob.matrix_world=self.rot.inverted()@Matrix.Translation(-self.origin)@part.matrix_world
            library[asset]=col
        return bounds


def socket(key, room, pos, side, purpose, group):
    return Fixture(key,room,pos,side,'SOCKET',purpose,group).clone('E1_093_SOCKET','N')


def vacuum(f, room, pos, face, outlet):
    # Compact charging dock, not an auto-empty tower.
    v=Fixture('LIB_Robot_'+str(f),room,pos,face,None,None,None,portable=f)
    v.geom('Dock',(0,.048,.081),(.204,.092,.161),ivory,.018)
    v.geom('Window',(0,.094,.073),(.176,.012,.081),glass,.005)
    v.geom('DockBase',(0,.111,.004),(.206,.215,.008),slate)
    v.disk('Drive',(0,.263,.036),.326,.048,ink,.005)
    v.disk('Bumper',(0,.263,.062),.35,.057,pearl,.007)
    v.disk('Gasket',(0,.263,.089),.343,.005,slate)
    v.disk('Lid',(0,.263,.094),.341,.009,ivory,.004)
    v.disk('ScannerBase',(0,.216,.105),.085,.016,ink)
    v.disk('Scanner',(0,.216,.119),.081,.016,ivory,.004)
    v.disk('Ring',(0,.216,.128),.065,.003,brass)
    v.disk('Cap',(0,.216,.130),.059,.004,ivory)
    v.geom('Control',(0,.342,.1),(.052,.021,.004),slate)
    for n in (-1,1):
        v.disk('Key'+str(n),(.012*n,.342,.102),.009,.002,pearl)
    v.geom('Lidar',(0,.436,.059),(.061,.007,.022),glass)
    v.register('Robot_Dock_'+str(f),'robot_vacuum','Robot vacuum and low dock',
               power_point=outlet,note='Illustrative Ø350 mm vacuum, compact 161 mm dock.')


def wifi(key,room,x,y):
    h=2.876 if key[1]=='1' else 2.676
    a=Fixture(key,room,(x,y,h),'DOWN','WIFI','Ceiling Wi-Fi access point','LAN_POE')
    a.disk('',(0,0,0),.177,.037,ivory,.012)
    a.disk('Face',(0,0,-.016),.15,.012,ivory,.005)
    a.disk('Halo',(0,0,-.023),.045,.002,aqua)
    a.disk('Cap',(0,0,-.024),.041,.002,pearl)
    a.register('Wireless_'+key[1],'wireless_access_point','Ceiling AP')


def split(key,room,pos,side):
    a=Fixture(key,room,pos,side,'AC','Proposed indoor unit, final services pending','AC_'+room.upper())
    a.geom('',(0,0,0),(.868,.204,.276),ivory,.044)
    a.geom('Panel',(0,.086,.026),(.850,.048,.191),ivory,.019)
    a.geom('Mouth',(0,.091,-.093),(.763,.027,.061),ink,.011)
    a.geom('Deflector',(0,.107,-.104),(.758,.025,.035),pearl,.008,
           rot=Matrix.Rotation(-.35,4,'X'))
    a.geom('Pilot',(-.345,.111,-.043),(.028,.002,.004),aqua,.0008)
    for j in range(5):
        a.geom('Intake'+str(j),(0,-.064+j*.023,.138),(.734,.008,.002),slate,.0005)
    a.register('AirConditioner_'+room,'indoor_unit','Indoor split unit',
               note='Planning envelope only. Equipment, condensate, outdoor unit and power specification pending.')


def camera(key,pos,side,target,aim):
    a=Fixture(key,'Exterior',pos,side,'CAMERA',target,'LAN_POE')
    n=Vector(aim).normalized()
    a.disk('',(0,0,0),.132,.036,ivory,.006,(0,1,0))
    a.geom('Turret',(0,.052,0),(.123,.130,.123),ivory,0,'ball')
    for tag,depth,r,t,mat in [('Rim',.048,.094,.022,slate),('Dome',.060,.082,.009,glass),
                            ('Lens',.066,.044,.006,alum),('Optics',.07,.035,.006,glass)]:
        a.disk(tag,Vector((0,.052,0))+n*depth,r,t,mat,.001,n)
    a.register('Camera_'+key,'poe_camera','Outdoor turret',purpose=target)


def night(key,room,pos,face,span=0):
    a=Fixture(key,room,pos,face,'LIGHT_POINT','Low night light with local motion and dusk sensing','NIGHT_'+room.upper())
    if span:
        a.geom('',(0,0,0),(span,.019,.009),alum,.002)
        lens=a.geom('Lens',(0,.002,-.005),(span-.006,.015,.003),amber,0,'strip')
    else:
        a.geom('',(0,0,0),(.104,.014,.062),pearl,.005)
        a.geom('Shade',(0,.007,.008),(.097,.01,.040),ivory,.004)
        lens=a.geom('Lens',(0,.008,-.014),(.079,.006,.008),amber,.002)
    a.disk('Sensor',(.036,.012,.004),.008,.004,glass,.0005,(0,1,0))
    lens['night_diffuser']=True
    lens['night_face']=face
    lens['night_strip']=bool(span)
    a.register('Night_'+key,'night_light','Linear guide' if span else 'Low guide')

layer(1)
vacuum(1,'Stair_storage',(5.50,8.33,.002),'E','E1_021_SOCKET')
socket('E1_116_SOCKET','Entry',(6.795,.2056,.145),'N','General use under bench','GROUND_GENERAL')
for key, use in [('E1_021_SOCKET', 'Robot charging in stair storage'),
                 ('E2_034_SOCKET', 'Robot dock and media equipment')]:
    next(r for r in points if r['id']==key)['purpose']=use
    bpy.data.objects[key]['purpose']=use
reserve=Fixture('E1_115_RESERVE','Entry',(7.91,.214,.715),'N','RESERVE',
                'Backup power interface location only, no live connector specified','BACKUP_RESERVE')
reserve.geom('',(0,0,0),(.151,.028,.112),ivory,.006)
reserve.geom('Blank',(0,.016,0),(.135,.005,.098),pearl)
reserve.geom('Badge',(0,.02,0),(.04,.003,.01),slate)
reserve.row['installation_detail']='Blank service location only. Transfer and protection by the electrical designer for the selected source.'
battery=Fixture('LIB_PortablePower','Entry',(7.89,.49,0),'N',None,None,None,portable=1)
battery.geom('Body',(0,0,.163),(.39,.267,.294),slate,.022)
battery.geom('Top',(0,0,.306),(.39,.266,.032),alum,.013)
battery.geom('Foot',(0,0,.012),(.378,.257,.024),ink,.008)
battery.geom('Display',(0,.134,.231),(.334,.009,.097),glass,.004)
battery.geom('Bar',(0,.140,.235),(.062,.003,.012),aqua,.001)
for i in range(3):
    battery.disk('Outlet'+str(i),(-.107+i*.107,.134,.099),.074,.008,ink,.002,(0,1,0))
    battery.disk('Cover'+str(i),(-.107+i*.107,.139,.099),.064,.005,alum,.002,(0,1,0))
for i in (-1,1):
    battery.geom('Grip'+str(i),(.197*i,0,.258),(.027,.164,.042),ink,.01)
    for j in range(7):
        battery.geom('Vent%d_%d'%(i,j),(.195*i,-.078+.026*j,.13),(.004,.012,.115),ink,.001)
battery.register('Portable_Backup','ecoFlow_placeholder','Portable power station',
                 note='Illustrative clearance model. Brand and capacity do not specify an electrical interface.')
for item in items:
    if item['label']=='Entry_Backup_Power_Reserve':
        item['note']='Clearance for a removable station. Replacement by another approved system subject to electrical design.'
ev=Fixture('E1_117_EV','Exterior',(10.59,-.242,.72),'S','EV',
           'Future EV charger on driveway side of entry column','EV_FUTURE')
ev.geom('',(0,0,0),(.244,.124,.39),slate,.041)
ev.geom('Fascia',(0,.05,.005),(.233,.048,.37),ivory,.023)
ev.geom('Display',(0,.074,.085),(.131,.008,.069),glass,.004)
ev.geom('Indicator',(0,.079,.086),(.081,.002,.006),aqua,.0009)
ev.disk('Inlet',(0,.077,-.064),.115,.026,ink,.004,(0,1,0))
ev.disk('Cap',(0,.093,-.064),.098,.015,slate,.004,(0,1,0))
ev.register('EV_Future','charger_reserve','EV wallbox',note='Future position only, 1.20 m above grade. No cable or live supply.')
ev.row['installation_detail']='Front of column. Finished grade -0.48 m. Verify support, available power and installation.'
split('E1_118_AC','Living',(10.298,8.23,2.53),'W')
hub=Fixture('E1_120_LAN','Entry',(5.62,2.71,2.42),'E','LAN','Communications cabinet in upper wardrobe compartment','LAN')
hub.geom('',(0,0,0),(.436,.226,.345),slate,.013)
hub.geom('Door',(0,.114,0),(.42,.008,.33),alum,.003)
for j in range(7):
    hub.geom('Slot'+str(j),(0,.12,.064+.011*j),(.332,.004,.005),ink,.001)
hub.geom('Switch',(0,.12,-.055),(.346,.005,.054),glass)
for i in range(12):
    hub.geom('Port'+str(i),(-.145+.0264*i,.124,-.052),(.017,.004,.014),pearl,.001)
hub.register('Entry_Network','network_cabinet','Network cabinet',
             note='Reserve a ventilated, accessible service bay for ONT, router and PoE switch. Five existing runs plus two APs and three cameras.')
socket('E1_121_SOCKET','Entry',(5.4956,3.055,2.40),'E','Network equipment power provision','NETWORK_POWER')
wifi('E1_122_WIFI','Kitchen',7.23,6.72)
night('L1_133','Entry',(6.99,.672,.276),'N',.60)
for i,(y,h) in enumerate([(11.28,.78),(10.52,1.12),(9.72,1.82),(8.92,2.54),(8.29,3.07)]):
    night('L1_'+str(134+i),'Stairs',(5.497,y,h),'E')
layer(2)
vacuum(2,'Bedroom',(6.62,10.16,.002),'E','E2_034_SOCKET')
split('E2_119_AC','Office',(9.49,5.258,2.39),'S')
wifi('E2_123_WIFI','Upper_Hall',7.58,6.79)
camera('E2_124_CAMERA',(10.19,-.356,.52),'S','Driveway',(0,1,-.63))
camera('E2_125_CAMERA',(11.956,3.62,.47),'E','Side passage',(-.93,.41,-.65))
camera('E2_126_CAMERA',(11.31,12.386,.45),'N','Back garden',(-.44,1,-.66))

for room,face,light,plug,switch,side,num in [
    ('Bedroom','N',(10.376,12.368,1.97),(10.376,12.3735,.54),(8.84,11.8245,1.05),'S',127),
    ('Office','S',(11.37,2.012,1.97),(11.37,2.0065,.54),(10.4445,1.41,.79),'W',130)]:
    circuit='BALCONY_'+room.upper()
    lamp=Fixture(f'L2_{num}',room+'_Balcony',light,face,'LIGHT_POINT','Balcony light',circuit)
    lamp.clone('L1_103','E')
    src=next(item for item in items if item['label']=='PORCH_LIGHT')
    lamp.register(circuit,'sconce',source_url=src.get('source_url'),license=src.get('license'))
    plugpoint=socket(f'E2_{num+1}_SOCKET',room+'_Balcony',plug,face,'Covered balcony outlet','OUTDOOR_GENERAL')
    plugpoint.geom('Lid',(0,.015,0),(.083,.011,.081),pearl,.005)
    plugpoint.geom('Hinge',(0,.014,.041),(.08,.016,.01),alum)
    Fixture(f'E2_{num+2}_SWITCH',room,switch,side,'SWITCH','Balcony light',circuit).clone('E1_020_SWITCH','E')
night('L2_139','Stairs',(5.497,7.76,.165),'E')
night('L2_140','Upper_Hall',(7.037,6.39,.21),'E')
night('L2_141','Upper_Hall',(7.037,4.76,.21),'E')
night('L2_142','Bedroom',(8.02,8.527,.17),'N')
night('L2_143','Upper_Bath',(9.75,5.953,.335),'N',.677)

for floor in (1,2):
    layer(floor)
    bpy.ops.object.select_all(action='DESELECT')
    for o in patch[floor]:
        assert o.visible_get(),o.name
        o.select_set(True)
    bpy.ops.export_scene.gltf(filepath=str(work / f'revision45_floor{floor}.glb'),
        use_selection=True,export_format='GLB',export_extras=True,export_apply=True,
        export_cameras=False,export_lights=False)

bpy.data.libraries.write(str(work/'Equipment45.blend'),set(library.values()),fake_user=True,compress=True)
scene['electrical_revision']=45
scene['interior_revision']='LIBRARY 45.0 service provisions and night lighting'
scene['heating_intent']='Underfloor heating proposed throughout both floors, no circuits or manifolds specified.'
bpy.context.preferences.filepaths.save_version=0
# Preserve relative project paths when saving to a temporary file for QA.
bpy.ops.wm.save_as_mainfile(filepath=str(work/'revision45.blend'),compress=True,relative_remap=False)
for name,data in [('placements',items),('electrical_points',points)]:
    (work/f'{name}45.json').write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
print('R45',len(points),'points',len(items),'placements',len(library),'assets')
