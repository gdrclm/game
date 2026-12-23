"""Source -> measured component -> numerical owner. No admission or retry path."""
from hashlib import sha256
from pathlib import Path
import json
import subprocess
import sys
import numpy as np
from lab5 import HOME,LAB4,PRIOR
from proof4 import read
from proof4 import fingerprint,unpack,load as archived
from verify5 import open_run
from simulation import Planet,N,season_signature,save,emit
from bands4 import inputs as project
from terrain4 import ribbon,partition,refs
from tiles import surface
from pin import digest

OBS='atlas5-observed-climate-1'


def annual(profile):
    assert profile.shape==(12,) and np.all(profile>=0) and np.isfinite(profile).all()
    raw=profile.reshape(3,4)
    total=raw.sum(1)
    shares=np.divide(raw,total[:,None],out=np.zeros_like(raw),where=(total[:,None]>0))
    variation=np.abs(shares-.25).sum(1)/1.5
    repeat=1.-.5*abs(np.diff(shares,axis=0)).sum(1)
    return dict(concentration=[float(v) if total[j]>0 else None for j,v in enumerate(variation)],
        overlap=[float(v) if total[j]>0 and total[j+1]>0 else None for j,v in enumerate(repeat)])


def payload(m,o,mask,bands,seas):
    cells=partition(mask)
    assert sum(map(len,cells.values()))==N and len(bands)==len(cells)
    identity=fingerprint(m)
    result=[]
    for row in bands:
        name=row['climateBandId']
        anchor=int(name.split('_')[1])
        idx=cells.pop(anchor)
        precip=o['precip'][:,idx].mean(1)
        result.append(dict(record=row,series=precip.tolist(),source=identity,cells=len(idx),**annual(precip)))
    assert not cells
    return dict(version=m['version'],owner=OBS,signature=identity,seed=m['seed'],
                streams=m['streams'],seaIds=sorted(seas),rows=result)


def evaluate(m,o,mask,bands,seas):
    data=payload(m,o,mask,bands,seas)
    buf=json.dumps(data,allow_nan=False,separators=(',',':')).encode()
    origin=sha256(buf).hexdigest()
    result=json.loads(subprocess.check_output(['node',HOME/'signals5.cjs',origin],input=buf))
    assert result['signature']==data['signature'] and result['seed']==m['seed']
    rows=result.pop('projections')
    assert len(rows)==len(bands)
    out={}
    for group in ('raw','before','value'):
        table=np.full((N,len(result['fields'])),np.nan)
        for q in rows:
            address=int(q['id'].split('_')[1])
            table[address]=[q[group][key] for key in result['fields']]
        out[group]=table[mask]
        assert np.isfinite(out[group]).all() and np.all((out[group]>=0)&(out[group]<=1))
    out['band']=mask
    j=result['fields'].index('drynessSignal')
    assert np.array_equal(out['value'][:,:j+1],out['before'][:,:j+1])
    effects={}
    for title,a,b in [('names','raw','before'),('time','before','value')]:
        diff=out[b]-out[a]
        effects[title]={key:dict(nonzero=int((d!=0).sum()),mae=float(abs(d).mean()),max=float(abs(d).max()))
                         for key,d in zip(result['fields'],diff.T,strict=True)}
    assert not effects['names']['coldSignal']['nonzero'] and not effects['names']['heatSignal']['nonzero']
    assert not effects['time']['climateExposureSignal']['nonzero']
    result.update(origin=origin,owner=OBS,version=m['version'],effects=effects,spatial=season_signature(out))
    return out,result


def history(p,y,s):
    cert=next(k for k in read(LAB4/'evidence/verified.json') if k['seed']==s)
    m,x,o=archived(p,y,s,pinned=cert['identity'])
    source=y/'assay'
    report=read(LAB4/f'evidence/owners/{s}-report.json')
    assert fingerprint(report)==cert['reference']
    packet=read(source/f'{s}-projected.json')
    assert fingerprint(packet['groups'])==report['typed']
    a=unpack(source/f'{s}-addresses.npz')
    assert digest(*[a[v] for v in ['climate','relief','drainage','sea','body']])==report['feet']
    g=packet['groups']
    out,result=evaluate(m,o,a['climate'],g['climateBands'],[w['seaRegionId'] for w in g['seaRegions']])
    original=next(k for k in read(LAB4/'evidence/owners/contracts-final.json')['roots'] if k['seed']==s)
    for k,item in result['legacy'].items():
        assert original['records'][k]['signature']==item,k
    return out,result


def changed(before,after,fields):
    diff=after-before
    return {k:dict(mae=float(abs(v).mean()),max=float(abs(v).max()),different=int((v!=0).sum()))
            for k,v in zip(fields,diff.T,strict=True)}


def run(p,d,q,y,s,method,refinement):
    if method=='archive':
        data,result=history(p,y,s)
        folder=q/'signal-archive'
    else:
        m,x,o,w,*_=open_run(p,d,q,s,method,refinement)
        t=surface(p,x,o)
        rock,mask,bands,meta,summary=ribbon(p,t,x,o,project(p,x,o))
        data,result=evaluate(m,o,mask,bands,refs('sea',t.sea))
        result['contrastSource']=summary
        if s in PRIOR:
            past=unpack(q/f'signal-archive/{s}.npz')
            archived_data=read(q/f'signal-archive/{s}.json')
            assert season_signature(past)==archived_data['spatial']
            assert result['fields']==archived_data['fields']
            result['calendar']={k:changed(past[k],data[k],result['fields']) for k in ('raw','before','value')}
            result['control']=archived_data['signature']
        folder=q/('signal-'+m['mode'])
    folder.mkdir(exist_ok=True,parents=True)
    save(folder/f'{s}.npz',**data)
    emit(folder/f'{s}.json',result)
    return result


if __name__=='__main__':
    d,q,y=map(Path,sys.argv[1:4])
    method=sys.argv[4]
    refinement=int(sys.argv[5])
    p=Planet()
    for s in map(int,sys.argv[6:]):
        item=run(p,d,q,y,s,method,refinement)
        print(s,item['stats'],item['spatial'],flush=True)
