"""Conditional event owner for a fresh root. Only sampled annual observations drive actual interruptions."""
import numpy as np
from root_material import DATA
from environment_join import put
from wind_sphere import content, fingerprint
import wind_material as material
import wind_sphere as sphere
import wind_pulse as pulse
import wind_addresses as addresses
import wind_rate_worlds as rates
import wind_lines
import navigation_support
import storm_evidence

FIELDS=('conditional',)


def sample(s,m,ctx,t):
    n=len(s.p.xyz)
    assert ctx.shape==(n,4,9,len(sphere.FEATURE_NAMES))
    x=ctx.reshape(-1,len(sphere.FEATURE_NAMES))
    label,_=material.decode_material(t,x)
    low,high=t['bands'][label].transpose(1,0,2)
    outside=((x<low)|(x>high)).any(1).reshape(n,-1)
    del low,high,label
    seed=m['streams']['macroGeographySeed']
    eta=sphere.spatial(seed,3,s.p.xyz,native=True)
    speed=sphere.series(t,ctx,eta,'conditional')
    sky=dict(version=sphere.VERSION,**s.meta,law=content(t),context=content(dict(ctx=ctx)),
        innovations=content(dict(eta=eta)),stream=seed,W=fingerprint(m['W']),streams=fingerprint(m['streams']))
    del eta
    a=sphere.pack(speed,outside)
    path=s.base/f'{s.s}-conditional-series.npz'
    material.save(str(path),**a)
    assert content(a)==content(material.unpack(path))
    sky['arms']=dict(conditional=dict(series=content(dict(bins=speed)),signature=content(a)))
    # Same crossing algorithm. Decode only a chunk of subthreshold values at a time.
    rows=np.concatenate([pulse.measures((speed[i:i+768]+.5)*.1) for i in range(0,n,768)])
    fields=dict(conditional=rows,land=~s.t.liquid,outside=outside)
    return sky,fields,a


def regions(out,s,sky,site,fields,a):
    ref={k:sky[k] for k in ('i','seed','mode','origin','coordinates','law','context','clock',
        'stream','innovations','W','streams')}
    ref.update(signatures={'conditional':sky['arms']['conditional']['series']},fields=content(fields))
    frame=dict(version=pulse.VERSION,year=pulse.YEAR,width=pulse.WIDTH,limits=list(pulse.LEVELS),
               axes=pulse.INDEX,columns=pulse.COLUMNS)
    addresses.verify(ref,site,frame,sky)
    base,meta,p,mesh,annual,_=addresses.measure(out,site,sky,ref,fields,FIELDS)
    assert np.array_equal(annual,s.storm) and set(mesh)==set(s.coord)
    assert all(np.array_equal(v,s.coord[k]) for k,v in mesh.items())
    extra=addresses.confidence(p,a)
    data={name:addresses.groups(meta,p,mesh,annual,extra,name,FIELDS)[0] for name in addresses.SETS}
    sha=put(base/f'{s.s}-wind-regions.json',dict(**meta,regions=data))
    return dict(**frame,**ref),dict(**meta,sha=sha),extra


def forecast(s,meta,fields,table,ctx,extra):
    # The expectation only supplies the rate/support evidence, never actual weather.
    n=len(s.p.xyz)
    assert pulse.LEVELS[1]==24.5
    expected,other,outside=rates.parts(table,ctx.reshape(n,rates.ANNUAL,-1),pulse.LEVELS[1])
    assert np.array_equal(outside,fields['outside'])
    assert (expected['hours'][extra[:,1,0]>0]>0).all()
    assert (expected['supportedStarts'][extra[:,1,2]>0]>0).all()
    assert np.all(expected['starts']<=other['starts']+1.e-12)
    return storm_evidence.project(s.base,meta,fields,s.coord['climate'],
                                {'1_'+k:v for k,v in expected.items()})


def run(job):
    s=job.s
    call=job.steps.call
    t=material.get(DATA)
    _,m,ctx=call('wind-source',sphere.measured,job.out,s.p,s)
    sky,fields,a=call('wind-sphere',sample,s,m,ctx,t)
    job.record('wind-sphere',sky)
    ref,meta,extra=call('wind-addresses',regions,job.out,s,sky,s.generated['site-resource'],fields,a)
    job.record('wind-series-owner',ref)
    job.record('wind-addresses',meta)
    job.stage('storm-source',forecast,s,meta,fields,t,ctx,extra)
    del ctx,fields,a,t,extra
    reach=call('wind-intersections',wind_lines.measured_source,job.out,s.meta['i'],sky,
               s.generated['route-cells'],s.source[1],meta['law'])
    base,tag,n,_,_,lines,full=reach
    receipt=job.stage('wind-lines',wind_lines.write,*reach)
    job.stage('navigation-support',navigation_support.write,base,tag,n,lines,full,receipt['sha'])
