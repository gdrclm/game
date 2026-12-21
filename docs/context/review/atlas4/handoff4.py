"""Read-only consumer of proven observations. No viewport, camera or client import upstream."""
import json
import sys
import subprocess
from tempfile import TemporaryDirectory
from pathlib import Path
from hashlib import sha256
import numpy as np
from settings import HERE
from tiles import surface, KM, N, digest
from proof4 import read, Planet, load, fingerprint, reject
from simulation import season_signature

SCALE=8
ROW=np.dtype([(k,'<i4') for k in ('token','parent','anchor','sea')]+
             [(k,'<f8') for k in ('z','q','temperature')])
assert ROW.itemsize==40


def units():
    columns={}
    def add(names,unit,period):
        for k in names.split():
            assert k not in columns
            columns[k]=[unit,period]
    add('snow film lake open','kg/m2','end') # film and open report the warm part only
    add('airDeficit condensation convective conversion demand evap filmEvap lakeEvap melt '
        'precip rain returned runoff snowfall spill sublimation terminal','kg/m2','sum')
    add('runoffSquared','(kg/m2)^2','sum')
    add('availableEnergy heatUsed sensible','J/m2','sum')
    add('windSpeed','m/s','forcing')
    add('temperature','K','forcing')
    add('saturation','fraction','mean')
    add('maxRate','kg/m2/h','max')
    add('fallSpeedBound','m/s','upper bound at peak')
    add('wetFraction','indicator','end')
    add('inundated','indicator','any lake')
    add('lakeDays streamDays snowDays','day','sum')
    add('activeSeconds','s','sum')
    add('starts','count','sum')
    for event in ('rain','gale','storm'):
        add(event+'_onsets','count','sum')
        add(event+'_hours','hour','sum')
        add(event+'_longest','hour','max with carry')
    return columns


