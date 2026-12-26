"""Update authoring data using the same r70 input as the r71 geometry."""
import json
from pathlib import Path
from fittings71 import replaced, IGNITION
from open_stair_exit_viewer import read_glb

root=Path(__file__).resolve().parents[1]
tmp=root/'.local-preview'
data=root/'House_Library_Design/data'
doc,_=read_glb((root/'House_Browser_Viewer/House_Floor_1.glb').read_bytes())

def read(name):
    return json.loads((tmp/'before71/data'/name).read_text('utf8'))

def save(name,value):
    (data/name).write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf8',newline='\n')

points=read('electrical_points.json')
for p in points:
    if p['id']=='E1_011_HOB_CONNECTION':
        p['purpose']=IGNITION
save('electrical_points.json',points)
new=json.loads((tmp/'F71.json').read_text('utf8'))
active={n['name'] for n in doc['nodes']}
out=[]
for r in read('placements.json'):
    if r['label']=='Kitchen_Boiler_Cabinet':
        r['objects']=[k for k in r['objects'] if not k.startswith('LIB_Kitchen_Boiler_Pull')]
        r['bounds'][1][1]=4.606
    elif replaced('LIB_'+r['label']) or r['label'] in ('Ground_Compact_Vanity','Ground_Shower_Fittings'):
        continue
    out.append(r)
for row in new:
    k=row['label']
    name=k if k.startswith('R15_') else 'LIB_'+k
    assert name in active,name
    if k.startswith('Kitchen_Boiler_Front'):continue
    area='WC' if k.startswith(('Ground_','F70_Ceramic')) else 'Entry' if k.startswith('F70_') else 'Kitchen'
    kind={'Kitchen_Hob':'gas_hob','Ground_Shower':'shower','Ground_Round_Vanity_Ceramic':'bathroom_basin'}.get(k,
            'moving_front' if row['motion'] else 'interior')
    out.append(dict(label=k,role=kind,group=area,level=1,source_url=None,license='project geometry',bounds=row['bounds'],scale=[1,1,1],objects=[name]))
save('placements.json',out)
old=read('ground_F.json')
groups={}
for n in doc['nodes']:
    a=n.get('extras',{})
    if not a.get('cabinet_motion') or n['name'].startswith(('LIB_F69','R15_')):continue
    gid=a.get('cabinet_group',n['name'])
    g=groups.setdefault(gid,dict(label=a['label_uk'],motion=a['cabinet_motion'],initially_open=a.get('door_leaf',False),objects=[]))
    assert g['motion']==a['cabinet_motion']
    g['objects'].append(n['name'])
assert len(groups)==25
def retained(rows):
    return [r for r in rows if not replaced('LIB_'+r['label'])]
def ground(r):
    return r['label'].startswith(('F70_','Ground_'))
save('ground_F.json',dict(assemblies=retained(old['assemblies'])+[r for r in new if ground(r)],groups=groups))
save('interior_F.json',retained(read('interior_F.json'))+[r for r in new if not ground(r)])
