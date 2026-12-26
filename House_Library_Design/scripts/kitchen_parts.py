"""Shared Blender mesh primitives for the kitchen, in millimetres."""
import bpy, bmesh, math
from mathutils import Vector


def init(collection, mats, revision):
    global objects, catalog
    objects, catalog = [], []
    Unit.collection, Unit.mats, Unit.revision = collection, mats, revision
    return objects, catalog


axes = {'window':((0,-1,0),(1,0,0)), 'tall':((-1,0,0),(0,-1,0)),
        'bar':((1,0,0),(0,1,0)), 'tv':((0,1,0),(-1,0,0))}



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

    def offset(self, a, b):
        return a, b

    def part(self,mat,result,center,dims,rounding=0,axis=2):
        bm = self.bm
        verts = result['verts']
        for v in verts:
            a,b,c = v.co
            if axis==0:
                a,b,c = c,a,b
            if axis==1:
                a,b,c = b,c,a
            x,y,z = (q+d*t/2 for q,d,t in zip(center,dims,(a,b,c)))
            v.co = self.point(*self.offset(x,y),z)
        if mat not in self.used:
            self.used.append(mat)
        edges = {e for v in verts for e in v.link_edges}
        for e in edges:
            for f in e.link_faces:
                f.material_index = self.used.index(mat)
        if rounding:
            for e in edges:
                for f in e.link_faces:f.normal_update()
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
            me.materials.append(self.mats[m])
        self.bm.normal_update()
        self.bm.to_mesh(me)
        self.bm.free()
        ob = bpy.data.objects.new(name,me)
        self.collection.objects.link(ob)
        uv_map(ob)
        ob['level'] = ob['floor'] = 1
        ob['design_status'] = 'PROPOSED_INTERIOR'
        ob['revision'] = self.revision
        ob['label_uk'] = self.title
        if self.motion:
            ob['cabinet_motion'] = self.motion
        objects.append(ob)
        box = [[round(min(v.co[j] for v in me.vertices),4),round(max(v.co[j] for v in me.vertices),4)] for j in range(3)]
        catalog.append(dict(label=name.removeprefix("LIB_"),name=self.title,bounds=box,motion=self.motion))

    def slide(self,mm):
        return [*map(float,-self.v*(mm*.001)),0.,0.,0.,0.]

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


def plate(u,mat,x,v,h,r):
    """Shallow ceramic profile with a rounded rim, revolved around local u."""
    profile = [(-8,.47),(-6,.69),(5,.975),(7,1),(10,.99),(10,.96),(-2,.66),(-3,.47)]
    if mat not in u.used:u.used.append(mat)
    rings=[]
    for dx,ratio in profile:
        ring=[]
        for i in range(32):
            a=i*math.pi/16
            ring.append(u.bm.verts.new(u.point(x+dx,v+ratio*r*math.cos(a),h+ratio*r*math.sin(a))))
        rings.append(ring)
    def face(vertices):
        u.bm.faces.new(vertices).material_index=u.used.index(mat)
    face(rings[0][::-1])
    for a,b in zip(rings,rings[1:]):
        for i in range(len(a)):face([a[i-1],a[i],b[i],b[i-1]])
    face(rings[-1])