def edge_check(t,p):
    # Independent raster traversal on the parameter charts. Coarse nodes are
    # indices repeated in a lookup table, never repeated material observations.
    h,w=128*SCALE,256*SCALE
    n=len(t.parent)
    finer=t.tokens[t.start]>=0
    table=t.start[:,None]+finer[:,None].astype(np.int32)*np.arange(64,dtype=np.int32)
    a=table.reshape(128,256,8,8).transpose(0,2,1,3).reshape(h,w)
    assert np.array_equal(np.bincount(a.ravel()),np.where(t.tokens<0,64,1))
    def code(i,j):
        x,y=i.ravel(),j.ravel()
        mask=x!=y
        return np.minimum(x[mask],y[mask]).astype(np.int64)*n+np.maximum(x[mask],y[mask])
    # Full eastward scan with wrap. The north and south borders fold onto
    # themselves. At a chart corner two faces can have the same endpoints.
    observed=np.unique(np.concatenate([code(a,np.roll(a,-1,axis=1)),code(a[1:],a[:-1]),
                                        code(a[0],a[0,::-1]),code(a[-1],a[-1,::-1])]))
    supplied=t.i.astype(np.int64)*n+t.j
    assert np.array_equal(observed,supplied)
    i,j=t.parent[t.i],t.parent[t.j]
    join=lambda i,j:abs(i%256-j%256)+abs(i//256-j//256)>1
    assert join(p.i,p.j).sum()==382
    folded=join(i,j)
    seam=digest(supplied[folded],t.km[folded])
    assert np.any(((i==81)&(j==174))|((j==81)&(i==174)))
    changes=(t.tokens[t.i]<0)!=(t.tokens[t.j]<0)
    shore=(t.z[t.i]>0)!=(t.z[t.j]>0)
    assert not np.any(changes&shore)
    assert int(shore.sum())==len(t.bank)+t.flooded
    assert np.all(t.sea[i[~shore&(t.z[t.i]<=0)]]==t.sea[j[~shore&(t.z[t.i]<=0)]])
    return dict(edges=len(observed),mixed=int(changes.sum()),macroFaces=int(p.seam.sum()),
        folded=int(folded.sum()),nonCartesianMacroFaces=int(join(p.i,p.j).sum()),
        coastline=int(shore.sum()),waterAcrossFold=int(np.sum(folded&~shore&(t.z[t.i]<=0))),
        accessAcrossFold=int((shore&folded).sum()),foldHash=seam,geometry=digest(supplied,t.km))


def view(meta,t,x,o):
    records=np.empty(len(t.parent),dtype=ROW)
    records['token']=t.tokens
    records['parent']=t.parent
    records['anchor']=x['major'][t.parent]
    records['sea']=t.sea[t.parent]
    records['z']=t.z
    records['q']=x['q'][t.parent]
    records['temperature']=o['temperature'][-1,t.parent]
    header=json.dumps(meta,separators=(',',':'),allow_nan=False)
    wire=sha256(header.encode()+records.tobytes()).hexdigest()
    with TemporaryDirectory() as d:
        path=Path(d)/'diagnostic.bin'
        records.tofile(path)
        v=json.loads(subprocess.check_output(['node',HERE/'view4.cjs',path,header,wire]))
        assert v['wire']==wire and path.read_bytes()==records.tobytes()
        assert all(r['keys']==len(records) for r in v['reports'])
        assert len({r['zoom'] for r in v['reports']})==3
    return v


def inspect(p,y,seed,folder='joint'):
    base=y/folder
    cert=read(base/f'{seed}-proof.json')
    m,x,o=load(p,y,seed,folder,pinned=cert['identity'])
    t=surface(p,x,o)
    ids=np.arange(len(t.parent))
    assert np.array_equal(t.address(t.tokens),ids)
    reject(t.address,[64*N])
    fine=t.parent[t.tokens>=0][0]
    coarse=t.parent[t.tokens<0][0]
    reject(t.address,[-1-fine])
    reject(t.address,[64*coarse])
    # Reduction to source cells, including partial grids and transitions.
    weight=np.where(t.tokens<0,1.,1/64)
    def back(data):
        return np.bincount(t.parent,weights=weight*data)
    assert np.array_equal(back(np.ones_like(weight)),np.ones(N))
    residual=float(np.max(abs(back(t.z)-x['z'])))
    assert residual<1e-13
    assert np.array_equal(x['roots'][x['major']],x['major'])
    assert np.all((x['share']>=0)&(x['share']<=1+1e-12))
    # Fields are bound by the physical parent at each time, never by chart XY.
    cols=units()
    assert sorted(cols)==m['fields']
    for k in ('open','snow','precip','temperature','returned','runoff','lake'):
        for data in o[k]:
            np.testing.assert_allclose(back(data[t.parent]),data,atol=1.e-13,rtol=3.e-14)
    mesh=edge_check(t,p)
    meta=dict(size=len(ids),version=m['version'],seed=seed,hash=fingerprint(m),subdivision=SCALE,
              width=256,height=128,mesh=m['mesh'])
    report=view(meta,t,x,o)
    assert season_signature(x)==m['staticHash']
    assert [season_signature({k:v[j].reshape(128,256) for k,v in o.items()}) for j in range(12)]==[
           s['source'] for s in m['seasons']]
    assert fingerprint(read(base/f'{seed}.json'))==meta['hash']
    return dict(**meta,macroAreaM2=p.area,kmPerV=KM,periodDays=90,periods=12,wire=report,
                elevationErrorV=residual,regionalCells=int((t.tokens>=0).sum()),
                macroOnly=int((t.tokens<0).sum()),landfalls=len(t.bank),**mesh,
                parentSignature=digest(t.parent,x['major'],x['share'],x['down'],x['basins']),
                timeline=fingerprint([q['source'] for q in m['seasons']]),columns=fingerprint(cols))


if __name__=='__main__':
    p=Planet()
    print(json.dumps(dict(columns=units(),worlds=[inspect(p,Path(sys.argv[1]),int(s))
                    for s in sys.argv[2:]]),indent=1,allow_nan=False))
