"""Verify the generated public review bundle without starting a browser."""
from pathlib import Path
import argparse
import gzip
import hashlib
import json
import re
import struct
import sys
from pypdf import PdfReader


def verify(root):
    info = json.loads((root / 'build-info.json').read_text(encoding='utf-8'))
    page = (root / 'index.html').read_text(encoding='utf-8')
    marker = 'window.HOUSE_DATA='
    data, _ = json.JSONDecoder().raw_decode(page[page.index(marker) + len(marker):])
    assert set(data['models']) == {'1', '2', '3'}, 'Expected both floors and the separate roof'
    assert 'data-floor="3"' in page, 'Roof view control is missing'
    assert set(data['mobile']) == {'1', '2'}
    for floor, item in [*data['models'].items(), *data['mobile'].items()]:
        raw = b''.join(gzip.decompress((root / part).read_bytes()) for part in item['parts'])
        assert len(raw) == item['bytes'], f'Floor {floor} length mismatch'
        assert hashlib.sha256(raw).hexdigest() == item['sha256'], f'Floor {floor} hash mismatch'
        assert raw.startswith(b'glTF'), f'Floor {floor} invalid GLB'
    assert len(data['photos']) == info['photos']
    for photo in data['photos']:
        assert (root / photo['url']).exists(), photo['url']
    for link in re.findall(r'(?:href|src)="([^"<>]+)"', page):
        if link.startswith(('http:', 'https:', '#', 'data:', '${')):
            continue
        assert (root / link).exists(), link
    pdf = PdfReader(root / 'house-design.pdf')
    assert len(pdf.pages) == info['pdf_pages']
    assert 'Будинок' in pdf.pages[0].extract_text()
    assert 'window.HOUSE_TABLES' in page and 'dining_pivot' in page and 'gateleg_pivot' in page
    assert 'window.HOUSE_INSPECT' in page and 'window.HOUSE_BOILER' in page
    assert not any(old in page for old in ['dining-toggle', 'leaf-toggle', 'wire-pick', 'boiler-toggle', 'd-list'])
    assert 'window.HOUSE_WALK' in page
    assert 'id="joystick"' in page and 'id="settings-toggle"' in page
    assert '__VIEWER_CSS__' not in page
    assert 'window.HOUSE_ELECTRICAL_MODE' in page
    assert 'window.HOUSE_GRAPHICS' in page and 'window.HOUSE_REFLECTIONS' in page
    for preset in ('base', 'high'):
        assert f'data-quality="{preset}"' in page
    for preset in ('day', 'night'):
        atlas = re.search(rf'mirrors-{preset}-([0-9a-f]{{12}})\.webp', page)
        assert atlas and '__MIRRORS_' not in page
        raw = (root / atlas[0]).read_bytes()
        assert raw[8:12] == b'WEBP' and hashlib.sha256(raw).hexdigest()[:12] == atlas[1]
    volume = re.search(r"fetch\('(lighting-([0-9a-f]{12})\.bin)'\)", page)
    assert volume and '__LIGHT_VOLUME__' not in page, 'Expected a light volume URL'
    compressed = (root / volume[1]).read_bytes()
    assert hashlib.sha256(compressed).hexdigest()[:12] == volume[2]
    raw = gzip.decompress(compressed)
    w, h, d, x, y, z, step = struct.unpack_from('<3I4f', raw)
    count = w * h * d
    assert len(raw) == 28 + 4 * count and 0 < step < .2
    for index in range(4):
        plane = raw[28 + index * count:28 + (index + 1) * count]
        assert max(plane) > min(plane), f'Empty lighting channel {index}'
    floor = re.search(r"fetch\('(contacts-([0-9a-f]{12})\.bin)'\)", page)
    assert floor and '__FLOOR_CONTACTS__' not in page
    packed = (root / floor[1]).read_bytes()
    assert hashlib.sha256(packed).hexdigest()[:12] == floor[2]
    data = gzip.decompress(packed)
    assert struct.unpack_from('<2I', data) == (w*4, d*4)
    assert len(data) == 8 + 128*w*d
    planes = [data[8+i:8+64*w*d:4] for i in range(4)]
    assert max(data[8+64*w*d:]) > 0, "Missing floor sun"
    assert len(set(planes)) == 4 and all(min(p) < max(p) for p in planes)
    assert 'window.HOUSE_CIRCUITS' in page and '__DEVICES__' not in page
    maps = re.search(r"fetch\('(circuits-([0-9a-f]{12})\.bin)'\)", page)
    assert maps and '__CIRCUIT_VOLUME__' not in page
    compressed = (root / maps[1]).read_bytes()
    assert hashlib.sha256(compressed).hexdigest()[:12] == maps[2]
    data_bytes = gzip.decompress(compressed)
    start = 4 + struct.unpack_from('<I', data_bytes)[0]
    header = json.loads(data_bytes[4:start])
    assert header['shape'] == [w, h, d]
    fields = header['fields']
    points = json.loads((Path(__file__).resolve().parents[1] /
                         'House_Library_Design/data/electrical_points.json').read_bytes())
    expected = {p['id'] for p in points if p['type'] == 'LIGHT_POINT'}
    assert expected <= {f['key'] for f in fields}
    for field in fields:
        a, b, c = field['size']
        assert a*b*c > 0 and field['channel'] in (2, 3)
        start += a*b*c
    assert start == len(data_bytes)
    assert 'electrical-toggle' in page
    assert 'data-design-status' in page and 'PROPOSED' in page
    assert 'KeyW' in page and 'ArrowUp' in page
    assert '__FIRST_PERSON_SCRIPT__' not in page
    assert '__HOUSE_DATA_JSON__' not in page
    assert 'window.loadHouseModel(i)' in page
    assert not list(root.rglob('*.blend')), 'Master must not be part of the published website'
    assert sum(p.stat().st_size for p in root.rglob('*') if p.is_file()) < 1_000_000_000
    print(json.dumps({'verified': True, 'floors': 2, 'photos': info['photos'], 'pdf_pages': len(pdf.pages),
                      'electrical_mode': True, 'source_commit': info['source_commit']}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path)
    verify(parser.parse_args().directory.resolve())
