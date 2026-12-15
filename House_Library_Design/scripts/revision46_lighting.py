"""Apply to the saved revision 45 copy, never to a newer master."""
from pathlib import Path
import json
import sys
from xml.etree import ElementTree

import bpy

project = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(project.parent / 'automation'))
import update_revision31_electrical as electrical
from update_revision45_services import configure

work = project.parent / '.local-preview'
base = work / 'pre-revision46'
out = work / 'stage46'
(out / 'exports').mkdir(exist_ok=True, parents=True)
removed = {'L1_056', 'L1_110', 'L1_111'}
points = {r['id']: r for r in json.loads((base / 'electrical_points.json').read_text('utf8'))}
items = {r['label']: r for r in json.loads((base / 'placements.json').read_text('utf8'))}
moved = items['Flush_L1_055']
table = items['Dining_Table']['bounds']
center_x = round(sum(table[0]) / 2, 3)
dx = center_x - points['L1_055']['x_m']
assert abs(dx - .5) < .001
moved['bounds'][0] = [x + dx for x in moved['bounds'][0]]
points['L1_055'].update(x_m=center_x, purpose='Centered dining light')
for key in ('E1_019_SWITCH', 'E1_091_SWITCH'):
    points[key]['purpose'] = 'Living ceiling and dining light'
points['E1_004_SWITCH'].update(purpose='Kitchen ceiling, second key spare', proposed_group='KITCHEN_CEILING')
changes = ['L1_055', 'E1_019_SWITCH', 'E1_091_SWITCH', 'E1_004_SWITCH']
discard = set()
for key in removed:
    del points[key]
    discard.update(items.pop('Flush_' + key)['objects'])


def metadata(name, data):
    key = data.get('point_id') or name
    if key in changes:
        data['purpose'] = points[key]['purpose']
        data['circuit_group_proposed'] = points[key]['proposed_group']
        data['revision'] = 46


bpy.ops.wm.open_mainfile(filepath=str(base / 'House_Library_Design.blend'))
scene = bpy.context.scene
assert scene['electrical_revision'] == 45
for name in discard | {'Dining_ceiling_2', 'Kitchen_worktop_1', 'Kitchen_worktop_2'}:
    bpy.data.objects.remove(bpy.data.objects[name], do_unlink=True)
for name in moved['objects']:
    bpy.data.objects[name].location.x += dx
light = bpy.data.objects['Dining_ceiling_1']
light.location.x, light.location.y = center_x, points['L1_055']['y_m']
for obj in scene.objects:
    metadata(obj.name, obj)
    assert obj.get('point_id') not in removed, obj.name
scene['electrical_revision'] = 46
scene['interior_revision'] = 'LIBRARY 46.0 kitchen and dining lights'
bpy.context.view_layer.update()

name = 'House_Floor_1.glb'
doc, binary = electrical.read_glb((base / name).read_bytes())
root = doc['scenes'][doc.get('scene', 0)]
before = {n['name'] for n in doc['nodes']}
root['nodes'] = [i for i in root['nodes'] if doc['nodes'][i]['name'] not in discard]
root['extras']['electrical_revision'] = 46
for node in doc['nodes']:
    if node['name'] in moved['objects']:
        node['translation'][0] += dx
    metadata(node['name'], node.get('extras', {}))
doc, binary, _ = electrical.compact(doc, binary, expected_pivots=20)
assert before - {n['name'] for n in doc['nodes']} == discard
(out / name).write_bytes(electrical.write_glb(doc, binary))

drawing = 'exports/Electrical_Points_Floor_1.svg'
svg = out / drawing
svg.write_bytes((base / svg.name).read_bytes())
electrical.PROJECT = out
configure()
electrical.PURPOSE_LABELS_UK.update(L1_055='По центру стола', E1_004_SWITCH='Стеля та резерв')
report = electrical.rewrite_electrical_svg(1, list(points.values()))
assert not report['labels_without_collision_slot'], report
titles = ElementTree.parse(svg).findall('.//{*}circle/{*}title')
assert {t.text.split(' / ')[0] for t in titles} == {k for k,r in points.items() if r['level']==1}
for label, records in [('placements', items), ('electrical_points', points)]:
    (out / (label + '.json')).write_bytes((json.dumps(list(records.values()), ensure_ascii=False, indent=2)+'\n').encode('utf8'))
bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_as_mainfile(filepath=str(out/'House_Library_Design.blend'),compress=True,relative_remap=False)
print('R46',len(discard),'parts removed,',len(points),'points, center',center_x)
