import json
import numpy as np
from transport import Flow,digest


def step(flow,q,dt=1.):
    y,lost=flow.advance(q,dt)
    rev,loss=flow.advance(q,dt,True)
    assert np.array_equal(rev,y) and loss==lost and y.min()>=0
    assert abs((y.sum()-q.sum())*flow.dx**2+lost)<1e-11
    return y,lost


def pulse():
    q=np.zeros((4,12))
    q[1,2]=1.
    x,y=np.zeros((4,13)),np.zeros((5,12))
    x[1,3:6]=1
    y[2:4,5]=1
    bend=Flow(x,y)
    a=q
    for _ in range(5):
        a,_=step(bend,a)
    assert a[3,5]==1
    y[2,2]=1
    branch=Flow(x,y)
    split=step(branch,q,.5)[0]
    assert split[2,2]==split[1,3]==.5
    try:
        branch.advance(q,.51)
    except ValueError as exc:
        assert str(exc)=='CFL'
    else:
        raise AssertionError('unsafe step')
    calm=Flow(x*0,y*0)
    assert np.array_equal(step(calm,q)[0],q)
    assert not step(branch,q*0,.25)[0].any()
    x.fill(1)
    y.fill(0)
    straight=Flow(x,y)
    z=q
    for _ in range(8):
        z,_=step(straight,z)
    assert z[1,10]==1
    # Compare reach only: the same marked cell at x=2, x=10 receiver.
    ray=[10-i for i in range(1,5)]
    assert not q[1,ray].any()
    z=step(straight,z)[0]
    assert step(Flow(x,y,boundary='open'),z)[1]==1
    assert step(Flow(x,y,boundary='periodic'),z)[0][1,0]==1
    assert np.array_equal(step(straight,z)[0],z)
    assert step(Flow(-x,y),q)[0][1,1]==1
    return dict(turn=[3,5],branch=[.5,.5],exit=1,ray=ray,receiver=10,hash=digest(q,a,split,z))


def refine(dx,cfl):
    dt=dx*cfl
    n=int(8/dt)
    m=int(40/dx)
    q=np.zeros((1,m))
    q[0,int(2/dx)]=1/dx**2
    f=Flow(np.ones((1,m+1)),np.zeros((2,m)),dx)
    for _ in range(n):
        q,_=step(f,q,dt)
    pos=np.arange(m)*dx
    variance=float(((pos-10)**2*q).sum()*dx**2)
    assert abs(variance-8*dx*(1-cfl))<1e-10
    return dict(dx=dx,dt=dt,variance=variance,hash=digest(q))


if __name__=='__main__':
    check=pulse()
    assert pulse()==check
    grid=[refine(dx,.5) for dx in (1,.5,.25)]
    time=[refine(1,v) for v in (1,.5,.25)]
    print(json.dumps(dict(pulse=check,grid=grid,time=time),indent=2))
