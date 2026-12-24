"""Scale sensitivity of geographical groups, never an input to admission or weather."""
import sys
import json
from pathlib import Path
import numpy as np
from join5 import ALL,fingerprint,read
from shore_join import verify_ports
from shore_source import unpack
from shores import clusters,connections,overlaps
from sphere import xyz,arc,R


def positions(tokens):
    assert (tokens>=0).all()
    return xyz(tokens//64%256+(tokens%8-3.5)/8,tokens//64//256+(tokens%64//8-3.5)/8)


def span(centres):
    # Largest geodesic distance among physical shore midpoints. Avoid a 3D pair matrix.
    if len(centres)<2:
        return 0.
    low=1.
    for i in range(0,len(centres),512):
        low=min(low,float((centres[i:i+512]@centres.T).min()))
    return R/1000*np.arccos(np.clip(low,-1.,1.))


def sizes(b,bank):
    area={int(z['anchor']):float(z['areaKm2']) for z in b['islands']}
    # Cap area = 2*pi*R^2*(1-cos(theta)).
    cap={k:float(R/1000*np.arccos(1-a/(2*np.pi*(R/1000)**2))) for k,a in area.items()}
    xy=bank['pairs']
    air=positions(xy[:,0])+positions(xy[:,1])
    points=air/np.linalg.norm(air,axis=1)[:,None]
    index={}
    for i,(sea,body) in enumerate(zip(bank['sea'],bank['area'],strict=True)):
        if body in area:
            index.setdefault((int(sea),int(body)),[]).append(i)
    radius={k:float(span(points[ids])*.5) for k,ids in index.items()}
    return cap,radius


def local(rows,cap,radius):
    out=[]
    for r in rows:
        a,b,h=r['a'],r['b'],r['sea']
        if b not in cap:
            continue
        x=cap[a]+cap[b]
        y=radius[h,a]+radius[h,b]
        out.append(dict(a=a,b=b,sea=h,km=r['km'],byArea=x,byDiameter=y,
                        area=r['km']<=x,extent=r['km']<=y,common=r['km']<=min(x,y)))
    return out


def pool(rows,main,definition='common'):
    return clusters([r for r in rows if r[definition]],main)


def analysis(q,out,summary):
    s=summary['seed']
    data=read(out/f'{s}-shore.json')
    export=read(out/f'{s}-contacts.json')
    assert summary['shore']==fingerprint(data)==export['shore']
    assert summary['records']==fingerprint(export)
    folder=q/'network'/'cosine-1'
    b=read(folder/f'{s}-identity.json')
    bank=unpack(folder/f'{s}-ports.npz')
    verify_ports(export['coastContacts'],bank)
    cert=read(folder/f'{s}-cuts.json')
    assert cert['certificate']==fingerprint(b)
    if summary['flooded']:
        raise ValueError('shore contact archive misses a wet bank')
    h=cert['coverage']['ocean']
    main={a['anchorCell'] for a in b['continents']}
    cap,radius=sizes(b,bank)
    rows=local(data['rows'],cap,radius)
    core=pool(rows,main)
    alt=pool(local(data['full'],cap,radius),main)
    coreIds={r['id'] for r in core}
    groups=overlaps(core,b)
    # Removal of all genealogies does not remove a single spatial edge.
    noOrigin=overlaps(core,{'A':[],'B':[]})
    assert [r['group'] for r in noOrigin]==[r['group'] for r in groups]
    seaPairs={(v['sea'],k) for v in core for k in v['members']}
    assert len(seaPairs)==sum(len(v['members']) for v in core)
    manifest=dict(seed=s,origin=summary['physical'],links=rows,groups=core,ancestry=groups)
    (out/f'{s}-local.json').write_text(json.dumps(manifest,separators=(',',':'),allow_nan=False))
    used={a for _,a in seaPairs}
    return dict(seed=s,source=summary['shore'],result=fingerprint(manifest),links=len(rows),
        maximum=max(r['km'] for r in rows) if rows else None,
        byArea=len(pool(rows,main,'area')),byDiameter=len(pool(rows,main,'extent')),
        disagree=sum(r['area']!=r['extent'] for r in rows),local=len(core),
        ocean=sum(r['sea']==h for r in core),members=len(used),ungrouped=len(cap)-len(used),
        localLinks=sum(r['common'] for r in rows),nearestAndLocal=len(coreIds&{v['id'] for v in data['groups']}),
        longest=max((r['km'] for r in rows if r['common']),default=None),
        endpointStable=len(coreIds&{r['id'] for r in alt}),hasOriginLink=sum(bool(r['intersections']) for r in groups),
        contained=sum(x['contained'] for r in groups for x in r['intersections']),
        maximumMembers=max((len(v['members']) for v in core),default=0))


def test():
    assert span(np.array([[1.,0.,0.]]))==0.
    assert np.isclose(span(np.array([[1.,0.,0.],[-1.,0.,0.]])),np.pi*R/1000)
    a=[dict(a=0,b=1,sea=3,km=3.)]
    x={0:1.,1:2.}
    y={(3,0):2.,(3,1):1.}
    assert local(a,x,y)[0]['common']
    assert not local([{**a[0],'km':np.nextafter(3.,4.)}],x,y)[0]['common']
    assert not local(a,x,{**y,(3,1):.5})[0]['common']


if __name__=='__main__':
    test()
    q,out=map(Path,sys.argv[1:3])
    source=read(Path(__file__).parent/'evidence'/'shore.json')
    assert [r['seed'] for r in source]==list(ALL)
    print(json.dumps([analysis(q,out,r) for r in source],indent=1,allow_nan=False))
