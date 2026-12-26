"""r70 -> r71. Preserve the authored folded poses and build a four-chair guest layout."""
from pathlib import Path
import math
from compact_viewer_models import compact
from open_stair_exit_viewer import read_glb,write_glb
from update_revision31_electrical import append_patch
from fittings71 import replaced, IGNITION

root=Path(__file__).resolve().parents[1]
tmp=root/'.local-preview'
target=root/'House_Browser_Viewer'/'House_Floor_1.glb'
doc,raw=read_glb((tmp/'before71'/target.name).read_bytes())
buf=bytearray(raw)
scene=doc['scenes'][0]
nodes=doc['nodes']
roots=scene['nodes']
roots[:]=[i for i in roots if not replaced(nodes[i]['name'])]
count=len(nodes)
for n in nodes:
    k=n['name']
    if k=='PART_DESIGN_Ground_Details':
        # Only the old entrance mirror and its surround use these two materials.
        parts=doc['meshes'][n['mesh']]['primitives']
        parts[:]=[p for p in parts if doc['materials'][p['material']]['name']=='WEB_INTERIOR4_WarmWhite']
        assert len(parts)==1
    e=n.get('extras',{})
    if e.get('point_id')=='E1_011_HOB_CONNECTION':e['purpose']=IGNITION
    if 'dining_guest' not in e or 'dining_pivot' in e:continue
    guest=e['dining_guest']
    if k.startswith('LIB_Dining_Chair_'):
        idx=['3','5','End'].index(k.split('_')[3])
        guest['translation']=[8.27,guest['translation'][1],-9.56+(1-idx)*.565]
        if idx==2:
            e['dining_extra'].update(translation=[8.87,guest['translation'][1],-8.423],rotation=[0,1,0,0])
        else:del e['dining_extra']
        guest['rotation']=[0,math.sqrt(.5),0,math.sqrt(.5)]
    else:
        # Turn around the former centre (8.45, 9.10), retaining every hinge.
        x,y,z=guest['translation']
        guest['translation']=[8.87+z+9.10,y,-9.56-x+8.45]
        x,y,z,w=guest['rotation']
        guest['rotation']=[v/math.sqrt(2) for v in (x+z,y+w,z-x,w-y)]

palette={m['name']:i for i,m in enumerate(doc['materials'])}
append_patch(doc,buf,tmp/'F71.glb',1,[],[],scene['extras']['electrical_revision'])
scene['extras']['interior_revision']=71
for n in nodes[count:]:
    if n['name'].startswith('LIB_Kitchen_Boiler_Front_'):
        n['extras'].pop('label_uk',None)
    for p in doc['meshes'][n['mesh']]['primitives']:
        name=doc['materials'][p['material']]['name']
        p['material']=palette[name]
doc['buffers'][0]['byteLength']=len(buf)
doc,binary,report=compact(doc,buf)
print(report)
target.write_bytes(write_glb(doc,binary))
