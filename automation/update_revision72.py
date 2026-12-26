"""Apply the revised kitchen pieces without re-exporting unrelated rooms."""
import json
from pathlib import Path

from compact_viewer_models import compact
from open_stair_exit_viewer import read_glb, write_glb
from update_revision31_electrical import append_patch

root = Path(__file__).resolve().parents[1]
tmp = root / '.local-preview'
source = tmp / 'before72'
target = root / 'House_Browser_Viewer' / 'House_Floor_1.glb'
data = root / 'House_Library_Design/data'
rows = json.loads((tmp/'F72.json').read_text('utf8'))
new = {r['label']:r for r in rows}
names = {'LIB_'+key for key in new}
doc, raw = read_glb((source/target.name).read_bytes())
buf = bytearray(raw)
scene = doc['scenes'][0]
assert scene['extras']['interior_revision'] == 71
nodes = doc['nodes']
ids = scene['nodes']
count = len(nodes)
assert sum(nodes[i]['name'] in names for i in ids) == len(names)
ids[:] = [i for i in ids if nodes[i]['name'] not in names]
palette = {m['name']:i for i,m in enumerate(doc['materials'])}
append_patch(doc,buf,tmp/'F72.glb',1,[],[],scene['extras']['electrical_revision'])
scene['extras']['interior_revision'] = 72
assert {n['name'] for n in nodes[count:]} == names
for n in nodes[count:]:
    for p in doc['meshes'][n['mesh']]['primitives']:
        p['material'] = palette[doc['materials'][p['material']]['name']]
for i in ids:
    node=nodes[i]
    if node['name']=='LIB_F69_Bowls':
        node['extras']['cabinet_stop']=.34
doc['buffers'][0]['byteLength'] = len(buf)
doc, binary, report = compact(doc,buf)
print(report)
target.write_bytes(write_glb(doc,binary))

for file in ('interior_F.json','placements.json'):
    entries = json.loads((source/'data'/file).read_text('utf8'))
    for i,r in enumerate(entries):
        key=r['label']
        if file=='interior_F.json':
            if key in new:entries[i]=new[key]
            if key in ('F69_Drainer','F69_Bowls'):entries[i]['stop']=.34
        elif key in new:
            r['bounds']=new[key]['bounds']
        elif key=='Kitchen_Peninsula':
            r['bounds'][1][0]=6.832
        elif key=='Kitchen_Coffee':
            r['objects']=[o for o in r['objects'] if o!='LIB_Kitchen_Coffee_Blind']
    (data/file).write_text(json.dumps(entries,ensure_ascii=False,indent=2)+'\n',encoding='utf8',newline='\n')
