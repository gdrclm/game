"""Check the chain of pinned evidence and holdouts. No simulation or network."""
from copy import deepcopy
from profile_data import catalog,FILE,RESERVED,YEARS,FRESH,URL
from profile_holdout import accepted,pinned,EXT,sha,read,E
from profile_exchange import analytical,LOW
from profile_surface import coefficient
from profile_ratio import controls
import numpy as np


def audit(rows,score,part,years):
    view=[x for x in rows if x['part']==part]
    if [(x['year'],x['quarter']) for x in view]!=[(y,q) for y in years for q in range(4)]:
        raise ValueError('incomplete profiles')
    if not all(r['count']==r['valid']+r['negative']+r['outside']
               and 0<=r['excessWhole']<=r['outside'] and min(r['valid'],r['negative'])>=0 for r in view):
        raise ValueError('lost observations')
    n=score['all']['n']
    if sum(r['valid'] for r in view)!=n:
        raise ValueError('mismatched evaluation')
    for split in (('land','coast','sea'),('warm','cold'),[k for k in score if k.startswith('level')]):
        if sum(score[k]['n'] for k in split if score[k] is not None)!=n:
            raise ValueError('bad grouping')


def check():
    controls()
    coef=accepted()
    fixed=pinned()
    ext=read(EXT)
    assert fixed['checks']==analytical()
    for fp,years in ((FILE,YEARS),(RESERVED,(FRESH,))):
        x=read(fp)
        assert set(catalog(years))==set(x['files']) and x['url']==URL and x['years']==list(years)
    origin=sha(FILE.read_bytes())
    obs=read(E/'profile-measure.json')
    ratio=read(E/'profile-ratio.json')
    assert obs['sources']==ratio['reference']==origin
    assert all(o['1000']['all']['lower']>o['1000']['all']['upper'] for o in obs['groups'].values())
    for arm,k in [('exchange','continuous'),('surface','measured'),('ratio','measured')]:
        data=read(E/f'profile-{arm}.json')
        assert data.get('source',data.get('reference'))==origin and data['low']==LOW
        for part in ('sector','held'):
            land=data['scores'][part]['land']
            assert land[k]['rmse']>land['equal']['rmse']
    for part in ('development','sector','held'):
        audit(ratio['inputs'],fixed['scores'][part],part,YEARS[:-1] if part!='held' else YEARS[-1:])
    def fresh(rows,score):
        audit(rows,score,'held',[FRESH])
    fresh(ext['cases'],ext['scores'])
    n=0
    for s in (-1.,1.001,np.nan,np.inf):
        try:
            coefficient(np.array([s]),coef)
        except ValueError:
            n+=1
    for key in ('valid','quarter','outside','excessWhole'):
        rows=deepcopy(ext['cases'])
        rows[0][key]=rows[0]['count']+1
        try:
            fresh(rows,ext['scores'])
        except ValueError:
            n+=1
    assert n==8
    print('profiles',len(catalog(YEARS)),len(catalog((FRESH,))),fixed['checks'],'fresh',ext['scores']['all']['n'],'negative',n)


if __name__=='__main__':
    check()
