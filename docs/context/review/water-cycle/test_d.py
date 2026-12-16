import json
import numpy as np
from thermo import DAY
from cycle import Terrain,State,season
from transport import Flow
from test_c import profile


def route(dt):
    z=np.array([[2.,1.,0.,1.]])
    wet=(z<=0).astype(float)
    g=Terrain(Flow.centered(z*0,z*0,86400),wet,z,np.array([[1,2,-1,-1]]))
    st=State.initial(z*0)
    st.land[0,[0,3]]=1
    out=season(st,g,calm(z),3*DAY,dt)
    assert st.land[0,3]==1 and 0<st.liquid.sum()<1
    assert st.liquid.sum()==out['returned'].sum()
    assert abs(st.check(2))<1e-10
    return float(st.liquid.sum())


def calm(z):
    from thermo import Column
    return Column(z,z*0+1,z*0,z*0)


def ridge(height):
    z=np.zeros((1,21))
    z[0,10]=height
    g=Terrain(Flow.centered(z*0+5,z*0,5000),z*0,z+1,np.full(z.shape,-1))
    st=State.initial(z*0)
    st.vapor[0,2]=50
    record=season(st,g,profile(z),16000,1000)
    return float(record['precip'][0,10]),float(st.vapor[0,18])


def test():
    z=np.zeros((1,2))
    g=Terrain(Flow.centered(z,z,125000),z,z+1,np.full(z.shape,-1))
    cols=[profile(z,0.,s) for s in (0.,.5,1.,.5)]
    empty=State.initial(z)
    for c in cols:
        season(empty,g,c)
    assert sum(empty.stocks().values())==0
    st=State.initial(z)
    st.vapor[0,0]=30
    st.land[0,1]=.05
    ledger=[]
    for i,c in enumerate(cols*3):
        before=st.clone()
        a=season(st,g,c)
        if i==0:
            assert st.snow.sum()>0 and a['snowfall'].sum()==st.snow.sum()
        if i==2:
            assert a['melt'].sum()>0 and st.land[0,1]==0
            b=season(before,g,c)
            assert before.signature()==st.signature() and np.array_equal(a['melt'],b['melt'])
        st.check(30.05)
        ledger.append(dict(stocks=st.stocks(),melt=float(a['melt'].sum()),hash=st.signature()))
    assert ledger[2]['stocks']['snow']==0
    flat,full=ridge(0),ridge(3)
    assert flat[0]==0 and full[0]>0 and full[1]<flat[1]
    arrival=[route(DAY/j) for j in (4,8,16,32)]
    assert np.all(np.diff(abs(np.diff(arrival)))<0)
    return dict(history=ledger,returnByStep=arrival,flat=flat,barrier=full)


if __name__=='__main__':
    a=test()
    assert test()==a
    print(json.dumps(a,indent=1))
