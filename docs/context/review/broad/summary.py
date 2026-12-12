"""Summarize the committed source ledger without generator or temporary arrays."""
import json
from pathlib import Path
from statistics import median

data=json.loads(Path(__file__).with_name('sources.json').read_text())
rows=data['worlds']
print('Bound',data['bound'])
for name in rows[0]['scales']:
    profiles=[r['scales'][name] for r in rows]
    print(name, *(f'{median(v[k] for v in profiles):.8f}' for k in
        ('sd','rms16','rms32','rms64','fraction16','fraction32','fraction64')))
for key in rows[0]['zones']:
    zones=[r['zones'][key] for r in rows if r['zones'][key]['cells']]
    print(key,len(zones),[sum(v[k] for v in zones) for k in
        ['cells','continental','abovePre','abovePost','quietAtFullDatum']],
        'max',max(z['maxPre'] for z in zones),
        'RMS', {k:median(z['rms'][k] for z in zones) for k in zones[0]['rms']})
for field in ('M','Y'):
    for scale in ('16','32','64'):
        gains=[r['attribution'][field][scale] for r in rows]
        print(field,scale,{k:round(median(v[k] for v in gains),6) for k in gains[0]})
for r in rows:
    st=r['states']
    print(r['seed'],'plates',len(r['primary']['plates']),'quiet',st['110']['headroom'],
        st['110']['post'],'Y pre',st['111']['pre'],'after',st['111']['post'],
        'qOff',r['scales']['qOn']['mean'],'far',r['zones']['beyond16']['maxPre'])
for mode in ('default','mainland','transmission'):
    worlds=[r['archivedFinal'][mode] for r in rows]
    bodies=[b for w in worlds for b in w['shape']['bodies']]
    print(mode,'old final',sum(w['strict'] for w in worlds),sum(w['eligible'] for w in worlds),
        len(bodies),sum(b['border'] for b in bodies),median(b['elongation'] for b in bodies),
        median(b['compactness'] for b in bodies),sum(w['admission']['supportedBodyCount'] for w in worlds),
        sum(bool(w['admission']['mountains']) for w in worlds),sum(bool(w['admission']['passages']) for w in worlds),
        sum(w['admission']['connected']>=30 for w in worlds))
    paired=[r['paired'][mode] for r in rows]
    print('outside, dry before/after, quiet at full datum',*(sum(p[k] for p in paired) for k in
        ('outside','outsideDry','outsideDryAfter','quietDryAtFullLevel')),
        'Y64',median(p['spectrum']['rms64'] for p in paired),
        'M64',median(p['mass']['rms64'] for p in paired))
    print('max distance beyond edge',max(p['maxDistanceDryOutside'] for p in paired))
    print('sea routes, measured paths',*(sum(w['routes'][k] for w in worlds) for k in ['seaRoutes','exact']))
