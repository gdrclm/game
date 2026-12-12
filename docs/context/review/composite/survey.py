"""Measured present-day transects and shape templates. No modeled time or sea level."""
import json
from pathlib import Path
import sys
from collections import Counter, defaultdict
import numpy as np
import shapely as sh

ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent/'bodies'))
import spatial as s
import bodies as b

A=4*np.pi*s.R**2
CELL=A/(256*128)
S=np.sqrt(CELL)/s.STEP
assert abs(S-json.loads((b.ROOT/'results.json').read_text())['grids']['sphereArea'][2])<1e-14
MARGINS=['C-','S-','T-','U-']
DIRECTIONS={'N':(-1,0),'S':(1,0),'E':(0,1),'W':(0,-1)}
VERSION='composite-columns-lab-v1'


def load(folder):
    typ=s.read(folder,'crust1.0-addon.tar.gz','CNtype1-1.txt',str).ravel()
    layers=-np.diff(s.read(folder,'crust1.0.tar.gz','crust1.bnds')[:,2:],axis=1)
    mass=layers*s.read(folder,'crust1.0.tar.gz','crust1.rho')[:,2:8]
    T=layers.sum(1)
    M=mass.sum(1)
    Sed=layers[:,:3].sum(1)
    Ms=mass[:,:3].sum(1)
    data=np.array([T,M/T,M,Sed,Ms,T-Sed,M-Ms]).T
    grid=np.arange(len(T)).reshape(180,360)
    i=np.r_[grid[:-1].ravel(),grid.ravel()]
    j=np.r_[grid[1:].ravel(),np.roll(grid,-1,1).ravel()]
    same=typ[i]==typ[j]
    graph=s.coo_matrix((np.ones(int(same.sum())),(i[same],j[same])),shape=(T.size,)*2)
    _,ids=s.connected_components(graph,directed=False)
    lat=np.deg2rad(89.5-grid.ravel()//360)
    weights=np.cos(lat)
    group=np.full(len(T),-1)
    split=[]
    for k,code in enumerate(sorted(set(typ))):
        mask=typ==code
        group[mask]=4*k+np.searchsorted(s.q(T[mask],weights[mask],(.25,.5,.75)),T[mask])
    for k in range(len(b.T)):
        sel=group==k
        row=np.average(data[sel],weights=weights[sel],axis=0)
        assert np.allclose(row[[0,2]],[b.T[k],b.M[k]],rtol=0,atol=1e-10)
        split.append(row[[3,4]].tolist())
    return typ,data,ids,lat,group,split


def rays(typ,ids,lat):
    for core in np.flatnonzero(np.isin(typ,s.QUIET[1:])):
        y,x=divmod(int(core),360)
        for face,(dy,dx) in DIRECTIONS.items():
            run=[]
            for k in range(1,361):
                row=y+k*dy
                if not 0<=row<180:
                    t='pole'
                    break
                j=row*360+(x+k*dx)%360
                t=str(typ[j])
                if t not in MARGINS:
                    break
                run.append(j)
            if not run and t==typ[core]:
                continue
            weight=s.STEP*(np.cos(lat[core]-dy*np.pi/360) if dy else 1.)
            yield dict(body=int(ids[core]),start=int(core),face=face,zone=run,
                       end=None if t=='pole' else j,terminal=t,edgeKm=weight,
                       lengthKm=s.STEP*len(run)*(1 if dy else np.cos(lat[core])))


def template(d,cells,paths,group):
    # Cylindrical equal-area chart. Cut at the largest unused longitude gap.
    y,x=np.divmod(cells,360)
    lon=np.unique(x)
    cut=lon[(np.diff(np.r_[lon,lon[0]+360]).argmax()+1)%len(lon)]
    step=np.pi/180
    scale=np.cos(np.average((89.5-y)*step,weights=np.cos((89.5-y)*step)))
    def coords(idx):
        r,c=divmod(idx,360)
        a=(c-cut)%360
        return [a*scale,np.cos((r+1)*step)/(step*scale),
                (a+1)*scale,np.cos(r*step)/(step*scale)]
    boxes=np.array([coords(i) for i in cells])
    area=(boxes[:,2]-boxes[:,0])*(boxes[:,3]-boxes[:,1])
    centers=(boxes[:,2:]+boxes[:,:2])/2
    origin=np.average(centers,weights=area,axis=0)
    pos=centers-origin
    cov=(pos.T*area)@pos+np.diag(area@((boxes[:,2:]-boxes[:,:2])**2)/12)
    theta=.5*np.arctan2(2*cov[0,1],cov[0,0]-cov[1,1])
    boxes-=np.tile(origin,2)
    shape=sh.union_all(sh.box(*boxes.T))
    assert shape.geom_type=='Polygon' and shape.is_valid and abs(shape.area-d['area'])<1e-9,(d['id'],shape.geom_type,sh.is_valid_reason(shape),shape.area,d['area'])
    ref=np.zeros(len(b.T))
    for station in d['stations']:
        for k,w in station['profiles']:
            ref[k]+=station['area']*w
    assert np.max(abs(ref-np.bincount(group[cells],area,minlength=len(ref))))<1e-9
    # Count rows/columns containing disconnected intervals, not a skeleton branch count.
    def gaps(lines,values):
        return sum(int(np.any(np.diff(np.sort(values[lines==k]))>1)) for k in np.unique(lines))
    regions=[]
    for r in paths:
        dy,dx=DIRECTIONS[r['face']]
        start=coords(r['start'])
        a=start[0]
        end=coords(r['zone'][-1])
        if dx:
            end[0]=a+dx*len(r['zone'])*scale
            end[2]=a+(dx*len(r['zone'])+1)*scale
        bounds=[end[0] if dx<0 else start[2] if dx else start[0],
                end[1] if dy>0 else start[3] if dy else start[1],
                end[2] if dx>0 else start[0] if dx else start[2],
                end[3] if dy<0 else start[1] if dy else start[3]]
        regions.append([r['start'],r['face'],(bounds-np.tile(origin,2)).tolist()])
    shapeStats=dict(holes=len(shape.interiors),rectangle=abs(shape.envelope.area-shape.area)<1e-10,
                    oneBand=len(d['stations'])==1,multi=gaps(y,(x-cut)%360)+gaps((x-cut)%360,y))
    return dict(angle=theta,source=cells.tolist(),boxes=boxes.tolist(),profile=group[cells].tolist(),
                regions=regions,shape=shapeStats)


def compile_data(folder):
    typ,data,ids,lat,group,split=load(folder)
    raw=list(rays(typ,ids,lat))
    full=[r for r in raw if r['zone'] and r['terminal']=='A1']
    direct=[r for r in raw if not r['zone'] and r['terminal']=='A1']
    assert abs(sum(r['edgeKm'] for r in direct)/sum(b.OBS['oceanContactKm'].values())-b.OBS['quietContactFraction'])<1e-12
    by_id=defaultdict(list)
    for r in full:
        by_id[r['body']].append(r)
    donors={str(d['id']):template(d,np.flatnonzero(ids==d['id']),by_id.get(d['id'],[]),group)
            for d in b.OBS['donors']}
    def summarize(rows):
        w=np.array([r['edgeKm'] for r in rows])
        def stats(x):
            return np.array([s.q(a,w) for a in np.asarray(x).T]).tolist()
        zones=[data[r['zone']] for r in rows]
        margin=np.array([p.mean(0) for p in zones])
        margin[:,1]=margin[:,2]/margin[:,0]
        core=data[[r['start'] for r in rows]]
        ocean=data[[r['end'] for r in rows]]
        return dict(n=len(rows),lengthKm=s.q(np.array([r['lengthKm'] for r in rows]),w),
                    core=stats(core),margin=stats(margin),ocean=stats(ocean),
                    insideRange=stats([np.ptp(p,axis=0) for p in zones]),
                    entry=stats([p[0]-x for p,x in zip(zones,core)]),
                    exit=stats([x-p[-1] for p,x in zip(zones,ocean)]),
                    apparentStretch=s.q(core[:,5]/margin[:,5],w),
                    thicker=int((margin[:,5]>core[:,5]).sum()))
    unique=sorted({i for r in full+direct for i in [r['start'],*r['zone'],r['end']]})
    survey=dict(version=VERSION,area=A,cell=CELL,step=np.sqrt(CELL),L=s.STEP,ratio=S,
                Hstar=s.HSTAR,beta=b.EARTH['beta'],archives=s.LEDGER['archives'],
                columns=['T','rho','M','sedT','sedM','crystalT','crystalM'],
                exits=dict(Counter(('margin/' if r['zone'] else 'direct/')+r['terminal'] for r in raw)),
                full=summarize(full),axis={v:summarize([r for r in full if r['face'] in v]) for v in ['NS','EW']},
                distinctBodies=len(by_id),direct=len(direct),distinctMargin=len({i for r in full for i in r['zone']}),
                steps=dict(Counter(str(typ[i]) for r in full for i in r['zone'])),
                shapes={key:d['shape'] for key,d in donors.items()},sedimentByGroup=split)
    # Store only source values used by completed transects. Other exits are censored.
    observations=dict(paths=full+direct,cells={str(i):[str(typ[i]),*data[i].tolist()] for i in unique})
    return survey,donors,observations


if __name__=='__main__':
    target=Path(sys.argv[2])
    target.mkdir(exist_ok=True,parents=True)
    for name,value in zip(['survey','templates','transects'],compile_data(Path(sys.argv[1]))):
        (target/(name+'.json')).write_text(json.dumps(value,allow_nan=False,ensure_ascii=False,
                                                      indent=1 if name=='survey' else None)+'\n')
