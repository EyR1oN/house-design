"""Proposed relationships for the viewer. These are not breaker assignments."""
import json
from pathlib import Path

# Number suffixes in the point schedule are unique across storeys and types.
# Each tuple is one key as seen from the room, left to right.
SWITCHES = {
    3: ('Передпокій', (51,), (103,)),
    4: ('Вхід на кухню', (54,), (52,)),
    20: ('Комора', (59,)),
    24: ('Пральня', (58,)),
    25: ('Вхід у душову', (57,), (70,)),
    27: ('Вхід у спальню', (60,)),
    30: ('Ліва тумба', (61,), (60,)),
    31: ('Права тумба', (62,), (60,)),
    37: ('Кабінет', (63,), (153,)),
    45: ('Вхід у ванну', (66,), (71,)),
    47: ('Гардеробна', (68,)),
    50: ('Вгорі сходів', (97, 96), (69,)),
    83: ('Дитяча', (113,)),
    92: ('Біля телевізора', (52,), (54,)),
    94: ('Внизу сходів', (97, 96)),
    102: ('Вихід на терасу', (104,)),
    112: ('Біля дитячої', (69,)),
    129: ('Балкон спальні', (127,)),
    132: ('Балкон кабінету', (130,)),
    147: ('Дзеркало в душовій', (148,)),
    149: ('Дзеркало у ванній', (150,)),
}
PURPOSE = {
    1: 'Під вимикачами при вході', 7: 'Холодильник', 8: 'Духовка', 9: 'Мікрохвильовка',
    10: 'Посудомийка', 11: 'Електропідпал газової поверхні', 12: 'Витяжка', 13: 'Телевізор у вітальні',
    16: 'Біля дивана', 21: 'Робот у коморі', 22: 'Пральна машина', 23: 'Сушарка',
    26: 'Фен у душовій', 28: 'Ліва тумба', 29: 'Права тумба', 32: 'Телевізор у спальні',
    34: 'Робот і медіатехніка', 35: 'Туалетний столик', 36: 'Вхід у спальню',
    38: 'Стіл біля балкона', 39: 'Стіл біля входу', 42: '3D-принтер', 43: 'Кабінет, загальна',
    48: 'Відпарювач у гардеробній', 49: 'Прибирання в коридорі',
    51: 'Передпокій', 52: 'Кухня', 54: 'Вітальня', 57: 'Душова', 58: 'Пральня',
    59: 'Комора', 60: 'Спальня', 61: 'Ліве бра', 62: 'Праве бра', 63: 'Стіл біля балкона',
    66: 'Ванна', 68: 'Гардеробна', 69: 'Коридор', 70: 'Вентилятор душової',
    71: 'Вентилятор ванної', 80: 'Стіл у дитячій', 82: 'Тумба в дитячій', 84: 'Біля дитячого столу',
    93: 'Котел на кухні', 96: 'Верхнє бра сходів', 97: 'Нижнє бра сходів', 98: 'Фен у ванній',
    99: 'Бічний фасад', 100: 'Задній фасад', 103: 'Ґанок', 104: 'Тераса', 106: 'Щиток у передпокої',
    107: 'Збоку біля балконного столу', 108: 'Збоку біля столу при вході', 113: 'Дитяча',
    114: 'LED полиць', 121: 'Мережеве обладнання', 127: 'Балкон спальні', 128: 'Балкон спальні',
    130: 'Балкон кабінету', 131: 'Балкон кабінету', 144: 'Кондиціонер вітальні',
    145: 'Кондиціонер кабінету', 146: 'Щиток у коридорі', 148: 'Бра в душовій',
    150: 'Бра у ванній', 151: 'Кавова зона', 152: 'Кухонна перегородка', 153: 'Стіл біля входу',
}


def catalogue():
    points = json.loads((Path(__file__).resolve().parents[1] /
                         'House_Library_Design/data/electrical_points.json').read_bytes())
    rows = []
    ids = {int(p['id'][3:6]): p['id'] for p in points}
    if len(ids) != len(points):
        raise ValueError('Duplicate electrical point number')
    for p in points:
        if p['type'] not in {'SOCKET', 'HOB_CONNECTION', 'SWITCH', 'LIGHT_POINT', 'FAN_POINT', 'PANEL'}:
            continue
        n = int(p['id'][3:6])
        row = dict(id=p['id'], kind=p['type'], floor=p['level'], face=p['face'], modules=p['modules'],
                   group=p['proposed_group'], xyz=[p['x_m'], p['height_aff_m'], -p['y_m']])
        if p['type'] == 'SWITCH':
            name, *keys = SWITCHES[n]
            if len(keys) != p['modules']:
                raise ValueError('Wrong number of keys for ' + p['id'])
            row.update(name=name, keys=[[ids[i] if isinstance(i, int) else i for i in key] for key in keys])
        else:
            row['name'] = PURPOSE[n]
        rows.append(row)
    by_id = {p['id']: p for p in rows}
    for p in rows:
        for key in p.get('keys', []):
            if any(by_id[i]['kind'] not in ('LIGHT_POINT', 'FAN_POINT') or i == 'L2_114' for i in key):
                raise ValueError('Check controller ' + p['id'])
    return json.dumps(rows, ensure_ascii=False, separators=(',', ':'))
