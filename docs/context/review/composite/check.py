"""Reproduce the six source experiments. Run from repository root with assertions enabled."""
from pathlib import Path
import json
import subprocess
import sys
import numpy as np
import shapely as sh
from scipy.ndimage import label
import model as m
from survey import b, S, VERSION, ROOT

HISTORY=json.loads((b.ROOT/'results.json').read_text())
GRIDS={'wide':(64,48,1),'center':(16,12,S),'approved':(56,42,S),
       'coarse':(28,21,S*2),'fine':(112,84,S/2)}
MODES={'composite':'','stretch':'X','sediment':'S','joint':'XS'}


def fixtures(src,base,templates,sed,parts,paths):
    def reject(f):
        try:
            f()
        except (ValueError,TypeError):
            return 1
        raise AssertionError('Invalid input accepted')
    n=0
    j=parts[paths[0]['idx']].profiles[0][0]
    for v in [-1,np.nan,1000]:
        bad=sed.copy()
        bad[j,0]=v
        n+=reject(lambda:m.operate(parts,paths,bad,'XS'))
    r=paths[0]
    for bad in [dict(r,source='unknown'),dict(r,tiles=[]),dict(r,tiles=r['tiles']*2)]:
        n+=reject(lambda:m.operate(parts,[bad],sed,'XS'))
    n+=reject(lambda:m.operate(parts,paths*2,sed,'S'))
    n+=reject(lambda:m.operate(parts,paths,sed,'XX'))
    n+=reject(lambda:m.assemble(src+src,base,templates))
    n+=reject(lambda:b.validate(parts[1:],b.FRAME))
    n+=reject(lambda:b.validate(parts+parts[:1],b.FRAME))
    n+=reject(lambda:m.assemble(src,base,templates,route=0))
    n+=reject(lambda:m.assemble(src,base,templates,admission=True))
    n+=reject(lambda:m.assemble(src,base,templates,W=.08))
    n+=reject(lambda:b.project(parts,1,1,-1))
    # A missing sediment layer cannot supply a deposit.
    none=sed.copy()
    none[j]=0
    assert np.array_equal(m.operate(parts,[r],none,'S')[0],m.values(parts))
    return n


def diagnosis(g,paths,parts,mode):
    # Dominance is for diagnostics only. A deposit does not change basement ownership.
    keys=g['keys']
    owners=np.array([keys.index(p.source) for p in parts])
    if 'X' in mode:
        for path in paths:
            owners[path['tiles']]=keys.index(path['source'])
    c,i,x=np.array(g['witnesses']).T
    cover=np.zeros_like(g['cover'])
    np.add.at(cover,(c.astype(int),owners[i.astype(int)]),x)
    assert np.max(abs(cover.sum(1)-1))<1e-10
    labels=cover.argmax(1).reshape(-1,g['width'])
    counts=[label(labels==i)[1] for i in np.flatnonzero(cover.sum(0)>0)]
    bg=next(i for i,k in enumerate(keys) if k.endswith('/A1'))
    fg=labels!=bg
    return dict(interfaces=sum(int(np.count_nonzero(np.diff(fg,axis=a))) for a in [0,1]),
                hidden=counts.count(0),split=sum(k>1 for k in counts),
                positive=len(counts),mixed=int(((cover>0).sum(1)>1).sum()),
                coreArea=float((1-cover[:,bg]).sum()*g['step']**2))


def sources(key,templates,reverse=False,drop=None):
    src,base=b.make_sources(key)
    src=[o for o in src if o.key!=drop]
    data=m.assemble(src[::-1] if reverse else src,base[::-1] if reverse else base,templates)
    return data,m.allocate(*data)


def physical(x):
    return np.column_stack((x[:,0],x[:,1]/x[:,0])).tolist()


