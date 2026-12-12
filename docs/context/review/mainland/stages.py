"""Reconcile paired raw observer maps. Usage: python stages.py RAW"""
from pathlib import Path
import sys
import json
import numpy as np
from forms import describe,decode,measure

out=Path(__file__).parent
raw=Path(sys.argv[1])
modes=['default','finiteAxis','span','mainland','motion','aligned']
modes.extend(base+'-'+channel for base in ('default','mainland') for channel in ('upliftField','platePressureField'))
review=[2027808484,1168653571,1541067307,2027109451]
controls=[1541067307,2027109451]

def read(name):
    return {r['seed']:r for r in map(json.loads,(raw/(name+'.jsonl')).read_text().splitlines())}

def xy(p):
    return np.array([p['x'],p['y']])

def footprint(fields):
    y,x=np.indices((128,256))
    seeds=sorted(fields['plateSeeds'],key=lambda p:p['plateId'])
    centres=np.array([xy(s['seedPoint']) for s in seeds])
    owners=np.argmin([(x-a)**2+(y-b)**2 for a,b in centres],axis=0)
    faces={}
    for axis in (0,1):
        for i,j in zip(*np.nonzero(np.diff(owners,axis=axis))):
            a,b=sorted((owners[i,j],owners[i+(axis==0),j+(axis==1)]))
            key=tuple(seeds[k]['plateId'] for k in (a,b))
            faces.setdefault(key,[]).append([(j+.5,i+.5),(j+.5-(1-axis),i+.5-axis)])
    assert len(faces)==len(fields['boundaries'])
    result={}
    for b in fields['boundaries']:
        ends=np.asarray(faces[tuple(b['plateIds'])])
        a,e=map(xy,b['loadSpan'])
        normal=np.diff([xy(p) for p in b['seedPoints'].values()],axis=0)[0]
        u=(e-a)/np.linalg.norm(e-a)
        assert abs(normal.dot(u))<1e-8
        proj=(ends-a)@u
        assert abs(proj.min())<1e-8 and abs(proj.max()-np.linalg.norm(e-a))<1e-8
        result[b['boundaryId']]=len(ends)
    return result

def rebuild(fields,finite):
    # Independent quadrature over the actual contact interval. C3 and
    # position-only controls use the distance to the nearest point.
    y,x=np.indices((128,256))
    z=np.zeros_like(x,float)
    radius=fields['radius']
    nodes,weights=np.polynomial.legendre.leggauss(64)
    evidence=[]
    for b in fields['boundaries']:
        a,e=map(xy,b.get('loadSpan',b['seedPoints'].values()))
        length=np.linalg.norm(e-a)
        u,v=(e-a)/length
        t=((x-a[0])*u+(y-a[1])*v)/radius
        d=np.abs((x-a[0])*v-(y-a[1])*u)/radius
        strength=b['futureSignals']['upliftPotential']
        if finite:
            half=np.sqrt(np.maximum(0,1-d*d))
            lower=np.maximum(-t,-half)
            upper=np.minimum(length/radius-t,half)
            where=upper>lower
            delta=np.zeros_like(z)
            for lowerPart,upperPart in [(lower,np.minimum(upper,0)),(np.maximum(lower,0),upper)]:
                valid=where&(lowerPart<upperPart)
                lo,hi=lowerPart[valid],upperPart[valid]
                pos=(lo+hi)[:,None]/2+(hi-lo)[:,None]/2*nodes
                integral=np.sum(weights*(1-np.hypot(pos,d[valid,None]))**2,axis=1)
                delta[valid]+=integral*(hi-lo)/2*1.5
        else:
            delta=np.maximum(0,1-np.hypot(d,t-np.clip(t,0,length/radius)))**2
        z=np.maximum(z,delta*strength)
        evidence.append(dict(id=b['boundaryId'],normal=b['relativeMotion']['normalComponent'],
            peak=strength,maxContribution=float(delta.max()*strength),length=float(length),span=[a.tolist(),e.tolist()]))
    residual=float(np.max(np.abs(z.ravel()-fields['uplift'])))
    assert residual<2e-6, residual
    return residual,evidence

def profile(fields,contact):
    # Diagnostic bands of the existing uplift radius around both possible
    # source locations, restricted to published ridge boundary IDs.
    y,x=np.indices((128,256))
    mask=np.zeros_like(x,bool)
    candidates={r['boundaryId'] for r in fields['lines']}
    for b in contact['boundaries']:
        if b['boundaryId'] not in candidates: continue
        a,e=map(xy,b.get('loadSpan',b['seedPoints'].values()))
        u,v=e-a
        t=np.clip(((x-a[0])*u+(y-a[1])*v)/(u*u+v*v),0,1)
        mask|=np.hypot(x-a[0]-u*t,y-a[1]-v*t)<=fields['radius']
    return mask

