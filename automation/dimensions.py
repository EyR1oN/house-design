"""Room-facing wall spans in millimetres from r64 (Blender XY, +Y north).

The merged Walls meshes have no room or face IDs. Split their runs at room
corners here, then attach the current openings and fittings by coordinates.
Ends are in increasing world order. 'i' is an inside corner, 'o' a free end,
'-' a reference cut (no allowance). Facade runs use the outer finish.
"""
import json
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / 'House_Library_Design' / 'data'
ROOMS = {
    1: {
        'Кухня': [
            ('Під вікном', 'W', 10400, 3920, 7110),
            ('Колона та холодильник', 'N', 3920, 7950, 10400),
            ('Перегородка біля столу', 'W', 9490, 7110, 7490, 'oo'),
            ('Вхід до кухні', 'N', 3920, 6510, 7830),
            ('Вимикачі біля входу', 'W', 7830, 3920, 4520, 'io'),
            ('Торець біля холодильника', 'S', 4520, 7830, 7950, 'oo'),
            ('Бік колони', 'E', 7950, 3920, 4520, 'io'),
            ('До півострова', 'S', 7110, 9490, 10400, 'oi'),
            ('До душової', 'E', 6510, 3920, 7030, 'i-')],
        'Вітальня': [
            ('Телевізор і комора', 'E', 6620, 7030, 11830, '-i'),
            ('Тераса', 'S', 11830, 6490, 10400, '-i'),
            ('Диван', 'W', 10400, 7490, 11830),
            ('До кухні', 'N', 7490, 9490, 10400, 'oi')],
        'Передпокій': [
            ('Вхід та пральня', 'W', 8340, 200, 3800),
            ('Фасадне вікно', 'N', 200, 5490, 8340),
            ('До кухні', 'S', 3800, 5490, 8340),
            ('Шафа', 'E', 5490, 200, 3800)],
        'Пральня': [
            ('Техніка', 'W', 10400, 2600, 3800),
            ('Вхід', 'E', 8460, 2600, 3800),
            ('До кухні', 'S', 3800, 8460, 10400),
            ('До ґанку', 'N', 2600, 8460, 10400)],
        'Душова': [
            ('Умивальник', 'E', 5490, 3920, 7030),
            ('Вхід', 'W', 6390, 3920, 7030),
            ('До передпокою', 'N', 3920, 5490, 6390),
            ('До сходів', 'S', 7030, 5490, 6390)],
        'Сходи й комора': [
            ('Під сходами', 'E', 5490, 7410, 11830),
            ('Двері комори', 'W', 6490, 7410, 11830),
            ('До душової', 'N', 7410, 5490, 6490),
            ('Вікно сходів', 'S', 11830, 5490, 6490, '--')],
        'Фасад': [
            ('Бічна стіна', 'E', 10938, 2062, 12368, '--'),
            ('До двору', 'N', 12368, 5300, 10938, '--')]
    },
    2: {
        'Спальня': [
            ('Узголів’я', 'W', 11400, 7490, 11830),
            ('До ванної', 'N', 7490, 8460, 11400),
            ('Ніша при вході', 'E', 8460, 7490, 8520, 'io'),
            ('Телевізор', 'E', 6610, 8520, 11830),
            ('Вхід', 'N', 8520, 6610, 8460, 'io'),
            ('Балкон', 'S', 11830, 6610, 11400)],
        'Кабінет': [
            ('Вхід', 'E', 8460, 200, 5360),
            ('Робочий стіл біля входу', 'S', 5360, 8460, 11400),
            ('Робочий стіл біля балкона', 'N', 200, 8460, 10450),
            ('Вихід на балкон', 'W', 10450, 200, 2170, 'i-'),
            ('До ванної', 'W', 11400, 2600, 5360),
            ('Виступ', 'W', 10140, 2170, 2600, 'oo'),
            ('До виступу', 'N', 2600, 10140, 11400, 'oi'),
            ('Ніша', 'S', 2170, 10140, 10450, 'oi')],
        'Дитяча': [
            ('Панорамне вікно', 'N', 200, 5490, 8340),
            ('Вхід', 'S', 4180, 5490, 8340),
            ('До кабінету', 'W', 8340, 200, 4180),
            ('Ліжко', 'E', 5490, 200, 4180)],
        'Ванна': [
            ('Умивальник', 'N', 5480, 8460, 11400),
            ('Вхід', 'E', 8460, 5480, 7370),
            ('Вікно', 'W', 11400, 5480, 7370),
            ('За унітазом', 'S', 7370, 8460, 9231),
            ('Бік виступу', 'W', 9231, 7110, 7370, 'oi'),
            ('Виступ під полицею', 'S', 7110, 9231, 10400, 'oo'),
            ('Бік біля ванни', 'E', 10400, 7110, 7370, 'oi'),
            ('За ванною', 'S', 7370, 10400, 11400)],
        'Гардеробна': [
            ('Вхід', 'W', 6910, 4300, 7030),
            ('До дитячої', 'N', 4300, 5490, 6910),
            ('Стелаж', 'E', 5490, 4300, 7030),
            ('До сходів', 'S', 7030, 5490, 6910)],
        'Хол': [
            ('Кабінет і ванна', 'W', 8340, 4300, 8400),
            ('До дитячої', 'N', 4300, 7030, 8340),
            ('До гардеробної', 'E', 7030, 4300, 7150, 'io'),
            ('До спальні', 'S', 8400, 6610, 8340),
            ('Біля сходів', 'N', 7150, 6490, 7030, '-o'),
            ('Вихід зі сходів', 'E', 6620, 7150, 8400, '--')],
        'Сходи': [
            ('Вікно сходів', 'S', 11830, 5490, 6490, '--'),
            ('Бічна стіна', 'E', 5490, 7410, 11830, '--'),
            ('До спальні', 'W', 6490, 8400, 11830, '--')],
        'Балкони': [
            ('Спальня', 'N', 12368, 5300, 11938, '--'),
            ('Кабінет', 'S', 2012, 10988, 11938, '--')]
    }
}


