"""Independent bounded tests of the existing mainland rule, including exact threshold equality."""
import json
import numpy as np
from run_candidate import Planet
from root_geography import connected,limits,LIMIT,N


def test():
    # Keep one 820-cell component well inside one chart. One connected half, split half, equality of q.
    p=Planet()
    body=np.arange(N).reshape(128,256)[30:50,50:91]
    assert body.size==820 and LIMIT==819
    z=np.full(N,-1.)
    z[body]=1.
    q=np.full(N,.5)
    def row():
        values,_,_=connected(p,z,q)
        assert len(values)==1
        return values[0]
    equal=row()
    assert equal['continentalCells']==equal['largestContinentalPatchCells']==0
    q[body[:10]]=np.nextafter(.5,1.)
    half=row()
    assert 2*half['largestContinentalPatchCells']==half['landCells']
    q[body[5:10]]=.5
    q[body[15:]]=1.
    split=row()
    assert split['continentalCells']==half['continentalCells'] and split['largestContinentalPatchCells']==205
    q[body[15:]]=.5
    q[body[5:10]]=np.nextafter(.5,1.)
    assert row()==half
    # Synthetic branch controls for early stopping. A missing measurement must not be a physical zero.
    sample=dict(continents=[half,half],mountains=['observed'],supportedBodyCount=2)
    assert not limits(sample)
    weak=limits(sample|dict(continents=[split,half],supportedBodyCount=1))
    assert [(k['code'],k['actual'],k['required']) for k in weak]==[('connected_continental_support',1,2)]
    absent=limits(sample|dict(continents=[],mountains=[],supportedBodyCount=0))
    assert [k['code'] for k in absent]==['continent_count','mountain_system']
    q[0]=np.nan
    try:
        row()
    except ValueError:
        pass
    else:
        raise AssertionError('missing q')
    return dict(limit=LIMIT,equality=equal,half=half,split=split,weak=weak,absent=absent,restored=True,missingRejected=True)


if __name__=='__main__':
    print(json.dumps(test(),indent=1))