def trial(row,rev,hist,templates,sed,raw,folder):
    seed=row['seed']
    assert seed==hist['seed']==rev['seed']
    assert row['key']==rev['key']==hist['key'] and row['inventory']==rev['inventory']==hist['inventory']
    assert row['edges']!=rev['edges'] and [row['velocity'],rev['velocity']]==hist['velocities']
    src,base=b.make_sources(row['key'])
    old=b.owned(src,base)
    assert b.fingerprint(old)==hist['sourceHash']
    data,(parts,paths,rejections)=sources(row['key'],templates)
    shapes,core,_,claims=data
    assert paths and len({p.source for p in parts})>1
    bad=fixtures(src,base,templates,sed,parts,paths)
    before=m.values(parts)
    fields={}
    budgets={}
    for name,mode in MODES.items():
        fields[name],budgets[name],ledger=m.operate(parts,paths,sed,mode)
    assert np.array_equal(fields['composite'],before)
    assert np.max(abs(fields['stretch']+fields['sediment']-before-fields['joint']))<1e-10
    for name in ['stretch','sediment']:
        assert not np.array_equal(fields[name],fields['joint'])
    assert np.max(abs(fields['joint']-m.operate(parts,paths,sed,'SX')[0]))<1e-10
    for name,mode in reversed(list(MODES.items())):
        assert np.array_equal(fields[name],m.operate(parts,paths,sed,mode)[0])
    # Extra matched control. Only the donor pair and its own sediment reservoir
    # switch together. No pairing of a raw sediment with a grouped rock budget.
    rawfields={}
    for mode in ['', 'S','X','XS']:
        rawfields[mode],budgets['raw'+mode],details=m.operate(parts,paths,sed,mode,raw)
        for a,z in zip(ledger,details,strict=True):
            a['rawSed']=z['availableSed']
            a['rawRock']=z['availableRock']
    for path in paths:
        if raw[path['cell']][2]==0:
            ids=[path['idx']]+path['tiles']
            for start in ['','X']:
                assert np.array_equal(rawfields[start][ids],rawfields[start+'S'][ids])
    # Removal re-resolves all claims. Return the original input with reversed order and motion.
    drop=max(paths,key=lambda r:r['poly'].area)['source']
    _,(short,sp,_)=sources(row['key'],templates,drop=drop)
    assert all(p.source!=drop for p in short) and all(r['source']!=drop for r in sp)
    assert all(p.source in {a.source for a in parts} or p.source in {s.key for s in src} for p in short)
    _,(restored,rp,rej)=sources(rev['key'],templates,True)
    assert b.fingerprint(restored)==b.fingerprint(parts) and rej==rejections
    rr,_,rebuilt=m.operate(restored,rp,sed,'XS')
    assert rebuilt==[{k:v for k,v in a.items() if not k.startswith('raw')} for a in ledger]
    assert np.array_equal(rr,fields['joint'])
    # Compare visible versus clipped areas independently, before processing.
    bodies=[]
    for a in shapes:
        visible=sum(p.polygon.area for p in core if p.source==a.key)
        crop=a.geometry.intersection(b.FRAME).area
        assert visible<=crop+1e-9
        bodies.append(dict(key=a.key,sample=a.sample,area=a.geometry.area,crop=crop,visible=visible,
                           priority=str(a.priority),holes=len(a.geometry.interiors)))
    grids={}
    water={}
    stack={}
    for name,shape in GRIDS.items():
        g,w,area=proj=m.projection(parts,shape)
        out=dict(projection=g['errors'],hash=b.digest(g['witnesses']),states={})
        reps=[]
        if name in ['wide','approved','center']:
            for kind,layer in [('previous',old),('core',core)]:
                raw=b.project(layer,*shape)
                x=np.c_[raw['T'],raw['mass']]
                if name=='wide' and kind=='previous':
                    assert b.digest(raw['witnesses'])==hist['grids']['wide']['hash']
                if name=='center' and kind=='previous':
                    assert abs(raw['T'].mean()-hist['grids']['sphereArea']['meanT'])<1e-10
                out['states'][kind]=dict(meanT=float(x[:,0].mean()),**diagnosis(raw,[],layer,''))
                water[name+'_'+kind]=physical(x)
        for key,mode in MODES.items():
            x,err=m.apply(proj,fields[key])
            if not mode:
                zero=x
                if name in ['wide','approved','center']:
                    assert np.max(abs(x-np.c_[raw['T'],raw['mass']]))<1e-8
            reps.append(x)
            water[name+'_'+key]=physical(x)
            out['states'][key]=dict(meanT=float(x[:,0].mean()),error=float(err),
                changed=int((abs(x[:,0]-zero[:,0])>1e-9).sum()),**diagnosis(g,paths,parts,mode))
        if name=='approved':
            for mode,stock in rawfields.items():
                rawx,_=m.apply(proj,stock)
                water['donor'+mode]=physical(rawx)
            out['zeroSed']=sum(a['rawSed'][0]==0 for a in ledger)
        if name=='wide':
            assert np.max(abs(x-m.apply(m.projection(restored,shape),rr)[0]))<1e-10
            removed,_=m.apply(m.projection(short,shape),m.operate(short,sp,sed,'XS')[0])
            assert np.max(abs(x-removed))>1e-6
            water['removed']=physical(removed)
        if name in ['coarse','approved','fine']:
            k=shape[0]//28
            # Origin weights, paired profile weights, T and m registered on the same aperture.
            stack[name]=np.column_stack([g['cover'],g['fractions'],*reps]).reshape(21,k,28,k,-1).mean((1,3))
        grids[name]=out
    resolution=max(float(abs(x-stack['coarse']).max()) for x in stack.values())
    assert resolution<1e-8
    # Sparse provenance for each state can be replayed without storing a dense map.
    (folder/f'{seed}.json').write_text(json.dumps(water,allow_nan=False))
    return dict(seed=seed,key=row['key'],inventory=row['inventory'],motion=hist['velocities'],
                hash=b.fingerprint(parts),rejected=bad,removed=drop,restored=True,origins=bodies,
                proposed=len(claims),excluded=rejections,active=ledger,budgets=budgets,
                resolutionError=resolution,grids=grids)


def main(folder,node):
    templates,sed=m.read(folder)
    def bridge(mode):
        return json.loads(subprocess.check_output([node,b.ROOT/'bridge.cjs',mode,folder]))
    local=json.loads((folder/'transects.json').read_text())['cells']
    raw={int(i):np.array([v[1],v[3],v[4],v[5]]) for i,v in local.items()}
    rows=[]
    for a,z,h in zip(bridge('forward'),bridge('reverse'),HISTORY['rows'],strict=True):
        rows.append(trial(a,z,h,templates,sed,raw,folder))
        print(a['seed'],len(rows[-1]['active']),file=sys.stderr,flush=True)
    for r,water in zip(rows,bridge('water'),strict=True):
        assert r['seed']==water['seed']
        v=r['water']=water['output']
        assert v['wide_previous']['field']==next(h for h in HISTORY['rows'] if h['seed']==r['seed'])['water']['wide']['field']
        assert len({v[k]['field'] for k in ['wide_composite','wide_stretch','wide_sediment','wide_joint','removed']})==5
    output=dict(version=VERSION,grids=GRIDS,rows=rows)
    (folder/'results.json').write_text(json.dumps(output,indent=1,allow_nan=False)+'\n')


if __name__=='__main__':
    main(Path(sys.argv[1]),sys.argv[2])
