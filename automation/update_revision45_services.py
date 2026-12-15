"""Publish checked Blender outputs to the local model and electrical plans."""
import json
import shutil
from xml.etree import ElementTree

import update_revision31_electrical as electrical
from update_revision44_home import configure_legend

WORK = electrical.PATCH_ROOT
BASE = WORK / 'pre-revision45'
STAGE = WORK / 'stage45'


def configure():
    configure_legend()
    electrical.COLORS.update(EV='#326887', RESERVE='#68547b', AC='#268488',
                             LAN='#476397', WIFI='#476397', CAMERA='#4b5074')
    electrical.TYPES_UK.update(EV='Резерв зарядки авто', RESERVE='Резерв живлення',
                               AC='Кондиціонер', LAN='Мережева шафа',
                               WIFI='Wi-Fi', CAMERA='Камера')
    electrical.ROOMS_UK.update(Bedroom_Balcony='Балкон спальні', Office_Balcony='Балкон офісу')
    electrical.PURPOSE_LABELS_UK.update({
        'E1_021_SOCKET':'Робот-пилосос', 'E2_034_SOCKET':'Робот і медіатехніка',
        'E1_115_RESERVE':'Місце біля щитка',
        'E1_116_SOCKET':'Під лавкою','E1_117_EV':'Колона · 1,20 м від двору',
        'E1_121_SOCKET':'Живлення мережі','E1_122_WIFI':'Стеля','E2_123_WIFI':'Стеля',
        'E2_124_CAMERA':'В’їзд','E2_125_CAMERA':'Бічний прохід','E2_126_CAMERA':'Задній двір',
        'L2_127':'Фасад','L2_130':'Фасад','E2_128_SOCKET':'З кришкою','E2_131_SOCKET':'З кришкою',
        'E2_129_SWITCH':'Балкон','E2_132_SWITCH':'Балкон',
        **{f'L{1 if n < 139 else 2}_{n}':'Нічне світло' for n in range(133,144)}
    })


def plan(floor, points):
    path = STAGE / f'exports/Electrical_Points_Floor_{floor}.svg'
    shutil.copyfile(BASE/path.name, path)
    report = electrical.rewrite_electrical_svg(floor, points)
    svg = path.read_text(encoding='utf8').replace('1990' if floor == 1 else '1860', '2470', 3)
    outlines = [(10.4,-.18,.38,.38)] if floor == 1 else [(7.6,12.21,3.2,1),(10.83,-.18,1,2.35)]
    shapes = ''.join(
        f'<rect x="{183.5+(x-6)*115:.2f}" y="{1660-(y+h)*115:.2f}" width="{w*115:.2f}" '
        f'height="{h*115:.2f}" fill="none" stroke="#737986" stroke-dasharray="5 4"/>\n'
        for x,y,w,h in outlines)
    svg = svg.replace('<circle ', shapes+'<circle ', 1)
    notes = ['Нічне світло · локальні датчики руху та освітленості.',
             'Кондиціонер · центр внутрішнього блока. Підведення уточнити за моделлю.']
    if floor == 1:
        notes += ['115 та 117 · резерв місця. Схему підключення визначає проєктувальник.']
    else:
        notes += ['Пунктир · контури балконів. Камери на фасаді позначено від рівня другого поверху.']
    svg = svg.replace('</g></svg>', ''.join(
        f'<text x="80" y="{1884+32*i}" font-size="17" fill="#476397">{line}</text>\n'
        for i,line in enumerate(notes))+'</g></svg>')
    ids = {row['id'] for row in points if row['level']==floor}
    titles = ElementTree.fromstring(svg).findall('.//{*}circle/{*}title')
    if {t.text.split(' / ')[0] for t in titles} != ids or len(titles)!=len(ids):
        raise ValueError('Schedule and drawing differ')
    path.write_text(svg,encoding='utf8')
    print(report)


def main():
    project, viewer = electrical.PROJECT, electrical.VIEWER
    (STAGE/'exports').mkdir(parents=True, exist_ok=True)
    points = json.loads((WORK/'electrical_points45.json').read_text(encoding='utf8'))
    configure()
    electrical.PROJECT = electrical.VIEWER = STAGE
    copies = {WORK/'revision45.blend':project/'House_Library_Design.blend',
              WORK/'Equipment45.blend':project/'assets/Equipment45.blend',
              WORK/'placements45.json':project/'data/placements.json',
              WORK/'electrical_points45.json':project/'data/electrical_points.json'}
    for floor in (1,2):
        name = f'House_Floor_{floor}.glb'
        shutil.copyfile(BASE/name, STAGE/name)
        ids = [p['id'] for p in points if p['level']==floor and int(p['id'].split('_')[1])>=115]
        electrical.update_floor_glb(floor, points, revision=45, patch_config={
            'ids':ids, 'replace_ids':(), 'patch':WORK/f'revision45_floor{floor}.glb'})
        plan(floor,points)
        drawing = f'exports/Electrical_Points_Floor_{floor}.svg'
        copies[STAGE/name] = viewer/name
        copies[STAGE/drawing] = project/drawing
    for src, dst in copies.items():
        shutil.copyfile(src,dst)


if __name__ == '__main__':
    main()
