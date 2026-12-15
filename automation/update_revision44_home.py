"""Merge the revision 44 patches and synchronize both electrical plans."""
import json
import shutil
from pathlib import Path
from xml.etree import ElementTree

import update_revision31_electrical as electrical
from update_revision34_first_package import remove_merged_fixtures

WORK = electrical.PATCH_ROOT
BACKUP = WORK / 'pre-revision44'
ENTRY = ('LIB_Entry_Bench','LIB_Entry_Ready_Plant','LIB_Entry_Ready_Books')
REPLACED = {
    1: ('E1_017_SOCKET','E1_002_SOCKET','E1_106_PANEL','LIB_Pendant_Dining'),
    2: ('LIB_Bedroom_Wardrobe_', 'LIB_Bedroom_Bedside_Pendant_', 'LIB_Pendant_Office',
        'LIB_Pendant_Bedroom','E2_036_SOCKET','E2_037_SWITCH','E2_038_SOCKET'),
}
IDS = {1: ('E1_002_SOCKET','E1_106_PANEL','E1_109_SOCKET'),
       2: ('E2_036_SOCKET','E2_037_SWITCH','E2_038_SOCKET','E2_112_SWITCH','L2_061','L2_062')}
# Some old fittings exist both individually and inside the baked electrical mesh.
LEGACY = {'PART_Electrical_L2': (
    (((6.59,6.65),(.258,.342),(-9.24,-9.00)),684),
    (((8.44,8.49),(1.008,1.092),(-4.20,-3.96)),752),
)}


def detach(document, prefixes):
    scene = document['scenes'][document.get('scene',0)]
    nodes = document['nodes']
    scene['nodes'] = [i for i in scene['nodes'] if not nodes[i]['name'].startswith(prefixes)]


def floor_model(floor, points):
    name = f'House_Floor_{floor}.glb'
    path = electrical.VIEWER / name
    model, data = electrical.read_glb((BACKUP / name).read_bytes())
    detach(model, REPLACED[floor])
    patch, payload = electrical.read_glb((WORK / f'revision44_floor{floor}.glb').read_bytes())
    if floor == 1:
        # The continuous wall rail spans both bends. Its bounding box must
        # neither seal the stairwell nor float above the wall cut.
        for node in patch['nodes']:
            if node['name'].startswith('R_STAIR_'):
                node.setdefault('extras', {})['viewer_clip_with_walls'] = True
        # Keep the original packed materials for the unchanged bench and decor.
        for node in model['nodes']:
            if node['name'] in ENTRY:
                node['translation'] = [-.71,0,0]
        detach(patch, ENTRY)
        patch['extensionsUsed'].remove('KHR_materials_clearcoat')
    else:
        # The viewer loads the complete ground floor beneath the upper floor.
        detach(patch, ('R_STAIR_',))
    patch, payload, _ = electrical.compact(patch,payload)
    prepared = WORK / f'prepared44_{floor}.glb'
    prepared.write_bytes(electrical.write_glb(patch,payload))
    path.write_bytes(electrical.write_glb(model,data))
    if floor == 2:
        remove_merged_fixtures(path,LEGACY)
    electrical.update_floor_glb(floor,points,revision=44,patch_config={
        'ids':IDS[floor], 'replace_ids':(), 'patch':prepared})


def plan(floor,points):
    path = electrical.PROJECT / f'exports/Electrical_Points_Floor_{floor}.svg'
    shutil.copyfile(BACKUP/path.name,path)
    report = electrical.rewrite_electrical_svg(floor,points)
    svg = path.read_text(encoding='utf8')
    if floor == 1:
        svg = svg.replace('1915','1990',3).replace('x="226.05" y="1577.2"','x="368.65" y="1577.2"')
    ids = {row['id'] for row in points if row['level']==floor}
    titles = ElementTree.fromstring(svg).findall('.//{*}circle/{*}title')
    if {t.text.split(' / ')[0] for t in titles} != ids or len(titles)!=len(ids):
        raise ValueError('Schedule and drawing differ')
    path.write_text(svg,encoding='utf8')
    print(report)


def configure_legend():
    electrical.COLORS['PANEL'] = '#68547b'
    electrical.TYPES_UK['PANEL'] = 'Щиток'
    electrical.ROOMS_UK.update(Exterior='Фасад',Stairs='Сходи')
    electrical.PURPOSE_LABELS_UK.update({
        'E1_005_SOCKET':'Фартух · блендер і міксер','E1_006_SOCKET':'Фартух · дрібна техніка',
        'E1_016_SOCKET':'Біля дивана','E1_025_SWITCH':'Стеля / витяжка',
        'E1_099_SOCKET':'Біля входу','E1_100_SOCKET':'Біля заднього кута',
        'E1_101_SWITCH':'Світло ґанку','E1_102_SWITCH':'Світло тераси',
        'L1_103':'Ґанок','L1_104':'Тераса','E1_106_PANEL':'Головний',
        'E1_109_SOCKET':'За дзеркалом','E1_026_SOCKET':'Біля умивальника',
        'L1_110':'Робоча зона 1','L1_111':'Робоча зона 2',
        'L1_055':'Над столом 1','L1_056':'Над столом 2',
        'E2_027_SWITCH':'Стеля та LED','E2_030_SWITCH':'Ліве бра та стеля',
        'E2_031_SWITCH':'Праве бра та стеля','E2_036_SOCKET':'Біля входу',
        'E2_038_SOCKET':'Центр двох столів','E2_042_SOCKET':'3D-принтер',
        'E2_045_SWITCH':'Стеля / витяжка','E2_046_SOCKET':'За дзеркалом',
        'E2_098_SOCKET':'Фен','E2_050_SWITCH':'Сходи та хол · прохідні',
        'E2_107_SOCKET':'Бічна стіна над столом 1','E2_108_SOCKET':'Протилежна стіна над столом 2',
        'E2_112_SWITCH':'Хол · прохідний','L2_113':'Стеля','L2_114':'Підсвічування полиць',
        'L2_061':'Ліве бра','L2_062':'Праве бра',
    })


def main():
    points = json.loads(electrical.POINTS_PATH.read_text(encoding='utf8'))
    configure_legend()
    for floor in (1,2):
        floor_model(floor,points)
        plan(floor,points)


if __name__ == '__main__':
    main()
