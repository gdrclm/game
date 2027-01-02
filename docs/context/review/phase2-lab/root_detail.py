"""Authenticated, read-only regional and local lookup on a generated or replayed sphere."""
from base64 import b64decode
from collections import defaultdict
from copy import deepcopy
from functools import cached_property
from hashlib import sha256
from pathlib import Path
from io import BytesIO
import argparse
import gzip
import json
import numpy as np
from root_grid import Grid,within,W,H,S,N

REV='lab-sphere-locations-1'
MODE='coupled-2-16-1-ticks'
LABELS=['coldSignal','heatSignal','humiditySignal','drynessSignal','climateExposureSignal',
        'seasonalityStrength','annualSwingStrength','environmentalCycleClarity']
CLOCK=('warm','flood','ocean','lake','flow','renewed')
TERRAIN='z bed q owners uplift igneous abrasion parent roots major share down basins'.split()
MESH=('climate','rock','drainage','sea','body')
TRUTH='paths-phase2-sphere-lab-1'
MEASURE='lab-sphere-gameplay-projection-1'


def verify(raw,pin):
    if not pin or sha256(raw).hexdigest()!=pin:
        raise ValueError('address source does not match the independent pin')
    return raw


def compressed(path,seal):
    with gzip.open(path,'rb') as f:
        data=f.read(seal['bytes']+1)
    if len(data)!=seal['bytes']:
        raise ValueError('inexact replay length')
    return verify(data,seal['sha256'])


def page_set(pages,ticks):
    width=(ticks+7)//8
    block=[b64decode(row,validate=True) for row in pages]
    if any(len(row)!=width or (ticks%8 and row[-1]>>(ticks%8)) for row in block):
        raise ValueError('wrong timeline')
    return block


