"""Reject a Blender update without matching viewer changes."""
import json
import os
from pathlib import Path
import subprocess

from house_assets import MASTER, MODEL, PREVIEW

event_path = os.environ.get('GITHUB_EVENT_PATH')
if event_path and os.environ.get('GITHUB_EVENT_NAME') == 'push':
    event = json.loads(Path(event_path).read_bytes())
    before, after = event.get('before', ''), event.get('after', '')
    if before.strip('0') and after:
        paths = set(subprocess.check_output(['git', 'diff', '--name-only', before, after],
                                            text=True).splitlines())
        if "house-assets.json" in paths:
            def hashes(ref):
                raw = subprocess.check_output(['git', 'show', ref + ':house-assets.json'])
                return {n: item['sha256'] for n, item in json.loads(raw)['files'].items()}

            current = hashes(after)
            if subprocess.check_output(['git', 'ls-tree', before, '--', 'house-assets.json']):
                previous = hashes(before)
                paths = {n for n in current if current[n] != previous.get(n)}
            else:
                paths = set(current)
        if MASTER in paths and not any(p.startswith((MODEL, PREVIEW)) for p in paths):
            raise SystemExit('Master changed without updated viewer exports or review images.')
print('Export freshness check passed.')
