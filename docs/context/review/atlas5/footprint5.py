"""Fixed location and crossed spatial support experiments on the same thermodynamic sources."""
from pathlib import Path
import json
from hashlib import sha256
import sys
import subprocess
import numpy as np
from lab5 import HOME,LAB4
from proof4 import load,read,unpack,fingerprint
from simulation import season_signature,Planet,N,emit,save
from certified5 import frozen
from terrain4 import ribbon,partition,linked_sea
from bands4 import inputs,profile
from tiles import surface
from measure5 import changed


def measure(rows,fields):
    raw=json.dumps(dict(rows=rows,fields=fields),separators=(',',':'),allow_nan=False).encode()
    scores=np.asarray(json.loads(subprocess.check_output(
        ['node',HOME/'support5.cjs',sha256(raw).hexdigest()],input=raw)))
    if scores.shape!=(len(rows),len(fields)) or not np.isfinite(scores).all() or scores.min()<0 or scores.max()>1:
        raise ValueError('scores')
    return scores


def group(p,fields,t,support,w,o):
    records=[]
    cells=partition(support)
    for idx in cells.values():
        r=profile(w,idx)
        records.append([r['temperatureBias'],r['humidityBias'],r['seasonalityBias'],
                        linked_sea(p,t.sea,idx),o['precip'][:,idx].mean(1).tolist()])
    perband=measure(records,fields)
    lookup=np.full((N,len(fields)),np.nan)
    lookup[list(cells)]=perband
    scores=lookup[support]
    assert np.isfinite(scores).all()
    return scores


def local(p,fields,t,w,o):
    sea=t.sea
    coasts=sea[p.neighbors]
    coasts[sea>=0]=sea[sea>=0,None]
    refs=[['sea_'+str(k) for k in sorted(set(row)-{-1})] for row in coasts]
    rows=list(zip(w['temperature'].tolist(),w['humidity'].tolist(),
                  w['seasonality'].tolist(),refs,o['precip'].T.tolist(),strict=True))
    return measure(rows,fields)


def compare(p,q,y,record):
    s=record['seed']
    before=next(v for v in read(LAB4/'evidence/verified.json') if v['seed']==s)
    m,x,a=load(p,y,s,pinned=before['identity'])
    n,r,b,_,_=frozen(p,q,record)
    assert m['staticHash']==n['staticHash'] and m['streams']==n['streams']
    assert np.array_equal(a['windSpeed'],b['windSpeed'])
    assert np.allclose(a['temperature'],b['temperature'],atol=3.e-13,rtol=0.)
    old=next(i for i in read(HOME/'evidence/signal-archive.json') if i['seed']==s)
    fields=old['fields']
    old_proj=unpack(q/f'signal-archive/{s}.npz')
    assert old['signature']==fingerprint(m) and season_signature(old_proj)==old['spatial']
    t=surface(p,x,a)
    u=surface(p,r,b)
    # lake extent may change. The sea links used for thermal exposure may not.
    assert np.array_equal(t.sea,u.sea) and np.array_equal(t.marine,u.marine)
    wa,wb=inputs(p,x,a),inputs(p,r,b)
    fa=old_proj['band']
    _,fb,*_=ribbon(p,u,r,b,wb)
    aa=old_proj['value']
    assert np.array_equal(group(p,fields,t,fa,wa,a),aa)
    ba=group(p,fields,t,fa,wb,b)
    ab=group(p,fields,t,fb,wa,a)
    bb=group(p,fields,t,fb,wb,b)
    la=local(p,fields,t,wa,a)
    lb=local(p,fields,t,wb,b)
    comparisons={name:changed(first,last,fields) for name,first,last in [
        ('all',aa,bb),('fixedOld',aa,ba),('fixedNew',ab,bb),
        ('footprintOld',aa,ab),('footprintNew',ba,bb),('perCell',la,lb)]}
    for key in ('coldSignal','heatSignal'):
        column=fields.index(key)
        assert np.array_equal(aa[:,column],ba[:,column]) and np.array_equal(ab[:,column],bb[:,column])
        assert np.array_equal(la[:,column],lb[:,column])
        for change in ('fixedOld','fixedNew','perCell'):
            assert comparisons[change][key]['different']==0
        assert comparisons['all'][key]==comparisons['footprintNew'][key]==comparisons['footprintOld'][key]
    if (q/f'signal-{record["mode"]}/{s}.json').exists():
        audit=read(q/f'signal-{record["mode"]}/{s}.json')
        assert audit['signature']==fingerprint(n) and audit['calendar']['value']==comparisons['all']
    # Compare complete memberships, since a retained anchor can gain or lose cells.
    prior=partition(fa)
    current=partition(fb)
    same=np.zeros(N,bool)
    for anchor,cells in prior.items():
        if np.array_equal(cells,current.get(anchor)):
            same[cells]=True
    assert np.array_equal(aa[same,:2],bb[same,:2])
    table=dict(old=fa,new=fb,oldNumbersOldMap=aa,newNumbersOldMap=ba,
               oldNumbersNewMap=ab,newNumbersNewMap=bb,oldLocal=la,newLocal=lb,same=same)
    out=q/'footprint'/record['mode']
    out.mkdir(exist_ok=True,parents=True)
    save(out/f'{s}.npz',**table)
    result=dict(seed=s,original=fingerprint(m),changed=fingerprint(n),fields=fields,
                cells=N,kept=int(same.sum()),before=len(prior),after=len(current),
                kelvinMax=float(np.max(abs(a['temperature']-b['temperature']))),
                maps=season_signature(table),response=comparisons)
    emit(out/f'{s}.json',result)
    return result


if __name__=='__main__':
    p=Planet()
    q,y=map(Path,sys.argv[1:3])
    for file in sys.argv[3:]:
        for record in read(Path(file)):
            data=compare(p,q,y,record)
            print(data['seed'],data['kept'],data['response']['all']['coldSignal'],
                  data['response']['perCell']['coldSignal'],flush=True)
