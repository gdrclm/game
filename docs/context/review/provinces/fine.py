"""Rebind exact dual quadrature to the current source, including polygon hashes."""
from transfer import *
from scipy import sparse
folder=Path(sys.argv[1])
index=int(sys.argv[2])
stream,kind=folder.name.split('-')
keys=read(here/'keys.json')[index]
seed=str(keys['seed'])
D=folder.parent
root=read(folder/(seed+'-root.json'))
assert root==read(D/(stream+seed+'-stocks.json'))['results'][kind]['root']
spec=keys[stream]
geom,recs,meta=generate(spec['key'],catalog(D))
original=read(folder/(seed+'-registry.json'))
records=[tuple(piece[1:4]) for piece in original['pieces']]
identity=meta['hash'] if kind=='J' else b.digest(['06a2k-links-v1',meta['hash'],records])
assert identity==original['source']
path=here.parent/'segmented/project.py'
def replace(src,a,v):
    assert src.count(a)==1
    return src.replace(a,v)
src=replace(path.read_text(),"root=json.loads((R.parent/'local-material/registry.json').read_text())[index]",'root=bound')
src=replace(src,"geom,_,info=generate(row['key'],catalog(archives))","geom,_,info=verified")
scope=dict(__file__=str(path),__name__='quadrature',bound=root,verified=(geom,records,dict(hash=identity)))
exec(compile(src,str(path),'exec'),scope)
mats=[]
scope['project'](folder,D,index,mats.append)
sparse.save_npz(folder/(seed+'.npz'),sparse.vstack(mats[1:]))
