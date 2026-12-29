"""Independent component/geometry and support checks on the two charts."""
from pathlib import Path
import numpy as np
import sys
import json
from ground import E,read,read_solid,Planet,fingerprint
from pin import KM
from sphere import xyz,arc,R
from coast_metric import across,coordinates,check_macro,SLOTS
from physical_access import content,unpack
from bearing_source import sources,received,measure,anchor
from coast_clock import stored_clock


def read_trace(out,p,case):
    s=case['seed']
    m,x=read_solid(out,s)
    data=unpack(out/'bearing'/f'{s}.npz')
    if fingerprint(m)!=case['surface'] or content(data)!=case['signature']:
        raise ValueError('incompatible reconstruction')
    pairs=data['tokens']
    a,b=pairs.T//SLOTS
    valid=(x['z'][a]>0)&(x['z'][b]<=0)
    assert valid.all() and np.array_equal(p.neighbors[a,data['direction']],b)
    off=(x['z']>0)[:,None]&(x['z'][p.neighbors]<=0)
    count=np.bincount(a*4+data['direction'],minlength=len(off)*4)
    assert np.array_equal(count.reshape(off.shape),off*8)
    def distance(u,v):
        # Independent atan2 evaluation handles even the reflected polar sides.
        return np.arctan2(np.linalg.norm(np.cross(u,v),axis=1),(u*v).sum(1))*R/1000.
    coarse=distance(p.xyz[a],p.xyz[b])
    fine=distance(*(xyz(*coordinates(key)) for key in pairs.T))
    assert np.allclose(coarse,data['parentDistance'],rtol=0.,atol=1.e-10)
    assert np.allclose(fine,data['distance'],rtol=0.,atol=1.e-10)
    delta=abs((x['z'][a]-x['z'][b])*KM/coarse-data['parentSlope'])
    assert delta.max()<1.e-12
    rise=data['observedSlope']*data['distance']
    err=abs(rise-data['stepKm']-data['localKm'])
    assert err.max()<1.e-11
    ii=np.unique(data['first'],return_index=True)[1]
    direct=check_macro(p,pairs[ii],4)
    assert direct[0]==case['coverage']
    assert np.array_equal(pairs[ii][data['first']],pairs)
    return data,x,dict(seed=s,interfaces=int(off.sum()),total=len(pairs),pairs=len(ii),
            macroError=float(delta.max()),riseErrorKm=float(err.max()),seams=direct[0]['seams'])


def negatives(p,x,w):
    refused=[]
    for name in ('duplicate','reverse','unrelated','incomplete','invalid index','different km','different rise','prior gradient'):
        data={k:v.copy() for k,v in w.items()}
        keys=data['pairs']
        if name=='duplicate':
            keys[1]=keys[0]
        if name=='reverse':
            keys[:]=keys[:,::-1]
        if name=='unrelated':
            keys[0,1]=keys[len(keys)//2,1]
        if name=='incomplete':
            data['pairs']=keys[1:]
        if name=='invalid index':
            keys[0,1]=-1
        if name=='different km':
            data['km'][2]*=2
        if name=='different rise':
            data['slope'][0]+=.01
        if name=='prior gradient':
            data['slope']=np.roll(data['slope'],1)
        try:
            measure(p,x,data)
        except ValueError:
            refused.append(name)
        else:
            raise RuntimeError(name)
    return refused


def verify(out,p,item,r,geo,first):
    row,env,coast,profile=item
    s=r['seed']
    base,packet,g,w,coord=stored_clock(out,coast,env)
    m,x=read_solid(out,s)
    v=received(base,s,'bearing',r['sha'])
    h=unpack(base/f'{s}-bearing.npz')
    tr=geo.get(r['surface'])
    assert (tr is not None and r['origin']==row['origin']==v['origin'] and content(h)==r['measure']
          and profile['sha']==v['profiles'] and coast['sha']==v['coast'] and v['bank']==content(w))
    ids=np.unique(tr['first'],return_index=True)[1]
    assert np.array_equal(tr['tokens'][ids],w['pairs']) and np.array_equal(w['pairs'],h['pairs'])
    assert np.array_equal(tr['parentSlope'][ids],h['parentSlope'])
    assert np.allclose(tr['observedSlope'][ids],h['reconstructedSlope'],rtol=1e-14)
    assert np.allclose(np.sin(np.arctan(h['parentSlope'])),h['roughness'],atol=1.e-15,rtol=0.)
    assert np.array_equal(np.bincount(tr['first'],weights=tr['km']),h['km'])
    chosen=[]
    for block,entry in zip(packet['coastContacts'],v['entries'],strict=True):
        a,b=entry['bank']['tokens']
        j=entry['bank']['index']
        def sort(k):
            return (h['parentSlope'][k],w['km'][k],*w['pairs'][k])
        assert j==min(block['rows'],key=sort)
        assert [a,b]==w['pairs'][j].tolist() and b in across(p,np.array([a]))[0]
        # Removing the ordering of candidates cannot change a location.
        assert anchor(w,{'rows':block['rows'][::-1]},h)[0]==entry['bank']
        assert np.isclose(entry['values']['hazardRoughness'],float(np.average(
              h['roughness'][block['rows']],weights=h['km'][block['rows']])),rtol=1.e-14)
        chosen.append([a,b])
    print(s,len(chosen),r['mode'],file=sys.stderr,flush=True)
    return dict(seed=s,clock=row['clock'],origin=r['origin'],signature=content(dict(ids=np.asarray(chosen))),
        choice=len(chosen),negatives=negatives(p,x,w) if first else [])


def controls(out):
    p=Planet()
    cases=read(E/'regional-bearing.json')['worlds']
    geo={}
    surveys=[]
    for r in cases:
        a,x,b=read_trace(out,p,r)
        geo[r['surface']]=a
        surveys.append(b)
    area=[]
    tested=set()
    for item,r in zip(sources(),read(E/'bearing-source.json'),strict=True):
        area.append(verify(out,p,item,r,geo,r['surface'] not in tested))
        tested.add(r['surface'])
    for s in {b['seed'] for b in area}:
        assert len({b['signature'] for b in area if b['seed']==s})==1
    return dict(cases=surveys,profiles=area)


if __name__=='__main__':
    print(json.dumps(controls(Path(sys.argv[1])),indent=1,allow_nan=False))
