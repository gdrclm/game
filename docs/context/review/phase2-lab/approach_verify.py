"""Join actual marine traces to all shore contacts without treating a potential as passage."""
from pathlib import Path
import json
import sys
import numpy as np
from roots import ALL,fingerprint,read
from ledger5 import content
from proof4 import unpack
from approach import KEYS
from links5 import windows
from shore_join import verify_ports

E=Path(__file__).parent/'evidence'


def row(file,s):
    data=read(E/f'{file}.json')
    if [v['seed'] for v in data]!=list(ALL):
        raise ValueError('incomplete cohort')
    return next(v for v in data if v['seed']==s)


def inspect(q,out,s):
    from roots import CONFIRMED
    src=CONFIRMED[s]
    receipts=row('approach',s)
    h=read(out/f'{s}-access.json')
    z=unpack(out/f'{s}-access.npz')
    cards=read(out/f'{s}-contacts.json')
    ref=read(q/'network'/'cosine-1'/f'{s}-summary.json')
    time=read(q/'sailing'/'cosine-1'/f'{s}.json')
    def require(ok,label):
        if not ok:
            raise ValueError('wrong '+label)
    require(fingerprint(ref)==src['survey'] and fingerprint(time)==src['times'],'time or network')
    require(src['origin']==h['origin']==cards['origin']==receipts['origin'] and
            h['ledger']==receipts['ledger']==src['ledger'] and h['seed']==cards['seed']==s,'source')
    require(fingerprint(h)==receipts['record'] and list(KEYS)==h['labels'] and
            h['trace']==content(z) and fingerprint(cards)==row('shore',s)['records'],'clock or coast')
    require(h['steps']==4*time['n'] and h['seconds']==time['modelSeconds'],'duration')
    bank=unpack(q/'network'/'cosine-1'/f'{s}-ports.npz')
    base=cards['coastContacts']
    verify_ports(base,bank)
    grid=z['signals']
    link=z['link']
    actual=z['contacts'][link]
    parent=lambda token:np.where(token<0,-1-token,token//64)
    require(np.array_equal(actual[:,:2],parent(bank['pairs'])) and
            np.array_equal(actual[:,3],bank['area']),'contracted body')
    table={}
    groups={}
    for e,a in zip(base,h['coasts'],strict=True):
        require(a['contactTable']==e['trace'] and e['coastalNodeId']==a['coastalNodeId'] and
                e['sourceAccess']==a['access'] and e['islandGroupId']==a['rank'],'coastal identity')
        ix=e['rows']
        require(np.all(actual[ix,2]==parent(a['root'])),'anchor')
        signal=np.bitwise_or.reduce(grid[np.unique(link[ix])],axis=0)
        for k,name in enumerate(KEYS):
            profile=a[name]
            enabled=(signal&(1<<k))!=0
            stats=windows(enabled)
            require(all(profile[t]==u for t,u in stats.items() if t!='intervals')
                    and enabled.reshape(4,-1).sum(1).tolist()==profile['perSeason']
                    and profile['hours']==stats['count']*(h['seconds']/3600.),'availability')
        for k in ix:
            require(k not in table,'port ownership')
            table[k]=a
        if a['local']:
            g=groups.setdefault(a['local'],dict(members=set(),active=set(),areas=set(),used=set()))
            g['members'].add(e['area'])
            if a['localGroup']['count']:
                g['active'].add(e['area'])
            if a['otherMainland']['count']:
                g['areas'].add(e['area'])
    local=read(out/f'{s}-local.json')
    require(fingerprint(local)==row('locality',s)['result'],'local groups')
    require({k:sorted(g['members']) for k,g in groups.items()}=={r['id']:r['members'] for r in local['groups']},'partial group')
    require(len(table)==ref['shores'],'unequal port count')
    checks={}
    allLinks=set()
    for trial in ('linked','expanded'):
        net=read(q/'network'/'cosine-1'/f'{s}-{trial}.json')
        info=read(q/'sailing'/'cosine-1'/f'{s}-{trial}.json')
        require(ref[trial]['evidence']==fingerprint(net) and time[trial]['evidence']==fingerprint(info),'changed route')
        dates={a['id']:a for a in info['pairs']}
        idx={a['id']:a for a in net['input']['ports']}
        require(len(idx)==len(net['input']['ports']),'duplicate physical port')
        for port in idx.values():
            k=port['port']
            require(port['cell']==bank['pairs'][k].tolist() and port['body']==bank['area'][k]
                and port['open']==bank['wet'][:,k].tolist() and port['core']==table[k]['root']
                and port['hub']=='access_'+str(table[k]['access']),'port identity')
        result=[]
        for r in net['owner']['candidateRoutes']:
            key=r['routeId']
            seq=[idx[node] for node in r['nodePathIds'] if node in idx]
            require(key in dates and len(seq)>=2 and seq[0]['hub']==r['fromEndpointId']
                    and seq[-1]['hub']==r['toEndpointId'],'endpoint order')
            used=[k['port'] for k in seq]
            availability=grid[link[used]]
            tick=(availability&1).all(0)
            segment=(availability&2).all(0)
            axes=(availability[[0,-1]]&64).all(0)
            stamp=dates[key]
            line=np.zeros(h['steps'],bool)
            for a,b in stamp['date']['intervals']:
                line[a:b]=True
            require(line.sum()==stamp['date']['count'] and tick.sum()==stamp['portSteps'],'intervals')
            require(not (line&~tick).any(),'passage beyond open ports')
            if len(seq)==2 and seq[0]['body']!=seq[-1]['body']:
                require(not (line&~(segment&axes)).any(),'lack of simultaneous destination')
            groupsUsed=sorted({table[k]['local'] for k in used if table[k]['local']})
            for g in groupsUsed:
                groups[g]['used'].add((trial,key))
            allLinks.update(used)
            result.append(dict(route=key,ports=used,locations=[table[k]['coastalNodeId'] for k in used],
                local=groupsUsed,open=int(tick.sum()),other=int(segment.sum()),through=int(line.sum()),
                landingWithoutOther=int(np.sum(tick&~segment)),otherWithoutLine=int(np.sum(segment&~line)),
                seconds=h['seconds']))
        require(len(result)==len(dates),'pair coverage')
        checks[trial]=result
    report=dict(seed=s,origin=src['origin'],availability=receipts['record'],survey=src['survey'],times=src['times'],
            linked=checks['linked'],expanded=checks['expanded'])
    (out/f'{s}-destinations.json').write_text(json.dumps(report,separators=(',',':'),allow_nan=False))
    expanded=checks['expanded']
    return dict(seed=s,record=fingerprint(report),contacts=len(table),sampled=len(allLinks),
        groups=len(groups),localAny=sum(bool(g['active']) for g in groups.values()),
        localAll=sum(g['members']==g['active'] for g in groups.values()),
        hasMainland=sum(bool(g['areas']) for g in groups.values()),touched=sum(bool(g['used']) for g in groups.values()),
        linked=len(checks['linked']),expanded=len(expanded),
        **{k:sum(r[k] for r in expanded) for k in ('open','other','through','landingWithoutOther','otherWithoutLine')})


if __name__=='__main__':
    q,out=map(Path,sys.argv[1:3])
    cases=tuple(map(int,sys.argv[3:])) or ALL
    print(json.dumps([inspect(q,out,s) for s in cases],indent=1,allow_nan=False))
