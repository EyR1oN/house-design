"""One-time r74 -> r75 viewer-only mesh pass. Requires numpy and node.
Pass the path to meshoptimizer 1.3.0's meshopt_simplifier.js. No runtime dependency.
"""
from pathlib import Path
import json
import re
import subprocess
import sys
import tempfile

import numpy as np

from compact_viewer_models import read_glb, compact, write_glb

VIEWER = Path(__file__).resolve().parents[1] / 'House_Browser_Viewer'
# Limit work to small, over-tessellated fittings. Retain source normals and UVs.
FIXTURES = re.compile(r'L[12]_\d+_Library_[1-5]$|LIB_.*(?:_Flush(?:_|$)|_towels_PREPARED|Towel Rariator|DoorRubber|Makeup_Cream)')
RUN = """
import {pathToFileURL} from 'node:url';
import fs from 'node:fs';
const {MeshoptSimplifier: opt} = await import(pathToFileURL(process.argv[1]));
await opt.ready;
for (const [id, count, length, ratio, error] of JSON.parse(fs.readFileSync('jobs.json'))) {
    const data = fs.readFileSync(id);
    const pos = new Float32Array(data.buffer, data.byteOffset, 3*count);
    const indices = new Uint32Array(data.buffer, data.byteOffset+12*count, length);
    const [lod] = opt.simplify(indices, pos, 3, 3*Math.floor(length*ratio/3), error, ['RegularizeLight']);
    fs.writeFileSync(id, lod);
}
"""


def simplify(path, module, temp):
    doc, binary = read_glb(path)
    buf = bytearray(binary)
    if doc['scenes'][0].get('extras', {}).get('render_revision') == 75:
        raise ValueError('Use the original r74 GLBs as input')
    accessors = doc['accessors']
    views = doc['bufferViews']

    def read(index):
        a = accessors[index]
        view = views[a['bufferView']]
        dtype = np.dtype({5126:'<f4',5125:'<u4',5123:'<u2',5121:'u1'}[a['componentType']])
        size = {'VEC3':3,'VEC2':2,'SCALAR':1,'VEC4':4}[a['type']]
        return np.ndarray((a['count'],size), dtype, binary,
                          a.get('byteOffset',0)+view.get('byteOffset',0),
                          (view.get('byteStride',size*dtype.itemsize),dtype.itemsize))

    def add(source, values):
        buf.extend(bytes((-len(buf))%4))
        a = dict(accessors[source], count=len(values), bufferView=len(views), byteOffset=0)
        item = a['type'] == 'SCALAR'
        if item:
            a['componentType'] = 5123 if values.max() < 65535 else 5125
            values = values.astype('<u2' if a['componentType']==5123 else '<u4')
        for key, fn in [('min',np.min),('max',np.max)]:
            if key in a:
                a[key] = fn(values, axis=0).reshape(-1).tolist()
        views.append(dict(buffer=0,byteOffset=len(buf),byteLength=values.nbytes,target=34963 if item else 34962))
        buf.extend(values.tobytes())
        accessors.append(a)
        return len(accessors)-1

    jobs, pending = [], []
    visited = set()
    for node in doc['nodes']:
        name = node.get('name','')
        if not FIXTURES.match(name) or 'mesh' not in node or node['mesh'] in visited:
            continue
        visited.add(node['mesh'])
        for p in doc['meshes'][node['mesh']]['primitives']:
            if 'indices' not in p or 'targets' in p or p.get('mode',4) != 4:
                continue
            indices = read(p['indices']).ravel()
            if len(indices) < 4500:
                continue
            pos = read(p['attributes']['POSITION'])
            # Object space error relative to largest side. Cap world error for larger pieces.
            scale = max(map(abs,node.get('scale',[1,1,1])))
            extent = np.ptp(pos,axis=0).max()*scale
            lamp = '_Library_' in name
            filename = f'{len(pending)}.bin'
            (temp/filename).write_bytes(pos.tobytes()+indices.astype('<u4').tobytes())
            jobs.append([filename,len(pos),len(indices),.08 if lamp else .32,min(.0045,.00075/float(extent))])
            pending.append((p,pos,indices,scale))
    (temp/'jobs.json').write_text(json.dumps(jobs))
    subprocess.run(['node','--input-type=module','-e',RUN,str(module)],cwd=temp,check=True)
    saved = 0
    for (filename,*_), (p,pos,indices,scale) in zip(jobs,pending):
        lod = np.fromfile(temp/filename,'<u4')
        if not len(lod) or len(lod)%3 or lod.max()>=len(pos):
            raise ValueError('Invalid simplified index buffer')
        used, remap = np.unique(lod,return_inverse=True)
        if len(lod) >= .95*len(indices) or any(
                abs(fn(pos,axis=0)-fn(pos[used],axis=0)).max()*scale > .001 for fn in (np.min,np.max)):
            continue
        p['indices'] = add(p['indices'],remap)
        p['attributes'] = {k:add(a,read(a)[used]) for k,a in p['attributes'].items()}
        saved += (len(indices)-len(lod))//3
    if saved <= 0:
        raise ValueError('No eligible geometry')
    doc['buffers'][0]['byteLength'] = len(buf)
    doc['scenes'][0].setdefault('extras',{})['render_revision'] = 75
    pivots = sum(n.get('extras',{}).get('pantry_role')=='pivot' for n in doc['nodes'])
    result, data, _ = compact(doc,bytes(buf),expected_pivots=pivots)
    out = write_glb(result,data)
    print(path.name,'removed',saved,'triangles,',path.stat().st_size-len(out),'bytes')
    return out


if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as folder:
        outputs = {p:simplify(p,Path(sys.argv[1]).resolve(),Path(folder))
                   for p in (VIEWER/'House_Floor_1.glb',VIEWER/'House_Floor_2.glb')}
        for path, blob in outputs.items():
            path.write_bytes(blob)
