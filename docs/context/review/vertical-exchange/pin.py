"""Reconstruct the archived carrier state only where the source arrays are needed."""
from functools import cache
import json,sys
from pathlib import Path
import numpy as np
HERE=Path(__file__).resolve().parent
BASE=HERE.parent/'air-balance'
sys.path.insert(0,str(BASE))
from carrier import columns,project,DAY,digest
from worlds import SHAPE,DX,KM,model
from cycle import season


# Historic controls are opened only by their explicit readers.
@cache
def _archive(name):
    if name == 'PAIRS':
        from worlds import PAIRS
        return PAIRS
    raise AttributeError(name)


__getattr__ = _archive


def setup(d,i,wrap=False):
    info,g,old,state,z,fields=model(d/'causal-slip',i)
    w=fields['prevailingWindField']
    u,v=[np.asarray(w[k+'Values']).reshape(SHAPE) for k in ('x','y')]
    speed=old[0].speed
    thermal=np.asarray(fields['latitudeBandBaselineField']['values']).reshape(SHAPE)
    a,c=columns(np.maximum(z,0)*KM,thermal,speed)
    g.flow,meta=project(a,speed/np.hypot(u,v)*u,speed/np.hypot(u,v)*v,DX,wrap)
    path=BASE/'evidence'/('seam' if wrap else 'wall')/f"{info['seed']}.json"
    ref=json.loads(path.read_bytes())
    assert info==ref['info'] and meta==ref['meta'] and digest(a)==ref['air']['hash']
    assert state.signature()==ref['initial']
    return ref,g,c,state,z,thermal,a


def section(d,out):
    r,g,c,s,z,l,a=setup(d,0)
    diag=json.loads((BASE/'evidence/diagnose.json').read_bytes())[0]
    assert diag['seed']==r['info']['seed']==2027808484
    peak=tuple(r['annual']['peakYX'])
    assert diag['peakHeightKm']==z[peak]*KM
    # Freeze immediately before the first season used for the annual map.
    for j in range(8):
        season(s,g,c[j%4],maxdt=r['dt'])
        assert s.signature()==r['history'][j]['end']
    flatA,flat=columns(z*0,l,c[0].speed)
    def faces(pos):
        y,x=pos
        for k,(dy,dx) in enumerate(((0,1),(0,-1),(1,0),(-1,0))):
            dest=y+dy,x+dx
            if 0<=dest[0]<128 and 0<=dest[1]<256:
                incoming=g.flow.speed[k^1][dest]*a[dest]
                outgoing=g.flow.speed[k][pos]*a[pos]
                yield dest,float(incoming-outgoing)
    def trace(direction):
        line=[peak]
        for j in range(8):
            options=[(direction*f,k) for k,f in faces(line[-1]) if direction*f>0 and k not in line]
            if not options:break
            line.append(max(options)[1])
        return line[1:]
    points=trace(1)[::-1]+[peak]+trace(-1)
    def column(a,c,k):
        return dict(A=a[k],K=c[0].t[k],Pa=c[0].p[k],sat=c[0].capacity[k])
    rows=[dict(yx=k,zKm=max(0,z[k])*KM,Q=s.vapor[k],liquid=s.liquid[k],snow=s.snow[k],
               film=s.land[k],stream=s.stream[k],terrain=column(a,c,k),flat=column(flatA,flat,k),
               inwardKgPerMS=list(faces(k))) for k in points]
    np.savez(out/'initial.npz',**vars(s))
    return dict(seed=diag['seed'],dx=DX,peakYX=peak,fluxHash=r['meta']['fluxHash'],dt=r['dt'],
                initial=s.signature(),year=3,season=0,section=rows)


if __name__=='__main__':
    print(json.dumps(section(*map(Path,sys.argv[1:])),indent=1))