def mark(raw,tick):
    return bool((raw[tick//8]>>(tick%8))&1)


def overlapping(step,ticks):
    """Integer overlap lengths, in 1/1440 of a surface step. No rounding at boundaries."""
    if type(ticks)!=int or ticks<=0:
        raise ValueError('invalid year length')
    within(step,ticks)
    low,high=step*1440,(step+1)*1440
    return [(slot,min(high,(slot+1)*ticks)-max(low,slot*ticks))
            for slot in range(low//ticks,(high-1)//ticks+1)]


def site_units():
    """Interpret existing third-year observations on one parent footprint."""
    steps='steps per quarter'
    flux='kg/m2 per quarter'
    return {
        'dry':[steps,'exposed land'],
        'anyLocal':[steps,'bank or flowing'],
        'locallyBacked':[steps,'bank or renewed'],
        'bank':[steps,'dry with an adjacent warm lake'],
        'renewed':[steps,'flowing above the no-resupply bound for this quarter'],
        'paths':[steps,'path over exposed land to flow or a warm lake'],
        'newPaths':[steps,'path over exposed land to renewed flow'],
        'flowing':[steps,'positive outflow on exposed land at or above freezing'],
        'pathKmTicks':['km steps','distance numerator for paths, undefined mean at zero paths'],
        'newKmTicks':['km steps','distance numerator for newPaths, undefined mean at zero newPaths'],
        'flooded':['indicator per quarter','any lake inundation'],
        'opportunity':[flux,'air deficit for exchange'],
        'exchanged':[flux,'film and lake evaporation combined'],
        'film':[flux,'film evaporation'],
        'lake':[flux,'lake evaporation'],
        'rain':[flux,'liquid precipitation'],
        'snowfall':[flux,'solid precipitation'],
        'thaw':[flux,'melt from snow storage'],
        'sublimated':[flux,'snow sublimation'],
        'snowEnd':['kg/m2 at quarter end','remaining snow inventory'],
        'channel':[flux,'outflow while flowing, repeated along a path'],
        'refill':[flux,'lower bound on the renewed part of channel'],
        'exit':[flux,'terminal discharge leaving this land body'],
        'exitWarm':[flux,'channel at the terminal edge'],
        'exitRenewed':[flux,'refill at the terminal edge'],
        'dryGap':['steps','longest exposed gap in locallyBacked within year 3'],
        'localRun':['steps','longest locallyBacked run within year 3'],
        'onsets':['runs','locallyBacked runs including one active at the first observation']
    }


def labels():
    # Keep the canonical units of the producing model, including diagnostics.
    import run_candidate
    from local5 import FIELDS
    from ledger5 import NAMES
    from handoff4 import units
    from pin import KM
    if (FIELDS!=LABELS or NAMES!=CLOCK or MODE!=run_candidate.MODE or TRUTH!=run_candidate.VERSION):
        raise ValueError('interpretation has changed')
    columns=units()
    columns['temperature']=['K','step mean']
    return KM,columns


class Detail:
    def __init__(self,out,pin):
        # The digest comes from a completed private run or strict replay. Never read a sibling as authority.
        self.out=Path(out)
        self.pin=pin
        p=self.places=json.loads(verify((self.out/'places.json').read_bytes(),pin))
        root=p['root']
        self.seed=within(root['seed'],2**32)
        if (p['version']!=REV or root['algorithm']!=TRUTH or p['view']['version']!=MEASURE
            or p['frames']!=dict(width=256,height=128,span=8)
            or p['view']['root']!=dict(seed=self.seed,algorithm=TRUTH,physical=root['physical'],packet=p['profiles']['packet'])
            or p['projection']['geometry']!=p['profiles']['packet'] or p['profiles']['seed']!=self.seed):
            raise ValueError('incompatible placement')
        self.prefix=f"{TRUTH}/{self.seed}/{root['sha256']}"
        self.n=p['projection']['steps']
        self.area=p['projection']['areaM2']
        self.dt=p['projection']['stepSeconds']
        if not (type(self.n)==int and self.n>0 and self.area>0 and abs(self.dt*self.n-90*86400)<1.e-6):
            raise ValueError('wrong observation units')
        self.rock=self.arrays('terrain',TERRAIN+['fineIds','fineZ'],bound=False)
        self.mesh=self.arrays('grid',MESH)
        if not np.array_equal(self.rock['z']>0,self.mesh['body']>=0):
            raise ValueError('land and sea do not coincide')
        lanes=self.read('cells')
        if lanes['seed']!=self.seed or lanes['ticks']!=4*self.n:
            raise ValueError('wrong calendar')
        self.conditions=page_set(lanes['pages'],4*self.n)
        self.codes=lanes['codes']
        self.grid=Grid(self.rock['z'],self.rock['fineIds'],self.rock['fineZ'],lanes['unitsKm'])
        self.grid.connect(lanes['landings'],p['lanes'])
        self.pointers={}
        self.by_cell=[[] for _ in range(N)]
        for name,j,a,b,cells in p['locations']:
            if name in self.pointers or not cells:
                raise ValueError('duplicate or empty profile')
            self.pointers[name]=(j,a,b)
            for cell in cells:
                self.by_cell[within(cell,N)].append(name)
        if p['profiles']['total']!=len(self.pointers):
            raise ValueError('incomplete profiles')
        for k,r in enumerate(self.by_cell):
            for name,pre in zip(MESH[:4],('climateBands:band_','reliefRegions:relief_',
                                                   'riverBasins:drain_','seaRegions:sea_'),strict=True):
                tag=self.mesh[name][k]
                if tag>=0 and pre+str(tag) not in r:
                    raise ValueError('unbound physical record')

    def raw(self,name,suffix,bound=True):
        key=MODE+('/bound/' if bound else '/')+str(self.seed)+'-'+name+suffix
        return verify((self.out/key).read_bytes(),self.places['files'][key])

    def read(self,name):
        return json.loads(self.raw(name,'.json'))

    def arrays(self,name,columns=None,bound=True):
        with np.load(BytesIO(self.raw(name,'.npz',bound)),allow_pickle=False) as data:
            f={k:data[k] for k in columns or data.files}
        for v in f.values():
            if not np.isfinite(v).all():
                raise ValueError('nonfinite observation')
            v.setflags(write=False)
        return f

    @cached_property
    def view(self):
        stamp=self.places['view']
        v=json.loads(compressed(self.out/'view.json.gz',stamp))
        if (v['root']!=stamp['root'] or v['projectionId']!=stamp['id']
              or v['footprints']!=self.places['profiles'] or sorted(self.pointers)!=v['recordBindingProfileIds']):
            raise ValueError('unverified view')
        return v

    @cached_property
    def world(self):
        w=json.loads(compressed(self.out/'world.json.gz',self.places['root']))
        if (w['algorithm']!=TRUTH or w['seed']!=self.seed or w['profiles']!=self.places['profiles']
             or w['physical']['files']!=self.places['files'] or w['phase2']['validationReport']['finalStatus']!='pass'):
            raise ValueError('incompatible world or changed owner')
        return w

    def records(self,name):
        j,a,b=self.pointers[name]
        kind,tag=name.split(':',1)
        w=self.world
        row=w['phase1'][kind][j]
        pressure=w['phase2']['pressureFieldPackage']['regionalProfiles'][a]
        rhythm=w['phase2']['environmentalRhythmPackage']['regionalProfiles'][b]
        if (row[self.places['keys'][kind]]!=tag or pressure['profileId']!=name or rhythm['profileId']!=name):
            raise ValueError('wrong profile pointer')
        return deepcopy(dict(physical=row,pressure=pressure,rhythm=rhythm))

    @cached_property
    def by_profile(self):
        channels=defaultdict(dict)
        for k,row in self.view['channels'].items():
            for name,value in row['values']:
                if name not in self.pointers or k in channels[name]:
                    raise ValueError('ambiguous channel')
                channels[name][k]=value
        return channels

    @cached_property
    def history(self):
        return self.arrays('observations',bound=False)

    @cached_property
    def season(self):
        return self.arrays('timing',bound=False)

    @cached_property
    def climate(self):
        f=self.arrays('local',['band','value','rainPulseKgM2','meltPulseKgM2','precipPulseKgM2'])
        if not np.array_equal(f['band'],self.mesh['climate']) or f['value'].shape!=(N,len(LABELS)):
            raise ValueError('unresolved climate footprint')
        return f

    @cached_property
    def water(self):
        site=self.read('site')
        h=self.read('horizon')
        if not (site['cells']==h['cells']==np.flatnonzero(self.rock['z']>0).tolist()
                and site['steps']==self.n and site['areaM2']==self.area and site['dt']==self.dt):
            raise ValueError('misaligned water support')
        if set(site['data'])!=set(site_units()):
            raise ValueError('unbound site observation')
        loc={k:j for j,k in enumerate(site['cells'])}
        return site,h,loc,page_set(site['masks']['pages'],4*self.n)

    @cached_property
    def clock(self):
        tick=self.arrays('chronology',['tick'],False)['tick']
        if tick.shape!=(4*self.n,6,N//8) or tick.dtype!=np.uint8:
            raise ValueError('unaligned time base')
        return tick

    @cached_property
    def forecast(self):
        return self.arrays('conditional-series')

    def wind(self,k,slot):
        within(k,N)
        within(slot,1440)
        f=self.forecast
        target=k*1440+slot
        pos=np.searchsorted(f['indices'],target)
        found=pos<len(f['indices']) and f['indices'][pos]==target
        speed=(int(f['values'][pos])+.5)*.1 if found else None
        return dict(slot=slot,hours=6,aboveOrAt17_2=bool(found),speedMS=speed,
            peakMS=(int(f['blockPeaks'][k,slot//40])+.5)*.1,
            outsideEnvelope=bool(f['outside'][k,slot//40]))

    @cached_property
    def lane_evidence(self):
        # Sparse replay by address. Keep a hit even if no part of its line can
        # substantiate an in-envelope *absence* for that time.
        f=self.forecast
        idx,bins,off=f['indices'],f['values'],f['outside']
        if (idx.ndim!=1 or bins.shape!=idx.shape or idx.dtype.kind!='i'
            or bins.dtype!=np.uint16 or (bins<172).any() or (idx[1:]<=idx[:-1]).any()
            or (len(idx) and (idx[0]<0 or idx[-1]>=N*1440))
            or off.dtype!=bool or off.shape!=(N,36)):
            raise ValueError('malformed wind series')
        by_route={}
        by_band=defaultdict(set)
        for rid,path in self.places['lanes']:
            tag='macroRoutes:'+rid
            cells={self.grid.decode(t)[0] for t in path}
            for k in cells:
                by_band['climateBands:band_'+str(self.mesh['climate'][k])].add(tag)
            sea=[k for k in cells if self.mesh['sea'][k]>=0]
            line=self.by_profile[tag]['laneWindows']
            outside=off[sea].any(0)
            if (not sea or tag in by_route or line['year']!=self.n*1440
                or not np.array_equal(outside,np.array(line['envelope']['outsideKm'])>0)):
                raise ValueError('wrong lane time or weather support')
            hits=np.zeros((2,1440),np.uint8)
            for k in sea:
                a,b=np.searchsorted(idx,[k*1440,(k+1)*1440])
                slots=idx[a:b]-k*1440
                flags=np.where(off[k,slots//40],2,1).astype(np.uint8)
                hits[0,slots]|=flags
                hits[1,slots]|=flags*(bins[a:b]>=245)
            support={'outsideBlocks':np.flatnonzero(outside).tolist()}
            for name,signal in zip(('strong','storm'),hits,strict=True):
                expected=[j for a,b in line[name]['exposure']['runs'] for j in range(a//self.n,b//self.n)]
                if expected!=np.flatnonzero(signal).tolist():
                    raise ValueError('wind series and route hits disagree')
                support[name]={key:np.flatnonzero(signal==n).tolist()
                               for key,n in (('insideOnly',1),('outsideOnly',2),('both',3))}
            by_route[tag]=support
        return by_route,{k:sorted(v) for k,v in by_band.items()}

    def wind_scope(self,names):
        lanes,applies=self.lane_evidence
        # A climate address can depend on a route not crossing the displayed fragment.
        timing={k:applies.get(k,[]) for k in names if k.startswith('climateBands:')}
        refs={k for k in names if k in lanes}.union(*(v for v in timing.values()))
        return deepcopy(dict(series=self.view['channels']['laneWindows']['series'],
            use='realized model year. Local return rates and future safety are not established',
            evidence='6h slots on the marine part, before intersection with direct openings. '
                     'Inside and outside classify contributing cells. Both is one interruption. '
                     'A clear slot in an outside block of 40 does not establish an in-envelope absence.',
            predictabilityRoutes=timing,byRoute={k:lanes[k] for k in sorted(refs)}))

    def active(self,k):
        return self.conditions[self.codes[within(k,N)]]

    def state(self,k,step):
        within(k,N)
        within(step,4*self.n)
        v=self.clock[step,:,k//8]
        status=dict(zip(CLOCK,map(bool,(v>>(k%8))&1),strict=True))
        opened=mark(self.active(k),step)
        wet=self.mesh['sea'][k]>=0
        if opened!=(status['ocean'] if wet else not status['flood']):
            raise ValueError('inconsistent state of surface')
        status.update(open=opened,step=step)
        return status

    def supply(self,k,step):
        within(k,N)
        within(step,4*self.n)
        site,h,loc,pages=self.water
        if k not in loc:
            return None
        j=loc[k]
        stats={name:deepcopy(v[j]) for name,v in site['data'].items()}
        on={name:mark(pages[site['masks'][name][j]],step) for name in ('bank','renewed')}
        if any(on.values()) and not mark(self.active(k),step):
            raise ValueError('water on an unavailable land cell')
        ok=h['classified'][j]
        return dict(year=3,measured=stats,atStep=on,horizonClassified=ok,
            incomingRiseV=h['rise'][j] if ok else None,allYearLand=sum(stats['dry'])==4*self.n)

    def parent(self,k,step,slot,history):
        within(k,N)
        within(step,4*self.n)
        within(slot,1440)
        f=self.climate
        periods=overlapping(step,4*self.n)
        selected=self.wind(k,slot)
        data=dict(parent=k,areaM2=self.area,
            terrain={name:self.rock[name][k].item() for name in TERRAIN},
            mesh={name:self.mesh[name][k].item() for name in MESH},
            profileIds=list(self.by_cell[k]),season={name:v[8:,k].tolist() for name,v in self.season.items()},
            localSignals=dict(zip(LABELS,f['value'][k].tolist(),strict=True)),
            seasonalPulse={name:u[:,k].tolist() for name,u in f.items() if name.endswith('KgM2')},
            water=self.supply(k,step),state=self.state(k,step),
            realizedWind={**selected,'overlap1440':dict(periods).get(slot,0)},
            windDuringStep=[dict(**(selected if j==slot else self.wind(k,j)),overlap1440=n) for j,n in periods])
        if history:
            data['physicalHistory']={name:v[:,k].tolist() for name,v in self.history.items()}
        return data

    def place(self,t,step):
        within(step,4*self.n)
        row=self.grid.record(t)
        k=row['parent']
        row['id']=self.prefix+'/'+str(t)
        row['areaM2']=self.area*row['areaShare']
        for target in row['links']:
            if 'shoreContact' not in target:
                continue
            j=self.grid.decode(target['token'])[0]
            exposed=bytes(a&b for a,b in zip(self.active(k),self.active(j),strict=True))
            target.update(commonSteps=sum(b.bit_count() for b in exposed),bothOpen=mark(exposed,step))
        return row

    def region(self,x,y,width=1,height=1,*,step=0,slot=None,history=False,records=False):
        within(x,W)
        within(y,H)
        within(step,4*self.n)
        if slot is None:
            slot=overlapping(step,4*self.n)[0][0]
        within(slot,1440)
        if not (type(width)==type(height)==int and width>0 and height>0 and x+width<=W and y+height<=H):
            raise ValueError('rectangle outside chart, use named faces to cross a seam')
        index=[[self.grid.token(a,b) for a in range(x,x+width)] for b in range(y,y+height)]
        selected=sorted(set(t for row in index for t in row))
        cells=[self.place(t,step) for t in selected]
        owners=sorted(set(row['parent'] for row in cells))
        parents=[self.parent(k,step,slot,history) for k in owners]
        names=sorted({n for k in owners for n in self.by_cell[k]})
        channels={name:deepcopy(self.by_profile.get(name,{})) for name in names}
        # Area of the displayed subset is distinct from the support of an observation.
        unit=self.area/64
        result=dict(version=REV,pin=self.pin,root=self.prefix,projectionId=self.view['projectionId'],
                    origin=[x,y],addressGrid=index,cells=cells,parents=parents,
                    areaM2=width*height*unit,displayCellM2=unit,channels=channels,
                    windScope=self.wind_scope(names),
                    references={name:self.pointers[name] for name in names},time=dict(year=3,
                     ticksPerQuarter=self.n,stepSeconds=self.dt,step=step,slots=1440,slotHours=6,slot=slot),
                    units=dict(parentTerrain='V for z, bed, uplift, igneous, abrasion',
                     overlap1440='1440 units per water step, zero for disjoint samples',
                     speedMS='m/s, below 17.2 the precise speed is unavailable, peak covers 40 slots',
                     indices='unit interval',pathKmTicks='sum km over reached steps',
                     water='third year, measured per parent. See site for units and time support',
                     site=site_units(),siteClock='warm at or above freezing, bank and renewed on exposed land',
                     season='minK and maxK in K, warmSeconds in s',
                     support='parent values occur once. Only linePositions proves actual passage at the token',
                     channels={k:deepcopy(c['units']) for k,c in self.view['channels'].items()}))
        if history:
            km,cols=labels()
            if set(cols)!=set(self.history):
                raise ValueError('unbound seasonal fields')
            result['units'].update(history=cols,kmPerV=km,
                historyTime='12 quarters. Historical forcing thresholds are distinct from conditional wind events.')
        if records:
            result['profiles']={k:self.records(k) for k in names}
        return result


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('out',type=Path)
    parser.add_argument('--pin',required=True,help='places.sha256 from verified generation or import')
    parser.add_argument('--at',nargs=2,type=int,required=True,metavar=('X','Y'))
    parser.add_argument('--size',nargs=2,type=int,default=(1,1),metavar=('WIDTH','HEIGHT'))
    parser.add_argument('--step',type=int,default=0,help='water time, beginning at 0 in year 3')
    parser.add_argument('--slot',type=int,help='comparison slot, 0 to 1439. Default is first wind slot in the step')
    parser.add_argument('--history',action='store_true',help='include the 12 physical quarters')
    parser.add_argument('--records',action='store_true',help='resolve full canonical Phase 1 and 2 records')
    args=parser.parse_args()
    sample=Detail(args.out,args.pin).region(*args.at,*args.size,step=args.step,slot=args.slot,
        history=args.history,records=args.records)
    print(json.dumps(sample,allow_nan=False,separators=(',',':')))