def stages(seed,rows):
    data={}
    for mode,cases in rows.items():
        if seed in cases:
            data[mode]=json.loads((raw/mode/f'{seed}.json').read_text())['fields']
    base=data['default']
    exp=data['mainland']
    summary={}
    counts=footprint(exp)
    for mode,f in data.items():
        row=rows[mode][seed]
        obs=row['observation']
        m=obs['morphology']
        stages={key:np.asarray(values) for key,values in f.items()
                if isinstance(values,list) and len(values)==32768}
        initial=stages['initial']
        signed=stages['signed']
        uplift=stages['uplift']
        assert np.array_equal(signed>0,decode(m['mask']).ravel())
        assert np.array_equal(initial,base['initial']) and np.array_equal(stages['crust'],base['crust'])
        assert f['plateSeeds']==base['plateSeeds']
        assert (f['motion']!=base['motion'])==(mode in ('motion','aligned'))
        assert obs['water']['inventory']['equivalentDepth']==rows['default'][seed]['observation']['water']['inventory']['equivalentDepth']
        assert obs['water']['inventory']['draw']==rows['default'][seed]['observation']['water']['inventory']['draw']
        if mode not in ('motion','aligned'):
            assert m['sourceHashes']['contacts']==rows['default'][seed]['observation']['morphology']['sourceHashes']['contacts']
        if mode in ('motion','aligned'):
            control=base if mode=='motion' else exp
            assert [v for v in f['motion'] if v['plateId']!='plate_04']==[v for v in control['motion'] if v['plateId']!='plate_04']
            def unaffected(source):
                return [b for b in source['boundaries'] if 'plate_04' not in b['plateIds']]
            assert unaffected(f)==unaffected(control)
            assert obs['contactEvidence']==rows['default' if mode=='motion' else 'mainland'][seed]['observation']['contactEvidence']
        if '-' in mode:
            reference=data[mode.split('-')[0]]
            for key in ('uplift','subsidence','fracture','pressure','boundaries','lines'):
                assert f[key]==reference[key]
            assert f['mass']!=reference['mass']
        residual,edges=rebuild(f,mode.split('-')[0] in ('mainland','finiteAxis','aligned'))
        for edge in edges: edge['unitFaces']=counts[edge['id']]
        major=np.zeros((128,256),bool)
        for body,mask in measure((signed>0).reshape(128,256)): major|=mask
        def coverage(carrier):
            band=profile(f,carrier)
            return dict(cells=int(band.sum()),exposed=int((major&band).sum()),largeCells=int(major.sum()))
        level=obs['water']['inventory']['cutoff']
        def crossings(left,right):
            return int(np.sum((left>level)!=(right>level)))
        def corr(field):
            return float(np.corrcoef(uplift,field)[0,1]) if field.std() and uplift.std() else None
        record=json.loads((raw/mode/f'{seed}.json').read_text())
        region=None
        if record.get('grid') and record.get('regional'):
            grid=record['grid']
            z=np.array(record['regional']).reshape(grid['height'],grid['width'])
            sub=grid['subdivision']
            anchors=z[::sub,::sub]
            window=signed.reshape(128,256)[grid['originY']:grid['originY']+anchors.shape[0],grid['originX']:grid['originX']+anchors.shape[1]]
            region=dict(**grid,anchors=anchors.size,land=int(np.sum(z>0)),
                signDifference=int(np.sum((anchors>0)!=(window>0))),
                rms=float(np.sqrt(np.mean((anchors-window)**2))))
        summary[mode]=dict(regional=region,status=row['status'],strict=row['exported'],reason=row.get('reason'),
            geographic=row['admission']['reasons'],supports=row['admission']['continents'],
            sources=m['sourceHashes'],hashes=obs['hashes'],casePackages=row.get('packages'),
            metrics=describe(decode(m['mask'])),before=describe(decode(m['before'])),
            maxLoadResidual=residual,loads=edges,axes=m['axes'],climate=obs['model']['marineClimate'],
            mainlandInCentreBand=coverage(base),mainlandInFaceBand=coverage(exp),
            rmsDeltaVsC3={name:float(np.sqrt(np.mean((field-base[name])**2))) for name,field in stages.items()},
            correlationWithUplift={name:corr(field) for name,field in stages.items()},
            responseMax=m['materialMax'],inventory=obs['water']['inventory']['equivalentDepth'],
            datum=level,postAbrasionDepth=obs['water']['final']['equivalentDepth'],
            materialSignChangesAtFixedLevel=crossings(stages['inheritedBlend'],stages['responded']),
            volcanicSignChangesAtFixedLevel=crossings(stages['responded'],stages['responded']+stages['volcanic']),
            marineSignChanges=int(np.sum((stages['preMarine']>0)!=(signed>0))),
            marineHeightChanges=m['abrasionCells'],islandCapacity=row['admission']['connected'],
            mountains=len(row['admission']['mountains']),passages=len(row['admission']['passages']),
            causal=row.get('phase2Data',{}).get('causalSourceReplay','not_run'))
    return summary

if __name__=='__main__':
    rows={name:read(name) for name in modes}
    rows['default'].update(read('extra'))
    for mode in set(modes)-{'default','mainland'}:
        assert sorted(rows[mode])==controls
    repeats=read('repeat')
    assert set(repeats)==set(rows['mainland'])
    for s,r in repeats.items():
        assert r.pop('deterministic') and r==rows['mainland'][s]
    result={seed:stages(seed,rows) for seed in review+[42,3224355349,2546155002]}
    (out/'stages.json').write_text(json.dumps(result,indent=1)+'\n')
