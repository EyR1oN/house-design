"""Apply the staged Blender r85 patch to floor 1, preserving all r84 poses."""
from pathlib import Path
import json
import shutil

from compact_viewer_models import compact
from open_stair_exit_viewer import read_glb, write_glb
from update_revision31_electrical import append_patch

root = Path(__file__).resolve().parents[1]
tmp = root / '.local-preview'
src = tmp / 'before85'
library = root / 'House_Library_Design'
file = 'House_Floor_1.glb'
info = json.loads((tmp / 'fittings85.json').read_bytes())
doc, raw = read_glb((src / file).read_bytes())
buf = bytearray(raw)
scene = doc['scenes'][0]
assert scene['extras']['interior_revision'] == 84
mats = {m['name']: i for i, m in enumerate(doc['materials'])}
for name, (color, roughness, metal) in info['palette'].items():
    mats[name] = len(doc['materials'])
    doc['materials'].append(dict(name=name, doubleSided=True, pbrMetallicRoughness=dict(
        baseColorFactor=color+[1], roughnessFactor=roughness, metallicFactor=metal)))
roots = scene['nodes']
nodes = doc['nodes']
before = len(roots)
roots[:] = [i for i in roots if nodes[i]['name'] not in info['removed']]
start = len(roots)
assert before-start == len(info['removed'])
append_patch(doc, buf, tmp/'fittings85.glb', 1, [], [], scene['extras']['electrical_revision'])
assert len(roots)-start == len(info['slots'])
for i in roots[start:]:
    node = doc['nodes'][i]
    primitives = doc['meshes'][node['mesh']]['primitives']
    for p, mat in zip(primitives, info['slots'][node['name']], strict=True):
        p['material'] = mats[mat]
scene['extras']['interior_revision'] = 85
doc['buffers'][0]['byteLength'] = len(buf)
doc, data, _ = compact(doc, buf)
(root/'House_Browser_Viewer'/file).write_bytes(write_glb(doc, data))

for name in ('interior_F.json', 'placements.json'):
    rows = json.loads((src/'data'/name).read_bytes())
    rows = [r for r in rows if 'LIB_'+r['label'] not in info['removed']]
    for item in info['rows']:
        if name == 'placements.json':
            label = item['label']
            item = dict(label=label, role='moving_front' if 'motion' in item else 'interior',
                        group='Kitchen', level=1, source_url=None, license='project geometry',
                        bounds=item['bounds'], scale=[1,1,1], objects=['LIB_'+label])
        rows.append(item)
    (library/'data'/name).write_text(json.dumps(rows, ensure_ascii=False, indent=2)+'\n',
                                     encoding='utf8', newline='\n')
shutil.copyfile(tmp/'master85.blend', library/'House_Library_Design.blend')
