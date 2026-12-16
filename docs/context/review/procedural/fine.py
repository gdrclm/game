"""Use I's exact disjoint macro/fine intersections on the two half-cell parcels."""
from types import SimpleNamespace
import json
from pathlib import Path
import sys
from precursor import HERE, KEYS, polygons, digest, dump, VERSION
import numpy as np

folder = Path(sys.argv[1])
index = int(sys.argv[2])
seed = KEYS[index]['seed']
root = json.loads((folder/f'{seed}-root.json').read_text())
src = json.loads((folder/f'{seed}-registry.json').read_text())
kind = folder.name.split('-')[1]
state = np.load(folder.parent/f'{seed}-origin.npz')
ids = state[kind].ravel()
assert np.array_equal(ids, [r[1] for r in src['pieces']])
parent_hash = digest(state['parent'].astype('<i4').tobytes())
assert src['source'] == digest(dump([VERSION,parent_hash,src['pieces'],src['profiles']]))
geom = [SimpleNamespace(polygon=g) for g in polygons(ids)]
path = HERE.parent/'segmented/project.py'
code = path.read_text()
for old, new in [
    ("root=json.loads((R.parent/'local-material/registry.json').read_text())[index]", 'root=bound'),
    ("geom,_,info=generate(row['key'],catalog(archives))", 'geom,_,info=verified')]:
    assert code.count(old) == 1
    code = code.replace(old,new)
scope = dict(__file__=str(path), __name__='quadrature', bound=root,
             verified=(geom,None,dict(hash=src['source'])))
exec(compile(code,str(path),'exec'),scope)
scope['project'](folder,folder.parent,index)
