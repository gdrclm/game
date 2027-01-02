"""T0 topology, precision, address and local-clock controls independent of admission."""
from root_grid import Grid,across,W,H,N
from root_detail import mark,page_set,overlapping
from base64 import b64encode
import numpy as np


def reject(f,*args):
    try:
        f(*args)
    except ValueError:
        return
    raise AssertionError('mistakenly admitted invalid input')


def check():
    z=np.full(N,.125)
    z[1]=-.5
    fine=np.array([0,1,255,256*127,32767,5000])
    children=np.broadcast_to(z[fine,None,None],(len(fine),8,8)).copy()
    g=Grid(z,fine,children,6371.)
    assert (g.token(0,0),g.token(16,0),g.token(23,7))==(0,-3,-3)
    assert g.faces(-3)['west']==list(range(71,128,8))
    assert g.faces(7)['east']==[64]
    # At (0,0) both faces meet the same token, but the next cells have distinct partners.
    a=g.faces(0)
    assert a['west']==a['north']==[255*64+7]
    assert g.faces(1)['north']==[255*64+6]
    assert len(set(g.faces(8)['north']+g.faces(8)['west']))==2
    for side,x,y in [('north',87,0),('south',401,H-1)]:
        u,v=across(x,y,side)
        assert v==y and u==W-1-x and across(u,v,side)==(x,y)
    g.connect([[7,64,5,0]],[['path',[6,7,64,65]]])
    assert [r for r in g.record(7)['links'] if r['token']==64][0]['coastalProfile']==0
    assert g.lines[7]==[('path',1)]
    invalid=[(g.token,-1,0),(g.token,0,H),(g.token,True,0),(g.decode,-1),(g.decode,128),
        (g.decode,0.),(g.decode,64*N),(g.decode,-N-1),(across,0,0,'northeast'),
        (g.connect,[[64,7,3,1]],[]),(g.connect,[[6,64,3,1]],[]),
        (g.connect,[],[['skip',[1,10]]]),(g.connect,[],[['mirror',[0,255*64]]]),
        (g.connect,[],[['loop',[1,2,1]]]),(g.connect,[],[['wrong bank',[15,72]]])]
    for args in invalid:
        reject(*args)
    bad=children.copy()
    bad[0,0,1]=-.1
    reject(Grid,z,fine,bad,6371.)
    bad[0,0,1]=.9
    reject(Grid,z,fine,bad,6371.)
    ticks=page_set([b64encode(bytes([128,1]))],9)[0]
    assert not mark(ticks,0) and mark(ticks,7) and mark(ticks,8)
    reject(page_set,[b64encode(bytes([128,2]))],9)
    # Partition both clocks, including exact contacts and mismatched sampling rates.
    years=(4,1440,2636,2880,3904)
    for ticks in years:
        slots=[0]*1440
        for step in range(ticks):
            rows=overlapping(step,ticks)
            assert all(0<=j<1440 and n>0 for j,n in rows) and sum(n for _,n in rows)==1440
            for j,n in rows:
                slots[j]+=n
        assert slots==[ticks]*1440
    reject(overlapping,-1,2636)
    reject(overlapping,2636,2636)
    return dict(rejections=len(invalid)+5,folds=2,profileZero=True,years=years)


if __name__=='__main__':
    print(check())
