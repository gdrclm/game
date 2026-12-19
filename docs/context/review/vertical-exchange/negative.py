"""Small full-cycle and domain controls independent of the four worlds."""
import numpy as np
from vertical import Exchange,Layers,columns,lower_fraction,integrate,State
from carrier import project
from cycle import Terrain
from publish import round_endpoint


def test():
    unit=np.nextafter(1.,np.inf)
    values=[1.,unit,0.]
    packet=dict(seasons=[dict(data=dict(saturation=values))])
    assert round_endpoint(packet)==1 and values==[1.,1.,0.]
    values[1]=np.nextafter(unit,np.inf)
    try:
        round_endpoint(packet)
    except ValueError:
        pass
    else:
        raise AssertionError('excess beyond rounding')
    z=np.zeros((1,2))
    t=np.ones_like(z)
    a,cols=columns(z,z,t)
    w=lower_fraction(z,z,cols,a)
    f,_=project(a,z,z,1)
    g=Terrain(f,t,z,(z-1).astype(int))
    for tau in (0,1000,10000,np.inf):
        s=Layers.split(State.initial(z),w[0])
        n=360
        r,_=integrate(s,g,cols[0],w[0],n,tau)
        assert not any(s.stocks().values()) and not r['precip'].any()
        s.vapor=cols[0].capacity*w[0]+1e-5
        s.upper=cols[0].capacity*(1-w[0])
        water=sum(s.stocks().values())
        r,_=integrate(s,g,cols[0],w[0],n,tau)
        assert np.allclose(s.snow,1e-5) and (r['snowDays']==90).all()
        assert not (s.liquid+s.land).any()
        saved=s.clone()
        _,warm=columns(z,t,t)
        b=lower_fraction(z,t,warm,a)
        thaw,_=integrate(s,g,warm[0],b[0],n,tau)
        assert np.allclose(thaw['melt'],1e-5) and not s.snow.any()
        assert not s.liquid.any() and np.all(thaw['evap']>0)
        s.check(water)
        integrate(saved,g,warm[0],b[0],n,tau)
        assert saved.signature()==s.signature()
    for bad in (-1,np.nan):
        try:
            Exchange(t,t*.5,1,bad)
        except ValueError:
            continue
        raise AssertionError('unsafe mixing time')
    print('zero, cold, thaw, dry-down, seasonal restore and invalid exchange passed')


if __name__=='__main__':
    test()
