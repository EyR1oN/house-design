"""Integrate r74 into the second floor only, preserving packed library geometry."""
import json
from copy import deepcopy
from pathlib import Path
import numpy as np
from compact_viewer_models import compact
from upper_finishes import finish, REPLACED, balcony, motion
from open_stair_exit_viewer import read_glb,write_glb
from update_revision31_electrical import append_patch

ROOT=Path(__file__).resolve().parents[1]
tmp=ROOT/'.local-preview'
src=tmp/'before74'
target=ROOT/'House_Browser_Viewer'/'House_Floor_2.glb'
doc,raw=read_glb((src/target.name).read_bytes())
buf=bytearray(raw)
nodes=doc['nodes']
scene=doc['scenes'][0]
roots=scene['nodes']
lamps=('LIB_Office_Task_Lamp_', 'LIB_Child_Task_Lamp')
roots[:]=[i for i in roots if not nodes[i]['name'].startswith(REPLACED+lamps+('LIB_Upper_Bath_Tub',))]
old=roots.copy()
append_patch(doc,buf,tmp/'F74.glb',2,[],[],scene['extras']['electrical_revision'])
roots[:]=[i for i in roots if nodes[i]['name']!='LIB_F74_Palette']
scene['extras']['interior_revision']=74
palette={m['name'][4:]:i for i,m in enumerate(doc['materials']) if m.get('name','').startswith(('F69_','F70_','F74_'))}
for k,c in dict(moss=[.28,.306,.12],clay=[.76,.35,.18],oat=[.848,.708,.553],
                linen=[.83,.694,.56],rug=[.965,.876,.72],oak=[.99,1,1],stone=[.85,.775,.70]).items():
    doc['materials'][palette[k]]['pbrMetallicRoughness']['baseColorFactor']=c+[1]

def array(index):
    a = doc['accessors'][index]
    view = doc['bufferViews'][a['bufferView']]
    dtype = np.dtype({5126:'<f4',5125:'<u4',5123:'<u2',5121:'u1'}[a['componentType']])
    size = {'VEC3':3,'VEC2':2,'SCALAR':1,'VEC4':4}[a['type']]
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




# The balcony glass and frame were exported as parts of three different meshes.
# Keep the fixed jambs in place and give each hinged panel its own local bounds.
leaves={'FRONT':[],'REAR':[]}
def subset(p,idx):
    keys,remap=np.unique(idx.flatten(),return_inverse=True)
    attrs={}
    for name,i in p['attributes'].items():
        ar=array(i)[keys].astype('<f4')
        buf.extend(bytes((-len(buf))%4))
        doc['bufferViews'].append(dict(buffer=0,byteLength=ar.nbytes,byteOffset=len(buf),target=34962))
        buf.extend(ar.tobytes())
        a=dict(bufferView=len(doc['bufferViews'])-1,componentType=5126,count=len(ar),type=doc['accessors'][i]['type'])
        if name=='POSITION':a.update(min=ar.min(0).tolist(),max=ar.max(0).tolist())
        attrs[name]=len(doc['accessors'])
        doc['accessors'].append(a)
    return dict(p,attributes=attrs,indices=add(remap))

# Keep shared vertex buffers, but give differently finished instances their
# own primitive descriptors before assigning a material to any of them.
variants={}
for i in old:
    node=nodes[i]
    if 'mesh' not in node:continue
    idx=node['mesh']
    mesh=doc['meshes'][idx]
    key=tuple(finish(node['name'],doc['materials'][p['material']]['name']) for p in mesh['primitives'])
    choices=variants.setdefault(idx,{})
    if choices and key not in choices:
        choices[key]=len(doc['meshes'])
        doc['meshes'].append(deepcopy(mesh))
    node['mesh']=choices.setdefault(key,idx)

for i in old:
    node=nodes[i]
    name=node['name']
    if 'mesh' not in node:continue
    meta=motion(name)
    if meta:node.setdefault('extras',{}).update(meta)
    parts=doc['meshes'][node['mesh']]['primitives']
    for p in list(parts):
        label=doc['materials'][p['material']]['name']
        if name=='PART_R_L2_DOORS' and label=='WEB_glass':
            idx=array(p['indices']).reshape(-1,3)
            mask=array(p['attributes']['POSITION'])[idx].mean(1)[:,0]>9
            leaves['FRONT'].append(subset(p,idx[mask]))
            leaves['REAR'].append(subset(p,idx[~mask]))
            parts.remove(p)
            continue
        if name in ('PART_DESIGN_Bedroom','PART_DESIGN_Office') and 'Exterior door leaf' in label:
            leaves['FRONT' if name.endswith('Office') else 'REAR'].append(p)
            parts.remove(p)
            continue
        if name=='LIB_Upper_Bath_Vanity':
            idx=array(p['indices']).reshape(-1,3)
            high=array(p['attributes']['POSITION'])[idx][:,:,1].min(1)>.695
            p.update(subset(p,idx[high]))
        key=finish(name,label)
        if key:paint(p,key)
        if label in ('F69_oak','F69_dark','F69_ivory'):p['material']=palette[label[4:]]

