"""Measured shoreline length by action on the same calendar. Does not select routes."""
import numpy as np
from pathlib import Path
from types import SimpleNamespace
import sys
import json
from environment_coast_check import E,read,sha256,content,unpack,fingerprint,require,aligned,Planet,KEYS
from coast_metric import tests,geometry,quarter
from environment_join import put

VERSION='lab-shoreline-length-1'


def stored_clock(out,record,source):
    seed=record['seed']
    path=out/record['mode']
    base=path/'bound'
    m=read(path/f'{seed}.json')
    raw=(base/f'{seed}-coast.json').read_bytes()
    require(sha256(raw).hexdigest()==record['sha'] and record['environment']==source['input'] and
            record['origin']==source['origin'],'unconfirmed receipt')
    packet=json.loads(raw)
    grid=unpack(base/f'{seed}-coast.npz')
    bank=unpack(base/f'{seed}-berths.npz')
    aligned(m,source['certificate'],packet,record,bank,grid)
    coord=unpack(base/f'{seed}-grid.npz')
    require(content(coord)==packet['coordinates']==source['coordinates'],'grid')
    return base,packet,grid,bank,coord


def sections(cards,grid,km,n):
    series=grid['signals']
    link=grid['link']
    total=len(link)
    arms=grid['contacts']
    per=np.bincount(link,weights=km)
    assert np.isclose(per.sum(),km.sum()) and np.all(per>0)
    row=[]
    coord=np.full(total,-1)
    for k,item in enumerate(cards['coastContacts']):
        indices=item['rows']
        assert np.all(coord[indices]==-1)
        coord[indices]=k
        sub=np.unique(link[indices])
        assert np.isclose(km[indices].sum(),per[sub].sum())
        row.append(dict(coastalNodeId=item['coastalNodeId'],km=float(per[sub].sum()),
                        land=list(map(int,np.unique(arms[sub,0]))),wet=list(map(int,np.unique(arms[sub,1])))))
    require((coord>=0).all() and len(row)==len(cards['entries']),'incomplete landing map')
    _,first=np.unique(link,return_index=True)
    label=coord[first]
    require(np.array_equal(label[link],coord),'unrelated contact')
    summary={}
    means={}
    for i,name in enumerate(KEYS):
        mask=(series&(1<<i))>0
        steps=mask.reshape(len(series),4,n).sum(2)
        kmDays=np.stack([np.bincount(label,weights=per*season) for season in steps.T],axis=1)*(90/n)
        ever=np.bincount(label,weights=per*mask.any(1))
        always=np.bincount(label,weights=per*mask.all(1))
        whole=mask.mean(1)
        means[name]=whole
        active=0
        partial=0
        biggest=0.
        for j,(r,c) in enumerate(zip(row,cards['entries'],strict=True)):
            anySeason=np.array(c[name]['perSeason'])/n
            portion=kmDays[j]/(r['km']*90)
            if np.any((portion<0)|(portion>anySeason+1e-12)):
                raise ArithmeticError('access length exceeds existence')
            r[name]=dict(accessibleKmDays=kmDays[j].tolist(),everKm=float(ever[j]),
                    wholeYearKm=float(always[j]),anyQuarterFraction=anySeason.tolist())
            count=c[name]['count']
            require(bool(count)==bool(ever[j]>0),'measured anchor')
            active+=int(count>0)
            partial+=int((anySeason-portion>1.e-12).any())
            biggest=max(biggest,float((anySeason-portion).max()))
        summary[name]=dict(fraction=float(per@whole/per.sum()),byPairs=float(whole[link].mean()),
            everKm=float(ever.sum()),wholeYearKm=float(always.sum()),
            noneKm=float(per.sum()-ever.sum()) if not mask.any(1).all() else 0.,
            quarters=(kmDays.sum(0)/(per.sum()*90)).tolist(),coastsEver=active,
            anyOverstates=partial,peakExcess=biggest)
    return row,summary,per


def scan(out,p,record,source):
    base,q,g,bank,coord=stored_clock(out,record,source)
    m=SimpleNamespace(portToken=bank['pairs'],liquid=coord['sea']>=0,coastDistance=bank['km'])
    spatial,km=geometry(p,m)
    n=record['n']
    rows,summary,weight=sections(q,g,km,n)
    packet=dict(version=VERSION,seed=q['seed'],origin=q['origin'],parent=record['sha'],
                n=n,measure=content({'km':km}),spatial=spatial,entries=rows)
    file=put(base/(str(q['seed'])+'-front.json'),packet)
    report={k:v for k,v in packet.items() if k!='entries'}
    report.update(mode=record['mode'],sha=file,summary=summary)
    return report,g,weight


def compare(out):
    p=Planet()
    cases=read(E/'environment-shores.json')
    sources=read(E/'environments.json')
    clocks=read(E/'environment-coast-check.json')
    result=[]
    arrays=[]
    for q,a,b in zip(cases,sources,clocks,strict=True):
        assert q['sha']==b['coast'] and b['negative']==12
        r,g,w=scan(out,p,q,a)
        result.append(r)
        arrays.append((g,w))
    contrasts=[]
    for a,b in ((0,3),(1,4),(0,2)):
        x,wx=arrays[a]
        y,wy=arrays[b]
        assert result[a]['seed']==result[b]['seed']
        assert np.array_equal(wx,wy) and all(np.array_equal(x[k],y[k]) for k in ('contacts','link','root'))
        ca,cb=result[a],result[b]
        assert ca['origin']!=cb['origin']
        delta={}
        for i,k in enumerate(KEYS):
            v=quarter(1<<i,x['signals'],y['signals'],ca['n'],cb['n'])
            assert np.all((v>=0)&(v<=1.))
            delta[k]=dict(changed=int((v>0).sum()),fraction=float(wx@v/wx.sum()),largest=float(v.max()),
                        signed=cb['summary'][k]['fraction']-ca['summary'][k]['fraction'])
        if ca['n']==cb['n']:
            assert np.array_equal(x['signals'],y['signals']) and ca['summary']==cb['summary']
        contrasts.append(dict(a=a,b=b,metrics=delta))
    return dict(control=tests(p),states=result,contrasts=contrasts)


if __name__=='__main__':
    print(json.dumps(compare(Path(sys.argv[1])),indent=1,allow_nan=False))
