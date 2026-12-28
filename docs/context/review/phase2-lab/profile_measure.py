"""Measured bias of continuing lower-level saturation fraction aloft. Units Pa, K, kg/m²."""
from pathlib import Path
import numpy as np
import sys
import json
from vertical import G,specific,ZERO
from profile_data import TRAIN,HOLDOUT,YEARS,LEVELS,setup,E,FILE,sha

PRESSURE=100*np.array(LEVELS,dtype=float)
P=PRESSURE[:,None]


def sums(q,bottom):
    assert bottom in (11,12) and q.shape[0]==13
    bits=(q[1:]+q[:-1])*(np.diff(P,axis=0)/(2*G))
    # 100–850 and 850 to the lowest completely supported level.
    return bits[1:10].sum(0),bits[10:bottom].sum(0)


def examine(x,bottom):
    surface=x['p']
    t=x['t']
    q=x['q']
    eligible=surface>PRESSURE[bottom]
    invalid=np.any(q[1:bottom+1]<0,axis=0)
    mask=eligible&~invalid
    if not mask.any():
        raise ValueError('unsupported pressure range')
    sat=specific(t,P)
    u,d=sums(q,bottom)
    U,D=sums(sat,bottom)
    assert np.all(U>0)&np.all(D>0)
    lo=d/D
    hi=u/U
    pred=lo*U
    fixed=(pred-u)
    result={'trials':int(len(mask)),'unavailable':int((~eligible).sum()),
            'negative':int((invalid&eligible).sum()),'valid':int(mask.sum())}
    def group(part):
        w=x['w'][part]
        weight=w.sum()
        def mean(v):
            return float(v[part]@w/weight)
        def rms(v):
            return float(np.sqrt(mean(v*v)))
        measured=u+d
        tc=x['column']
        return dict(n=int(part.sum()),weight=float(weight),lower=mean(lo),upper=mean(hi),contrast=mean(lo-hi),
            greater=mean(lo>hi),same=mean(lo==hi),overLower=mean(lo>1.),overUpper=mean(hi>1.),
            abovePoint=mean(np.any(q[1:bottom+1]>sat[1:bottom+1],axis=0)),
            measured=mean(measured),vapour=mean(tc),unresolved=mean(tc-measured),
            unresolvedRMS=rms(tc-measured),reconstructed=mean(pred+d),bias=mean(fixed),rmse=rms(fixed),
            lowerMass=mean(d),upperMass=mean(u),lowerCap=mean(D),upperCap=mean(U),
            globalBias=float(fixed[part]@w/(measured[part]@w)))
    for k,index in [('all',mask),('warm',mask&(x['surface']>=ZERO)),('cold',mask&(x['surface']<ZERO))]:
        result[k]=group(index) if index.any() else None
    return result


def mean(data):
    out={}
    for k in ('all','warm','cold'):
        rows=[d[k] for d in data if d[k] is not None]
        if not rows:
            continue
        w=np.array([r['weight'] for r in rows])
        q={name:float(np.average([r[name] for r in rows],weights=w)) for name in rows[0]
           if name not in ('n','weight','globalBias','rmse','unresolvedRMS')}
        for name in ('rmse','unresolvedRMS'):
            q[name]=float(np.sqrt(np.average([r[name]**2 for r in rows],weights=w)))
        q.update(n=sum(r['n'] for r in rows),weight=float(w.sum()),globalBias=q['bias']/q['measured'],
            positiveEvents=sum(r['bias']>0 for r in rows),windows=len(rows))
        assert abs(q['bias']-(q['reconstructed']-q['measured']))<1.e-11
        out[k]=q
    return out


def controls():
    e=np.ones((13,1))*.001
    u,d=sums(e,11)
    assert np.allclose((u+d)*G,82.5,rtol=1.e-14)
    t=np.ones_like(e)*270
    a=dict(p=np.array([101325.]),surface=t[0],w=np.ones(1),q=specific(t,P)*.5,t=t,column=np.array([5.]))
    assert examine(a,12)['all']['bias']==0
    a['q'][2]*=.5
    assert examine(a,12)['all']['bias']>0
    a['q'][2]*=4
    assert examine(a,12)['all']['bias']<0
    for changes in (dict(p=np.array([92500.])),dict(q=-e)):
        try:
            examine({**a,**changes},11)
        except ValueError:
            pass
        else:
            raise RuntimeError('invalid level or material accepted')


def main(out):
    controls()
    get=setup(out)
    rows=[]
    for y in YEARS:
        for j in range(4):
            for part in (('development','sector') if y in TRAIN else ('held',)):
                x=get(y,j,part)
                rows.append(dict(year=y,quarter=j,part=part,block=x['block'],
                    layers={str(LEVELS[k]):examine(x,k) for k in (11,12)}))
    grouped={part:{k:mean([r['layers'][k] for r in rows if r['part']==part]) for k in ('925','1000')}
                       for part in ['development','sector','held']}
    return dict(sources=sha(FILE.read_bytes()),rows=rows,groups=grouped)


if __name__=='__main__':
    print(json.dumps(main(Path(sys.argv[1])),indent=1,allow_nan=False))
