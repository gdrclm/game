"""Compact development evidence. Hours are slot-equivalents; no time imputation."""
import json
from pathlib import Path
import sys
from marine_observations import STEP,HOUR,DIR,fingerprint,summarize


def receipt(records):
    a=records['results']
    assert list(a)==['development','primary2020','primary2021','primary2024','additional2022','additional2024']
    groups={**json.loads((DIR/'evidence'/'buoys.json').read_text()),
            **json.loads((DIR/'evidence'/'extra.json').read_text())}
    assert fingerprint(groups)==records['manifest']
    data={'digest':fingerprint(records),'stepSeconds':STEP,'levels':records['levels'],'stations':{}}
    stations=[]
    for group,v in a.items():
        listed=groups[group]
        s=v['stations']
        assert [r['station'] for r in s]==[row['station'] for row in listed if 'sha256' in row]
        stations.extend(s)
        data['stations'][group]=[dict(station=r['station'],step=r['step'],excluded=r['excluded'],
            measured=r['wind'],allInputs=r['informative'],air=r['air'],
            gale=r['events']['galeAll']['above'],storm=r['events']['stormAll']['above'],
            galeGustOnly=r['events']['galeGustOnly'],stormGustOnly=r['events']['stormGustOnly'],
            completeAirStorm=r['events']['stormAir']['completed'],peak=r['peak']) for r in s]
    for name,step in [('tenMinute',STEP),('hourly',HOUR)]:
        rows=[r['events'] for r in stations if r['step']==step]
        data[name]={k:summarize([r[k] for r in rows],step) if isinstance(v,dict) else sum(r[k] for r in rows)
                    for k,v in rows[0].items()}
        data[name]['stations']=len(rows)
    print(json.dumps(data,indent=1,allow_nan=False))


if __name__=='__main__':
    receipt(json.loads(Path(sys.argv[1]).read_text()))
