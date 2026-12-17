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
    assert 'dining-toggle' in page and 'leaf-toggle' in page and 'dining_pivot' in page and 'gateleg_pivot' in page
    assert 'window.HOUSE_WALK' in page
    assert 'id="joystick"' in page and 'id="settings-toggle"' in page
    assert '__VIEWER_CSS__' not in page
    assert 'window.HOUSE_ELECTRICAL_MODE' in page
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
