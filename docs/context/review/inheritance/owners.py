"""Preserve the piece intersections of I. Never feed an inferred owner back to the solver."""
import sys,json
from pathlib import Path
from scipy.sparse import vstack,save_npz
root=Path(__file__).resolve().parent
sys.path.insert(0,str(root.parent/'segmented'))
from project import project
dest=Path(sys.argv[1])
for i,r in enumerate(json.loads((root.parent/'local-material/registry.json').read_text())):
    seed=str(r['seed'])
    parts=[]
    p=dest/'i'/(seed+'-proof.json')
    before=json.loads(p.read_bytes())
    project(dest,dest,i,parts.append)
    assert before==json.loads(p.read_bytes())
    save_npz(dest/'j'/(seed+'.npz'),vstack(parts[1:]))
