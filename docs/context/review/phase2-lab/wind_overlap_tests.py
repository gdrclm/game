"""Independent time unit expansion, censoring, repeated addresses and bad binding."""
import numpy as np
import sys,json
from wind_sphere import pack,events,read,E,content
from wind_lines import measured,aggregate,YEAR,WIDTH,LEVELS,VERSION,SLOTS
from wind_clock import align


def check():
    rng=np.random.default_rng(20261230)
    sizes=(1,3,179,359,360,361,659,671,698,758)
    samples=0
    for n in sizes:
        mask=rng.random((4*n,4))<.7
        through=mask.all(1)
        here=aggregate(mask,n)
        actual=aggregate(through[:,None],n)[0]
        np.testing.assert_array_equal(here,align(mask,n))
        expanded=np.repeat(through,SLOTS).reshape(YEAR,n).sum(1)
        np.testing.assert_array_equal(actual,expanded)
        for k in range(4):
            t=np.repeat(mask[:,k],SLOTS).reshape(YEAR,n).sum(1)
            np.testing.assert_array_equal(here[k],t)
        samples+=len(expanded)*n
    # In a six-hour interval two legs are each usable but never at the same time.
    n=2*SLOTS
    mask=np.ones((4*n,2),bool)
    mask[0,0]=False
    mask[1,1]=False
    a=aggregate(mask,n)
    full=aggregate(mask.all(1)[:,None],n)[0]
    assert full[0]==0 and a[:,0].min()==SLOTS
    speed=np.zeros((2,YEAR),np.uint16)
    speed[0,0]=172
    speed[1,5]=245
    outside=np.zeros((2,YEAR//WIDTH),bool)
    outside[1,0]=True
    packet=pack(speed,outside)
    test={'outside':outside,'bins':events(packet)}
    idx=np.arange(2)
    mass=np.array([1.,3.])
    m=lambda level=LEVELS[0]:measured(test,idx,mass,a,full,n,level)
    baseline=m()
    for k,v in dict(slots=2,exposedHours=6,weightedHours=4.5,allHours=6,
                    outsideHours=4.5,singleHours=5.25,peak=24.55).items():
        np.testing.assert_allclose(baseline[k],v)
    assert m(LEVELS[1])['slots']==1
    assert measured(test,idx[::-1],mass[::-1],a[::-1],full,n,17.2)==baseline
    v=pack(np.zeros_like(speed),outside)
    assert not (events(v)>=0).any()
    assert measured(dict(bins=events(v),outside=outside),idx,mass,a,full,n,17.2)['peak'] is None
    negative=[]
    for key,fn in {
            'nonboolean':lambda:aggregate(mask.astype(int),n),
            'short year':lambda:aggregate(mask[:-1],n),
            'duplicate observation':lambda:events({**packet,'indices':np.zeros(2,np.int32)}),
            'unaddressed event':lambda:events({**packet,'indices':np.array([0,YEAR*2],np.int32)}),
            'inconsistent maximum':lambda:events({**packet,'blockPeaks':np.zeros_like(packet['blockPeaks'])}),
            'wrong threshold':lambda:events({**packet,'values':np.array([171,245],np.uint16)}),
            'double counted address':lambda:measured(test,np.zeros_like(idx),mass,a,full,n,17.2),
            'invented length':lambda:measured(test,idx,-mass,a,full,n,17.2),
            'inactive lane':lambda:measured(test,idx,mass,a,full*0,n,17.2),
            'unconfirmed passage':lambda:measured(test,idx,mass,a,a.min(0)+1,n,17.2)}.items():
        try:
            fn()
        except (ValueError,AssertionError):
            negative.append(key)
        else:
            raise AssertionError(key)
    assert m()==baseline
    return dict(version=VERSION,sizes=sizes,unitChecks=samples,rejected=negative,
        example=baseline,source=content(packet))


if __name__=='__main__':
    print(json.dumps(check(),indent=1,allow_nan=False))