def mm(value):
    return round(value * 1000)


def schedule():
    def read(name):
        return json.loads((DATA / (name + '.json')).read_bytes())

    walls = []
    for floor, rooms in ROOMS.items():
        for room, spans in rooms.items():
            for title, face, plane, a, b, *ends in spans:
                walls.append(dict(floor=floor, room=room, title=title, face=face,
                                  plane=plane, a=a, b=b, ends=ends[0] if ends else 'ii',
                                  points=[], openings=[]))

    openings = [o for o in read('openings_schedule') if o['section'] == 'R']
    # The interior closet door is part of the furnishing changes.
    openings.append(dict(id='STORAGE', level=0, axis='Y', c0=6.49, c1=6.62,
                         a=7.98, b=8.68, absolute_bottom_m=0, absolute_top_m=2.1, kind='DOOR'))
    for o in openings:
        hits = 0
        stair = o['id'] == 'L2_STAIR_REAR_WINDOW'
        for w in walls:
            if not stair and w['floor'] != o['level'] + 1:
                continue
            if (w['face'] in 'NS') != (o['axis'] == 'X'):
                continue
            if not (mm(o['c0']) - 160 <= w['plane'] <= mm(o['c1']) + 160):
                continue
            if not w['a'] <= mm(o['a']) < mm(o['b']) <= w['b']:
                continue
            base = (w['floor'] - 1) * 3200
            w['openings'].append(dict(id=o['id'], kind=o['kind'], a=mm(o['a']), b=mm(o['b']),
                                      bottom=mm(o['absolute_bottom_m']) - base,
                                      top=mm(o['absolute_top_m']) - base, stair=stair,
                                      inferred=o['id'] == 'STORAGE' or o['kind'] != 'WINDOW'))
            hits += 1
        if not hits:
            raise ValueError('No wall for ' + o['id'])

    for p in read('electrical_points'):
        if p['type'] not in {'SOCKET', 'SWITCH', 'PANEL', 'HOB_CONNECTION', 'FAN_POINT'}:
            continue
        u, depth = mm(p['x_m']), mm(p['y_m'])
        if p['face'] in 'EW':
            u, depth = depth, u
        fits = [w for w in walls if w['floor'] == p['level'] and w['face'] == p['face']
                and w['a'] <= u <= w['b'] and abs(w['plane'] - depth) <= 55]
        if len(fits) != 1:
            raise ValueError('Check wall assignment for ' + p['id'])
        fits[0]['points'].append(dict(id=p['id'], kind=p['type'], u=u, depth=depth,
                                     h=mm(p['height_aff_m']), modules=p.get('modules', 1)))
    return walls


def light_points():
    # Several legacy ceiling meshes were exported without point_id.
    meshes = {
        'L1_051': 'LIB_Ground_Flush_Entry', 'L1_052': 'LIB_Ground_Flush_Kitchen',
        'L1_054': 'LIB_Ground_Flush_Living_Dining', 'L1_057': 'LIB_Ground_Flush_WC',
        'L1_058': 'LIB_Ground_Flush_Laundry', 'L2_066': 'LIB_Upper_Bath_Flush',
        'L2_068': 'LIB_Closet_Flush', 'L2_069': 'LIB_Upper_Hall_Flush',
    }
    data = json.loads((DATA / 'electrical_points.json').read_bytes())
    return [dict(id=p['id'], mesh=meshes.get(p['id']), floor=p['level'], face=p['face'],
                 x=mm(p['x_m']), y=mm(p['y_m']), h=mm(p['height_aff_m']))
            for p in data if p['type'] == 'LIGHT_POINT']


def add_dimensions(template):
    from circuits import catalogue
    viewer = DATA.parents[1] / 'House_Browser_Viewer'
    css = (viewer / 'dimensions.css').read_text(encoding='utf8')
    js = (viewer / 'dimensions.js').read_text(encoding='utf8')
    css += '\n' + (viewer / 'circuits.css').read_text(encoding='utf8')
    js += '\n' + (viewer / 'circuits.js').read_text(encoding='utf8').replace('__DEVICES__', catalogue())
    js = js.replace('/*__MEASURE_SCENE__*/', (viewer / 'measure_scene.js').read_text(encoding='utf8'))
    js = js.replace('__LIGHT_POINTS__', json.dumps(light_points(), separators=(',', ':')))
    css += '\n' + (viewer / 'wiring.css').read_text(encoding='utf8')
    js += '\n' + (viewer / 'wiring.js').read_text(encoding='utf8')
    js += '\n' + (viewer / 'worksite.js').read_text(encoding='utf8').replace(
        '__SERVICES__', json.dumps(json.loads((DATA / 'plumbing_fixture_points.json').read_text(encoding='utf-8-sig')), separators=(',', ':')))
    js += '\n' + (viewer / 'object_menu.js').read_text(encoding='utf8')
    data = json.dumps(schedule(), ensure_ascii=False, separators=(',', ':'))
    if template.count('__DIMENSIONS__') != 1:
        raise ValueError('Missing dimensions placeholder')
    return template.replace('__DIMENSIONS__', js.replace('__WALLS__', data)).replace(
        '__VIEWER_CSS__', '__VIEWER_CSS__\n' + css)
