"""Apply the floor finishes and shared stair material to copies of the r69 GLBs."""
from pathlib import Path
import numpy as np
from compact_viewer_models import compact
from ground_finishes import finish, moves, replaced
from open_stair_exit_viewer import read_glb, write_glb
from update_revision31_electrical import append_patch

ROOT=Path(__file__).resolve().parents[1]
tmp=ROOT/'.local-preview'

def array(index):
    a = doc['accessors'][index]
    view = doc['bufferViews'][a['bufferView']]
    dtype = np.dtype({5126:'<f4',5125:'<u4',5123:'<u2',5121:'u1'}[a['componentType']])
    size = {'VEC3':3,'VEC2':2,'SCALAR':1}[a['type']]
    return np.ndarray((a['count'],size),dtype,buf,
        a.get('byteOffset',0)+view.get('byteOffset',0),
        (view.get('byteStride',size*dtype.itemsize),dtype.itemsize)).copy()


def add(a,uv=False):
    buf.extend(bytes((-len(buf))%4))
    data = a.astype('<f4' if uv else '<u4').tobytes()
    doc['bufferViews'].append(dict(buffer=0,byteLength=len(data),byteOffset=len(buf),target=34962 if uv else 34963))
    buf.extend(data)
    doc['accessors'].append(dict(bufferView=len(doc['bufferViews'])-1,componentType=5126 if uv else 5125,
                                 count=len(a) if uv else a.size,type='VEC2' if uv else 'SCALAR'))
    return len(doc['accessors'])-1




def paint(p,key):
    p['material']=palette[key]
    if key not in {'oak','linen','stone','moss','rug'}:return
    attr=p['attributes']
    x,z,y=array(attr['POSITION']).T
    side=abs(array(attr['NORMAL'])).argmax(axis=1)
    u=np.where(side==2,x,-y)
    v=np.where(side==1,x,z)
    a,b={'oak':(.92,2.12),'stone':(1.4,1.4),'linen':(.39,.39)}.get(key,(.22,.22))
    attr['TEXCOORD_0']=add(np.stack((u/a,1-v/b),axis=1),True)


def surface(parts,p,selected,key):
    idx=array(p['indices']).reshape(-1,3)
    triangles=array(p['attributes']['POSITION'])[idx]
    mask=selected(*triangles.mean(axis=1).T)
    if not mask.any():return
    if mask.all():
        paint(p,key)
    else:
        highlight={**p,'attributes':p['attributes'].copy(),'indices':add(idx[mask])}
        paint(highlight,key)
        parts.append(highlight)
        p['indices']=add(idx[~mask])


for level in (1,2):
    target=ROOT/'House_Browser_Viewer'/f'House_Floor_{level}.glb'
    doc,raw=read_glb((tmp/'before70'/target.name).read_bytes())
    buf=bytearray(raw)
    scene=doc['scenes'][0]
    roots=scene['nodes']
    nodes=doc['nodes']
    if level==1:
        # Separate the glass leaf from the static jamb without changing its mesh.
        for node in list(nodes):
            if node['name']=='PART_DESIGN_Entry':
                node['name']='LIB_Door_L1_TERRACE_DOOR_Rails'
            if node['name']=='PART_R_L1_DOORS':
                parts=doc['meshes'][node['mesh']]['primitives']
                glass=[p for p in parts if doc['materials'][p['material']]['name']=='WEB_glass']
                assert len(glass)==1
                parts.remove(glass[0])
                roots.append(len(nodes))
                nodes.append(dict(name='LIB_Door_L1_TERRACE_DOOR_Leaf',mesh=len(doc['meshes']),extras=dict(floor=1)))
                doc['meshes'].append(dict(primitives=glass))
    count=len(nodes)
    if level==1:
        roots[:]=[i for i in roots if not replaced(nodes[i]['name'])]
    old=list(roots)
    append_patch(doc,buf,tmp/'F70.glb',level,[],[],scene['extras']['electrical_revision'])
    # Upper floor uses just the shared staircase materials.
    if level==2:roots[:]=old
    scene['extras']['interior_revision']=70
    palette={}
    for i,m in enumerate(doc['materials']):
        if m['name'].startswith('F69_'):
            palette.setdefault(m['name'][4:],i)
    for n in nodes[count:]:
        if 'mesh' not in n:continue
        for p in doc['meshes'][n['mesh']]['primitives']:
            name=doc['materials'][p['material']]['name']
            if name.startswith('F69_'):p['material']=palette[name[4:]]
    if level==2:
        doc['materials'][palette['oak']]['pbrMetallicRoughness']['baseColorFactor']=[.99,1,1,1]
    for i in range(count):
        n=nodes[i]
        name=n['name']
        if 'mesh' not in n or (level==1 and replaced(name)):continue
        if level==2 and not name.startswith(('R_STAIR_','Walls','R_L2_STAIR_REVEAL','R_L2_STAIR_INFILL')):continue
        if name=='R11_Side_Pantry_Sliding_Pull_0':
            # The rear sliding leaf uses a flush grip behind the front leaf.
            n.setdefault('scale',[1,1,1])[2]=1/9
            n['translation'][2]=-3.515
        if level==1 and moves(name):n.setdefault('extras',{}).update(moves(name))
        parts=doc['meshes'][n['mesh']]['primitives']
        for p in list(parts):
            m=doc['materials'][p['material']]['name']
            if name=='Walls' and level==2:
                surface(parts,p,lambda x,h,y:(x>=5.488)&(x<=6.493)&(-y>=7.408)&(-y<=11.832),'ivory')
                continue
            key=finish(name,m)
            if key:paint(p,key)
            if name=='R_STAIR_Flight_61':
                idx=array(p['indices']).reshape(-1,3)
                v=array(p['attributes']['POSITION'])[idx]
                normal=np.cross(v[:,1]-v[:,0],v[:,2]-v[:,0])
                top=normal[:,1]>.55*np.linalg.norm(normal,axis=1)
                if top.any() and not top.all():
                    parts.append({**p,'indices':add(idx[~top]),'material':palette['ivory']})
                    p['indices']=add(idx[top])
    doc['buffers'][0]['byteLength']=len(buf)
    doc,binary,report=compact(doc,buf)
    print(level,report)
    target.write_bytes(write_glb(doc,binary))