for side,parts in leaves.items():
    assert len(parts)==2
    roots.append(len(nodes))
    nodes.append(dict(name='LIB_Door_L2_'+side+'_BALCONY_DOOR_Leaf',mesh=len(doc['meshes']),
                      extras=dict(floor=2,**balcony(side))))
    doc['meshes'].append(dict(primitives=parts))
# Remove empty room aggregates after migrating the last piece of furniture.
roots[:]=[i for i in roots if not (nodes[i]['name'].startswith('PART_DESIGN_') and
          'mesh' in nodes[i] and not doc['meshes'][nodes[i]['mesh']]['primitives']
          and not nodes[i].get('children'))]
assert len(set(nodes[i]['name'] for i in roots))==len(roots)
# The fitted backing must have an even reveal in both dimensions.
rows=json.loads((tmp/'F74.json').read_bytes())
boxes={row['label']:row['bounds'] for row in rows}
assert np.allclose(boxes['Upper_Bath_Tub'],[[10.576,11.366],[5.5,7.37],[3.2,3.923]],atol=.0005)
# A full-depth apron would seal the bowl even with correct outer bounds.
tub=next(nodes[i] for i in roots if nodes[i]['name']=='LIB_Upper_Bath_Tub')
for part in doc['meshes'][tub['mesh']]['primitives']:
    surface=array(part['attributes']['POSITION'])[array(part['indices']).reshape(-1,3)]
    low,high=surface.min(axis=1),surface.max(axis=1)
    cover=(low[:,0]<10.97)&(high[:,0]>10.97)&(low[:,2]<-6.42)&(high[:,2]>-6.42)
    assert not np.any(cover & (high[:,1]>.131)), 'Obstructed bath bowl'
tv=next(n for n in nodes if n['name']=='LIB_Bedroom_TV')
vertices=np.vstack([array(p['attributes']['POSITION']) for p in doc['meshes'][tv['mesh']]['primitives']])
assert 'rotation' not in tv and 'scale' not in tv
center=(vertices.min(axis=0)+vertices.max(axis=0))/2+tv.get('translation',[0,0,0])
assert np.allclose([np.mean(b) for b in boxes['F74_Screen'][1:]],[-center[2],center[1]+3.2],atol=.001)
for key,y in [('NightA',8.78),('NightB',11.32),('ChildNight',.425)]:
    assert abs(np.mean(boxes['F74_'+key][1])-y)<.001
doc['buffers'][0]['byteLength']=len(buf)
doc,binary,report=compact(doc,buf)
print(report)
target.write_bytes(write_glb(doc,binary))
data=ROOT/'House_Library_Design/data'
prior=json.loads((src/'data/placements.json').read_bytes())
entries=[r for r in prior if not ('LIB_'+r['label']).startswith(REPLACED)
         and r['label'] not in ('Bedroom_Sliding_Facades','Upper_Bath_Tub')]
for r in entries:
    if r['label']=='Upper_Bath_Vanity':r['bounds'][2][0]=3.898
for row in rows:
    if 'task_lens' in row:
        original=next(r for r in entries if r['label']==row['label'])
        original.update(bounds=row['bounds'],objects=['LIB_'+row['label']])
        continue
    role='bathtub' if row['label']=='Upper_Bath_Tub' else 'hinged_door' if row.get('door_leaf') else 'moving_front' if row['motion'] else 'interior'
    entries.append(dict(label=row['label'],role=role,group=row['group'],level=2,
        source_url=None,license='project geometry',bounds=row['bounds'],scale=[1,1,1],
        objects=['LIB_'+row['label']]))
for f,items in [('upper_F',rows),('placements',entries)]:
    (data/(f+'.json')).write_text(json.dumps(items,ensure_ascii=False,indent=2)+'\n',encoding='utf8',newline='\n')
