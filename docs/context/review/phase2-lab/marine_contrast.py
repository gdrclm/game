"""Check the exact physical interventions through all reconstructed environmental consumers."""
import sys
import json
from pathlib import Path
import numpy as np
from environment_contrast import current,load,compare,read,E,content,unpack,take
from marine_effect import identity
from outlet_check import check,Planet


def profile(out,c):
    head=c['physics']
    s=c['seed']
    a=out/c['mode']/'bound'
    doc=take((a/f'{s}-physics.json').read_bytes(),head['sha'])
    x=unpack(a/f'{s}-physics.npz')
    q=unpack(a/f'{s}-berths.npz')
    assert doc['measure']==head['measure']==content(x)
    assert c['shores']['source']==content(q)
    assert c['origin']==head['origin']==doc['origin']
    assert doc['mouth']==c['mouth']['sha'] and doc['coast']==c['shores']['sha']
    assert doc['front']==c['front']['sha'] and doc['clock']==c['mouth']['clock']
    return q['pairs'],x


def reference(out,j):
    t={k:read(E/(v+'.json'))[j] for k,v in (
       ('physics','coast-physics'),('shores','environment-shores'),('mouth','coast-outlets'))}
    t['front']=read(E/'coast-clock.json')['states'][j]
    return profile(out,{**t['physics'],**t})


def diff(b,r):
    assert np.array_equal(b[0],r[0])
    fixed=['km','depthKm','groundKm','slope','hazardRoughness','enclosureScore',
           'edgeExposure','shorelineComplexity','adjacentLandEdgeRatio','shorelineAdjacency']
    result={}
    for k,a in b[1].items():
        v=r[1][k]
        d=abs(a-v)
        if k in fixed:
            assert np.array_equal(a,v)
        else:
            assert np.isfinite(d).all()
            result[k]=dict(changed=int((a!=v).sum()),maximum=float(d.max()),lengthMean=float(np.average(d,weights=b[1]['km'])))
    return dict(pairs=len(b[0]),geometry=content(dict(pairs=b[0],**{k:b[1][k] for k in fixed})),values=result)


def cross(out):
    base=current(out)
    ref=[reference(out,j) for j in (0,1,2)]
    rows=read(E/'marine-column.json')
    chain=read(E/'marine-cascades.json')
    domains=read(E/'marine-domains.json')
    fields=[]
    physics=[]
    trials=[]
    for i,(r,c,d) in enumerate(zip(rows,chain,domains,strict=True)):
        identity(r,i)
        assert i==c['trial']==d['key'] and d['origin']==r['origin']==c['origin']
        y=load(out,r,c['environment'],c['scope'],d['domains'],c['access'])
        u=profile(out,c)
        j=1 if i==1 else 0
        # The JS cut uses the original, unrefined clock even in the last trial.
        a=compare(base[j],y)
        assert d['changes']['start']==a['initial'] and d['changes']['finish']==a['final']
        for field in ('food','scarcity'):
            for key,stat in a['groups'][field].items():
                cut=d['changes']['results'][key]
                assert stat['changed']==sum(cut['counts'][4:])
                assert abs(cut['absolute'][4]-stat['meanAbs'])<1.e-13
        assert d['changes']['land']==a['land']
        assert all(g['changed']==0 for g in a['groups']['historical'].values())
        trials.append(dict(key=i,changes=a,shore=diff(ref[j],u)))
        fields.append(y)
        physics.append(u)
        print(i,d['mode'],a['dry'],a['groups']['food']['foodStress']['meanAbs'],file=sys.stderr)
    assert len(trials)==5
    def pair(b,t,u,v):
        return dict(changes=compare(b,t),shore=diff(u,v))
    return dict(tests=trials,refined=pair(base[2],fields[4],ref[2],physics[4]),
                 convergence=pair(fields[0],fields[4],physics[0],physics[4]))


def outlets(out):
    p=Planet()
    result=[]
    for i,(r,c) in enumerate(zip(read(E/'marine-column.json'),read(E/'marine-cascades.json'),strict=True)):
        identity(r,i)
        assert i==c['trial'] and r['origin']==c['origin']
        result.append(check(out,p,r,c['environment'],c['shores'],c['mouth']))
    return result


if __name__=='__main__':
    test=outlets if sys.argv[2:]==['--outlets'] else cross
    print(json.dumps(test(Path(sys.argv[1])),indent=1,allow_nan=False))
