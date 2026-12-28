"""Run in Blender on the r80 backup. Only the dining poses change."""
import json
import sys
from pathlib import Path

import bpy
from mathutils import Matrix, Quaternion, Vector

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root/'automation'))
from open_stair_exit_viewer import read_glb, write_glb

source = root/'.local-preview/before81'
library = root/'House_Library_Design'
master = 'House_Library_Design.blend'
floor = 'House_Floor_1.glb'
assert Path(bpy.data.filepath).resolve() == (source/master).resolve()
assert bpy.context.scene['room_fittings_revision'] == 80
doc, raw = read_glb((source/floor).read_bytes())
scene = doc['scenes'][0]
assert scene['extras']['interior_revision'] == 80
daily_shift = .13
guest_shift = .15
basis = Matrix.Rotation(1.5707963267948966, 4, 'X')


def guest_matrix(pose):
    # Use the approved four-seat poses from r80 in both Blender and the viewer.
    pose['translation'][0] -= guest_shift
    i, j, k, w = pose['rotation']
    m = Matrix.LocRotScale(Vector(pose['translation']), Quaternion((w, i, j, k)), pose['scale'])
    return [value for row in (basis @ m @ basis.inverted()) for value in row]


for idx in scene['nodes']:
    node = doc['nodes'][idx]
    data = node.get('extras', {})
    if 'dining_guest' not in data or 'dining_pivot' in data:
        continue
    assert node['name'].startswith('LIB_Dining_')
    ob = bpy.data.objects[node['name']]
    if node['name'] == 'LIB_Dining_Chair_End_Chair':
        node['translation'][0] -= daily_shift
        ob.location.x -= daily_shift
    ob['guest_matrix'] = guest_matrix(data['dining_guest'])
    if 'guest_extra' in ob:
        del ob['guest_extra']
    if 'dining_extra' in data:
        ob['guest_extra'] = guest_matrix(data['dining_extra'])

rows = json.loads((source/'data/placements.json').read_bytes())
chair = next(r for r in rows if r['label'] == 'Dining_Chair_End')
chair['bounds'][0] = [round(x-daily_shift, 6) for x in chair['bounds'][0]]
scene['extras']['interior_revision'] = 81
bpy.context.scene['room_fittings_revision'] = 81
bpy.context.view_layer.update()
bpy.ops.wm.save_as_mainfile(filepath=str(root/'.local-preview/master81.blend'), relative_remap=False, compress=True)
(root/'House_Browser_Viewer'/floor).write_bytes(write_glb(doc, raw))
(library/'data/placements.json').write_text(json.dumps(rows, ensure_ascii=False, indent=2)+'\n',
                                           encoding='utf8', newline='\n')
