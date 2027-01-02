"""One surface and its exact atmospheric clock through water, contacts and measured wind."""
import sys
import time
from root_material import DATA
from root_source import seed32,Planet
from run_air import run as evolve
from air_verify import content,read,fingerprint,unpack
from physical_session import checked
from marine_column import VERSION,policy
from physical_access import rebuild as access
from environment_join import rebuild
from environment_scope import run as intersections
from environment_shores import scan as landings
from coast_clock import scan as front
from coast_outlets import scan as outlets
from coast_physics import scan as banks
from bearing_source import remap
from marine_effect import witness
from marine_seal import payloads
from weather_source import weights,make,footprint
from simulation import inputs,emit

MODE='coupled-2-16-1-ticks'


def observe(p,out,proof):
    """No prior world receipt. A clock must match the regenerated physical source."""
    s=seed32(proof['seed'])
    m,x,obs,_,tick,atm,ledger=checked(p,out,s,version=VERSION,mode=MODE)
    if not (proof['origin']==m['origin'] and len(m['streams'])==14 and m['streams']==inputs(s)['streams']
            and m['W']==inputs(s)['W'] and m['forcing']['exchange']==policy('coupled')):
        raise ValueError('climate belongs to another source')
    assert m['saturationTransfer']['attempts']==m['transport']['ascents']
    assert m['saturationTransfer']['peakFraction']<=m['flow']['faceBound']+1e-12
    stocks=m['seasons'][-1]['stocks']
    assert len(stocks)==9 and min(stocks.values())>=0.
    return dict(seed=s,origin=fingerprint(m),surface=m['origin'],ledger=fingerprint(ledger),
        version=m['version'],mode=MODE,steps=m['steps'],source=content(atm),years=m['years'],
        total=max(d['worst'] for d in m['seasons']),
        phases=max(abs(v) for d in m['seasons'] for v in d['balances'].values()),
        carrier=max(m['transport']['balance']),clock=content(tick),flux=m['flow']['flux'],
        carrierKey=m['flow']['carrier'],parts=m['columnFields'],endStocks=stocks,
        activity=m['activityClock'],audit=m['saturationTransfer'],faceBound=m['flow']['faceBound'])


class Steps:
    def __init__(self):
        self.elapsed={}

    def call(self,key,fn,*args,**kwargs):
        if key in self.elapsed:
            raise ValueError('duplicated stage '+key)
        t=time.monotonic()
        value=fn(*args,**kwargs)
        self.elapsed[key]=time.monotonic()-t
        print(key,round(self.elapsed[key],3),file=sys.stderr,flush=True)
        return value


def measure(p,out,rock,steps):
    s=seed32(rock['seed'])
    call=steps.call
    frame=call('clock',observe,p,out,rock)
    base=out/MODE/'bound'
    base.mkdir(exist_ok=True)
    if (base/f'{s}-environment.json').exists():
        raise FileExistsError('refusing to overwrite an existing scope')
    table=dict(seed=s,origin=frame['origin'],mode=MODE)
    def collect(name,fn,*a,**kw):
        item=call(name,fn,*a,**kw)
        assert item['seed']==s and item['origin']==frame['origin']
        payloads(base,s,name,item)
        table[name]=item
        return item
    a=collect('access',access,p,out,frame)
    e=collect('environment',rebuild,p,out,frame,a,ground_proof=rock)
    collect('scope',intersections,p,out,frame,a,e)
    land=collect('shores',landings,p,out,frame,e)
    face=collect('front',lambda *t:front(*t)[0],out,p,land,e)
    mouth=collect('mouth',outlets,out,p,frame,e,land)
    bank=collect('physics',banks,out,p,frame,e,land,face,mouth)
    bearing=call('bearing',remap,out,p,frame,e,land,bank)
    table['bearing']=bearing
    fit=weights(DATA)
    wind=call('windLoad',witness,out,p,fit[0],fit[1],frame)['info']
    frame['weather']=wind
    observation=call('weather',make,out,p,s,((frame,e,land,bank),bearing,wind),fit,footprint(p),{})
    return dict(atmosphere=frame,environment=table,weather=observation)


def run(p,out,rock,steps):
    s=seed32(rock['seed'])
    steps.call('air',evolve,p,out,s,profile=True,ticks=True,arm='coupled',paired=True)
    return measure(p,out,rock,steps)
