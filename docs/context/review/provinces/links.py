"""Validate the narrow claim that these exact profiles travelled together."""
from transfer import *

def witnessed(pair,registry,polygons):
    a,c,x,y,g,cross=pair
    left,right=registry['pieces'][a],registry['pieces'][c]
    # The source edge is an observation. Neither geographic context nor
    # apparent similarity can recover it when a coordinate is missing.
    if left[1]!=x or right[1]!=y or x==y:return False
    if left[2]!='core' or right[2]!='core':return False
    if (left[0]!=right[0])!=cross:return False
    if not (polygons[x]==polygons[y]==g>=0):return False
    return abs(x-y)==360 or (x//360==y//360 and (x-y)%360 in (1,359))

def check(D,stream,seed):
    data=read(D/(stream+seed+'-stocks.json'))
    edges=read(D/(stream+seed+'-pairs.json'))
    src=read(D/(stream+'-pairs')/(seed+'-registry.json'))
    assert sha(json.dumps(edges).encode())==data['organization']['links']
    assert len(set(i for pair in edges for i in pair[:2]))==2*len(edges)
    p=np.load(D/'observed.npz')['p']
    assert edges and all(witnessed(t,src,p) for t in edges)
    # Preserve the polygon, owner, class, volume and any downstream metadata.
    # An unrecorded coordinate, duplicate endpoint or wrong polygon must fail.
    for a,c,x,y,g,cross in edges:
        assert not witnessed([a,c,x,x,g,cross],src,p)
        assert not witnessed([a,c,x,y,g+1,cross],src,p)
        assert not witnessed([a,c,x,y,g,not cross],src,p)
    # Independent reconstructions from the pre-intervention placements.
    folder=D/(stream+'-J')
    before=read(folder/(seed+'-registry.json'))
    other=read(D/(stream+'-null')/(seed+'-registry.json'))
    for reg in [src,other]:
        assert reg['cells']==before['cells']
        assert reg['profiles']==before['profiles']
        for left,right in zip(reg['pieces'],before['pieces'],strict=True):
            assert left[0]==right[0] and left[2:]==right[2:]
            if left[2]!='core':assert left==right
    return dict(seed=seed,stream=stream,verified=len(edges),rejected=3*len(edges),
        samePositionsJ=sum(witnessed(t,before,p) for t in edges),
        samePositionsNull=sum(witnessed(t,other,p) for t in edges))

if __name__=='__main__':
    D=Path(sys.argv[1])
    keys=read(here/'keys.json')
    print(json.dumps([check(D,'historical',str(k['seed'])) for k in keys]+
                     [check(D,'causal',str(keys[0]['seed']))],indent=1))
