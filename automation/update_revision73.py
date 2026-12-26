"""Apply the revised kitchen pieces without re-exporting unrelated rooms."""
import json
from pathlib import Path

from compact_viewer_models import compact
from open_stair_exit_viewer import read_glb, write_glb
from update_revision31_electrical import append_patch

root = Path(__file__).resolve().parents[1]
tmp = root / '.local-preview'
source = tmp / 'before73'
target = root / 'House_Browser_Viewer' / 'House_Floor_1.glb'
data = root / 'House_Library_Design/data'
patch = json.loads((tmp/'F73.json').read_text('utf8'))
rows = patch["rows"]
old = {"LIB_"+n for n in patch["removed"]}
new = {r['label']:r for r in rows}
names = {'LIB_'+key for key in new}
doc, raw = read_glb((source/target.name).read_bytes())
buf = bytearray(raw)
scene = doc['scenes'][0]
assert scene['extras']['interior_revision'] == 72
nodes = doc['nodes']
ids = scene['nodes']
count = len(nodes)
assert sum(nodes[i]['name'] in old for i in ids) == len(old)
ids[:] = [i for i in ids if nodes[i]['name'] not in old]
palette = {m['name']:i for i,m in enumerate(doc['materials'])}
append_patch(doc,buf,tmp/'F73.glb',1,[],[],scene['extras']['electrical_revision'])
scene['extras']['interior_revision'] = 73
assert {n['name'] for n in nodes[count:]} == names
for n in nodes[count:]:
    for p in doc['meshes'][n['mesh']]['primitives']:
        p['material'] = palette[doc['materials'][p['material']]['name']]
doc['buffers'][0]['byteLength'] = len(buf)
doc, binary, report = compact(doc,buf)
print(report)
target.write_bytes(write_glb(doc,binary))

for file in ('interior_F.json','placements.json'):
    entries = json.loads((source/'data'/file).read_text('utf8'))
    assert sum("LIB_"+r["label"] in old for r in entries)==len(old)
    entries=[r for r in entries if "LIB_"+r['label'] not in old or r['label'] in new]
    for i,r in enumerate(entries):
        key=r['label']
        if key not in new:continue
        if file=='interior_F.json':
            entries[i]=new[key]
        else:
            r['bounds']=new[key]['bounds']
    (data/file).write_text(json.dumps(entries,ensure_ascii=False,indent=2)+'\n',encoding='utf8',newline='\n')
