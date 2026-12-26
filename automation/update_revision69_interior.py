"""Merge the F interior with r68, preserving the rest of the house and its metadata."""
import json
from pathlib import Path

import numpy as np
from compact_viewer_models import compact
from interior_finishes import finish, replace, in_room
from open_stair_exit_viewer import read_glb, write_glb
from update_revision31_electrical import append_patch

ROOT = Path(__file__).resolve().parents[1]
tmp = ROOT/'.local-preview'
target = ROOT/'House_Browser_Viewer'/'House_Floor_1.glb'
doc, raw = read_glb((tmp/'before69'/target.name).read_bytes())
buf = bytearray(raw)
nodes = doc['nodes']
scene = doc['scenes'][0]
roots = scene['nodes']
roots[:] = [i for i in roots if not replace(nodes[i]['name'])]
old = list(roots)
rev = scene['extras']['electrical_revision']
append_patch(doc,buf,tmp/'F69.glb',1,[],[],rev)
roots[:] = [i for i in roots if nodes[i]['name']!='LIB_F69_Palette']
scene['extras']['interior_revision'] = 69
palette = {m['name'][4:]:i for i,m in enumerate(doc['materials']) if m.get('name','').startswith('F69_')}
# The glTF exporter omits Blender MixRGB tints on shared fabric maps.
for k,c in dict(moss=[.28,.306,.12],clay=[.76,.35,.18],oat=[.848,.708,.553],
                linen=[.83,.694,.56],rug=[.965,.876,.72],oak=[.99,1,1],stone=[.85,.775,.70]).items():
    doc['materials'][palette[k]]['pbrMetallicRoughness']['baseColorFactor'] = c+[1]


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
    p['material'] = palette[key]
    if key not in ('oak','stone','moss','clay','oat','rug','linen'):
        return
    attr = p['attributes']
    x,z,y = array(attr['POSITION']).T
    side = abs(array(attr['NORMAL'])).argmax(axis=1)
    u = np.where(side==2,x,-y)
    v = np.where(side==1,x,z)
    scale = {'oak':(.92,2.12),'stone':(1.4,1.4),'linen':(.39,.39)}.get(key,(.22,.22))
    if key in ('moss','clay','oat','rug'):
        # Use wrapped fabric coordinates where present.
        if 'TEXCOORD_0' in attr:
            uv = array(attr['TEXCOORD_0'])*6
        else:
            uv = np.stack((u/.22,v/.22),axis=1)
    else:
        uv = np.stack((u/scale[0],1-v/scale[1]),axis=1)
    attr['TEXCOORD_0'] = add(uv,True)


for i in old:
    n = nodes[i]
    name = n['name']
    if 'mesh' not in n:
        continue
    if name.startswith('R15_Hood_Door_'):
        right = name.endswith('0')
        n.setdefault('extras',{}).update(cabinet_motion=[10.022,6.194 if right else 7.086,0,0,1,0,
            float(np.deg2rad(85 if right else -85))],cabinet_group='Hood'+name[-1],label_uk='Шафа витяжки')
    parts = doc['meshes'][n['mesh']]['primitives']
    for p in list(parts):
        label = doc['materials'][p['material']]['name']
        key = finish(name,label)
        if key:
            paint(p,key)
        if name=='Walls' or name=='PART_R_L1_FLOOR' and 'Warm_Stone' in label:
            idx = array(p['indices']).reshape(-1,3)
            centers = array(p['attributes']['POSITION'])[idx].mean(1)
            mask = np.array([in_room(x,-y) for x,z,y in centers])
            if not mask.any():
                continue
            room = {**p,'attributes':p['attributes'].copy(),'indices':add(idx[mask])}
            paint(room,'ivory' if name=='Walls' else 'stone')
            parts.append(room)
            if mask.all():
                parts.remove(p)
            else:
                p['indices'] = add(idx[~mask])

doc['buffers'][0]['byteLength'] = len(buf)
doc,binary,report = compact(doc,buf)
print(report)
target.write_bytes(write_glb(doc,binary))
