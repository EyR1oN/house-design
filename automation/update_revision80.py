"""Assemble the r80 floors from the saved r79 pair and room_fittings80 exports."""
from copy import deepcopy
from pathlib import Path
import json
import shutil

from compact_viewer_models import compact
from open_stair_exit_viewer import read_glb, write_glb
from update_revision31_electrical import append_patch

ROOT = Path(__file__).resolve().parents[1]
tmp = ROOT / '.local-preview'
src = tmp / 'before80'
viewer = ROOT / 'House_Browser_Viewer'
library = ROOT / 'House_Library_Design'
purpose = 'Wardrobe outlet above drawer travel'


def shift(node, axis, delta):
    node.setdefault('translation', [0., 0., 0.])[axis] += delta


def floor(level):
    file = f'House_Floor_{level}.glb'
    doc, raw = read_glb((src / file).read_bytes())
    buf = bytearray(raw)
    nodes = doc['nodes']
    scene = doc['scenes'][0]
    roots = scene['nodes']
    old = {nodes[i]['name']: nodes[i] for i in roots}
    mats = {m['name']: i for i, m in enumerate(doc['materials'])}
    slots = json.loads((tmp/'materials80.json').read_text())[str(level)]
    roots[:] = [i for i in roots if nodes[i]['name'] not in slots
                and nodes[i]['name'] != 'R9_Tower_Side_2.652']
    first = len(roots)
    append_patch(doc, buf, tmp/f'fittings80-{level}.glb', level, [], [], 80)
    scene['extras']['interior_revision'] = 80

    def primitives(node):
        return doc['meshes'][node['mesh']]['primitives']

    for i in roots[first:]:
        node = nodes[i]
        name = node['name']
        for p, key in zip(primitives(node), slots[name], strict=True):
            p['material'] = mats[key if key in mats else 'WEB_'+key]
        props = node.setdefault('extras', {})
        if name in old:
            props.update(old[name]['extras'])
        props.update(floor=level, level=level, revision=80)
        if name.startswith('LIB_Child_Single_Bed_') and 'cabinet_motion' not in props:
            props.update(label_uk='Дитяче ліжко', cabinet_group='ChildFrame')
    for name, node in old.items():
        if name.startswith('R9_Tower_Upper_Shelf_'):
            node['scale'] = [1, 1, 618/654]
        if name.startswith('R11_Side_Vegetable_Back_'):
            shift(node, 2, .009)
        if name.startswith('LIB_Laundry_Linen_Slat'):
            shift(node, 0, -.004)
        if name.startswith('R12_Vanity_Drawer_Back_'):
            shift(node, 0, .004)
        if name.startswith('E2_048_SOCKET'):
            shift(node, 1, .65)
            node['extras'].update(height_above_finished_floor_m=1., purpose=purpose, revision=80)
    if level == 1:
        wc = primitives(old['PART_DESIGN_WC'])
        wc[:] = [p for p in wc if p['material'] not in
                 (mats['WEB_R3 brushed brass'], mats['WEB_R3 clear shower glass'])]
        assert len(wc) == 2
        shift(old['LIB_Ground_Flush_Kitchen'], 2, -.2)
        # Rotate all six parts together by 180 degrees around the mounting point.
        origin = old['L1_097']['translation']
        parts = [node for name, node in old.items() if name == 'L1_097' or name.startswith('L1_097_Library_')]
        assert len(parts) == 6
        for part in parts:
            lamp = deepcopy(part)
            x, y, z = [a-b for a, b in zip(part['translation'], origin)]
            i, j, k, w = part['rotation']
            lamp.update(name=part['name'].replace('L1_097', 'L1_059'),
                        translation=[6.49-x, 1.56+y, -8.875-z], rotation=[k, w, -i, -j])
            lamp['extras'].update(point_id='L1_059', level=1, revision=80, room='Stair_storage',
                                  circuit_group_proposed='GROUND_LIGHT', wall_face='W',
                                  purpose='Wall sconce inside stair storage', height_above_finished_floor_m=1.56)
            roots.append(len(nodes))
            nodes.append(lamp)
    else:
        bed = old['LIB_Child_Single_Bed']
        bed['extras'].update(label_uk='Дитяче ліжко', cabinet_group='ChildFrame')
        bedding = primitives(bed)
        bedding[:] = [p for p in bedding if doc['materials'][p['material']]['name'] != 'F69_oak']
        assert len(bedding) == 3
        shift(old['LIB_Child_Desk_Books'], 0, -.1)
        # Keep the lens in the shared mesh's local space, like lighting.js.
        lamp = deepcopy(old['LIB_Office_Task_Lamp_1'])
        lamp.update(name='LIB_Child_Task_Lamp_Desk', rotation=[0, 1, 0, 0],
                    translation=[16.619, -.034, -2.47])
        lamp['extras'].update(label_uk='Лампа на письмовому столі')
        roots.append(len(nodes))
        nodes.append(lamp)
    doc['buffers'][0]['byteLength'] = len(buf)
    doc, data, _ = compact(doc, buf)
    (viewer/file).write_bytes(write_glb(doc, data))


def catalog(file):
    rows = json.loads((src/'data'/file).read_bytes())
    by = {r.get('id', r.get('label')): r for r in rows}
    if file == 'electrical_points.json':
        by['E2_048_SOCKET'].update(height_aff_m=1., purpose=purpose)
        by['L1_052']['y_m'] = 5.50
        by['L1_059'].update(x_m=6.49, y_m=8.875, height_aff_m=1.56, face='W',
                           proposed_group='GROUND_LIGHT', purpose='Wall sconce inside stair storage')
    else:
        for i in (10, 11):
            by[f'F74_Closet{i}']['bounds'][0][1] = 6.87
        desk = deepcopy(by['Office_Task_Lamp_1'])
        desk.update(label='Child_Task_Lamp_Desk', group='Child_Room',
                    bounds=[[7.999, 8.131], [1.62, 2.02], [3.967, 4.3562]])
        rows.append(desk)
        if file == 'placements.json':
            desk['objects'] = ['LIB_Child_Task_Lamp_Desk']
            for name, axis, delta in [('Ground_Flush_Kitchen', 1, .2), ('Child_Desk_Books', 0, -.1)]:
                bounds = by[name]['bounds']
                bounds[axis] = [round(x+delta, 6) for x in bounds[axis]]
            lamp = deepcopy(by['Stairs_Lower_Wall_Sconce'])
            lamp.update(label='Storage_Wall_Sconce', group='Stair_storage',
                        bounds=[[6.37, 6.49], [8.815, 8.935], [1.41, 1.71]],
                        objects=[s.replace('L1_097', 'L1_059') for s in lamp['objects']])
            rows.append(lamp)
        else:
            desk.update(name='Лампа на письмовому столі', task_lens=[8.065, 1.67995, 1.09921])
    (library/'data'/file).write_text(json.dumps(rows, ensure_ascii=False, indent=2)+'\n',
                                    encoding='utf-8', newline='\n')


if __name__ == '__main__':
    for level in (1, 2):
        floor(level)
    for file in ['upper_F.json', 'electrical_points.json', 'placements.json']:
        catalog(file)
    shutil.copy2(tmp/'master80.blend', library/'House_Library_Design.blend')
