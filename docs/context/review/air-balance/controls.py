"""Small analytic controls. No generated map required."""
import json
import numpy as np
from carrier import moving,project,columns,cold,Flow,DAY,digest,specific
from cycle import season,Terrain,State
from thermo import air


def slab():
    a=np.full((1,3),100.)
    sat=np.full_like(a,float(specific(np.array(290.),np.array(100000.))))
    q=a*sat
    x=np.array([[0.,1.,-1.,0.]])
    y=np.zeros((2,3))
    f=Flow(x,y)
    wrong=air(f,.5,q,q,0*q,0*q)[2]
    assert np.isclose(wrong.sum(),q[0,0])
    b,r,p,ea,eq=moving(f,a,q,.5,sat)
    assert not ea+eq and p.sum()<1e-12 and np.allclose(b,[[50.,200.,50.]])
    assert np.allclose(r/b,sat,rtol=1e-12,atol=0)
    # Closed, isobaric slab, no restoring process. Side mass halves each step.
    for _ in range(9):
        b,r,p,_,_=moving(f,b,r,.5,sat)
    assert b[0,0]==100/1024 and abs(r.sum()-q.sum())<1e-12
    opened=Flow(np.ones_like(x),y,2,'open')
    c=a.copy()
    d=q.copy()
    d[0,1]=0
    e,v,p,la,lq=moving(opened,c,d,1,sat)
    assert la==200 and lq>0 and abs((d-v-p).sum()*4-lq)<1e-12
    assert (c-e).sum()*4==la
    try:
        moving(f,a,q,1,sat)
    except ValueError as exc:
        assert 'empty carrier' in str(exc)
    else:
        raise AssertionError('zero carrier')
    return dict(oldExcess=float(wrong.sum()),movingAfter10=b.tolist(),openExport=[la,lq])


def plane():
    rng=np.random.default_rng(600217)
    a=np.full((7,13),9500.)
    one=np.ones_like(a)
    u,v=rng.uniform(-1,1,(2,*a.shape))
    sat=.003*one
    dt=DAY/4
    stats=[]
    for wrap in (False,True):
        f,meta=project(a,u,v,125000,wrap)
        rev,other=project(a,-u,-v,125000,wrap)
        assert meta==project(a,u,v,125000,wrap)[1]
        assert all(np.array_equal(x,np.roll(rev.speed[k^1],1 if k%2 else -1,axis=1-k//2)) for k,x in enumerate(f.speed))
        b,q=a.copy(),a*sat
        rain=0.
        for _ in range(4320):
            b,q,r,ea,eq=moving(f,b,q,dt,sat)
            rain+=float(r.sum())
            assert not ea+eq
        rel=float(abs(b/a-1).max())
        ratio=float(abs(q/b/sat-1).max())
        assert max(rel,ratio,rain/q.sum())<1e-10
        assert abs(b.sum()-a.sum())<a.sum()*1e-10
        # Flat steady carrier also passes the actual fixed-capacity operator.
        vapor=a*sat
        excess=0.
        for _ in range(4320):
            vapor,_,fall,_=air(f,dt,vapor,a*sat,one*0,one*0)
            excess+=float(fall.sum())
        assert excess/vapor.sum()<1e-10
        stats.append(dict(wrap=wrap,drift=rel,ratio=ratio,rain=rain,stationaryRain=excess))
    # Closed channel cannot sustain uniform throughflow. Cylinder can.
    wall,_=project(a,one,one*0,1)
    seam,_=project(a,one,one*0,1,True)
    pulse=one*0
    pulse[3,-1]=2
    assert np.allclose(wall.advance(pulse,.5)[0],pulse)
    assert seam.advance(pulse,1)[0][3,0]==2
    assert project(a,-one,one*0,1,True)[0].advance(pulse,1)[0][3,-2]==2
    widths=[]
    for n in (1,2,4):
        q=pulse.copy()
        for _ in range(4*n):
            q=seam.advance(q,1/n)[0]
        assert abs(q.sum()-2)<1e-12
        widths.append(float(q.max()))
    return dict(threeYears=stats,peak=widths)


def ridge():
    # Identical prescribed face mass F, not identical velocity on unequal columns.
    flux=columns(np.array([[3.]]),np.ones((1,1)),np.zeros((1,1)))[0].item()
    def run(height,direction,sub):
        z=np.zeros((1,40))
        z[0,20]=height
        a,cols=columns(z,z*0+1,z*0)
        cap=cols[0].capacity
        u=direction*flux/a
        f,_=project(a,u,z*0,1,True)
        q=z*0
        q[0,20-direction*np.arange(2,12)]=cap[0,0]*.9
        source=q.sum()
        rain=0.
        for _ in range(21*sub):
            q,_,r,_=air(f,.95/sub,q,cap,z*0,z*0)
            rain+=float(r.sum())
        assert abs(q.sum()+rain-source)<1e-10
        return rain
    # Hold the flux of the highest column for both terrains.
    flat=run(0,1,1)
    left=run(3,-1,1)
    right=run(3,1,1)
    assert flat<1e-10 and right>flat and abs(left-right)<1e-10
    return dict(flat=flat,left=left,right=right)


def storage():
    z=np.zeros((1,1))
    u=z+1
    grid=Terrain(Flow.centered(z,z,1),u,z,(z-1).astype(int))
    _,winter=columns(z,z,u)
    _,summer=columns(z,u,u)
    # The cold column starts exactly at saturation plus a small excess.
    s=State.initial(z)
    s.vapor[:]=winter[0].capacity+1e-5
    initial=sum(s.stocks().values())
    r=season(s,grid,winter[0],DAY)
    rain=r['precip']
    assert np.allclose(rain,1e-5) and np.allclose(s.snow,rain)
    assert not s.liquid.any() and not r['evap'].any()
    assert np.isnan(cold(rain,z)[0]).all() and np.isnan(cold(z,z)[0]).all()
    assert not cold(rain,z)[1].any()
    old=s.signature()
    season(s,grid,winter[0],DAY)
    assert s.signature()==old
    thaw=season(s,grid,summer[0],DAY/4)
    assert not s.snow.any() and np.allclose(thaw['melt'],rain) and s.liquid.sum()>0
    s.check(initial)
    assert cold(z,u)[0].item()==0 and cold(u,u)[0].item()==.5
    dry=State.initial(z)
    season(dry,grid,winter[0],DAY)
    assert sum(dry.stocks().values())==0
    return dict(snow=rain.item(),thaw=thaw['melt'].item(),undefined=[True,True],warm=.5)


def controls():
    return dict(slab=slab(),plane=plane(),ridge=ridge(),storage=storage())


if __name__=='__main__':
    out=controls()
    assert out==controls()
    print(json.dumps(out,indent=1))
