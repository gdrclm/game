"""Phase 1 receipts for wind timing by true map area, with event support kept explicit."""
import numpy as np
from wind_sphere import E,read,PRIMARY,events,content,unpack,received
from wind_pulse import VERSION as SOURCE,INDEX,COLUMNS,WIDTH,YEAR,LEVELS,metrics
from environment_join import put

VERSION='lab-wind-addresses-1'
SETS=('climate','sea','drainage','rock')
FIELDS=('conditional','constant','interleaved')
EXTRAS=('hours','outsideHours','supportedStarts','supportedComplete','supportedRepeat','supportedHours')
N=32768
BLOCKS=YEAR//WIDTH


def key(v,k):
    select=[a for a in v if a['i']==k]
    if len(select)!=1:
        raise ValueError('missing or duplicated owner')
    return select[0]


def verify(p,u,frame,sky):
    if (frame['version']!=SOURCE or tuple(frame['axes'])!=INDEX or tuple(frame['columns'])!=COLUMNS
        or frame['year']!=YEAR or frame['width']!=WIDTH or list(LEVELS)!=frame['limits']):
        raise ValueError('unknown timing contract')
    for k in ('seed','i','mode','W','streams','origin','clock','law','context','innovations','stream','coordinates'):
        if p[k]!=sky[k]:
            raise ValueError('weather receipt mismatch '+k)
    for k in ('seed','i','mode','origin','clock','channels','coordinates'):
        if u[k]!=sky[k]:
            raise ValueError('physical receipt mismatch '+k)
    assert p['signatures']=={k:v['series']for k,v in sky['arms'].items()}


def load(root,index):
    frame=read(E/'wind-series-owner.json')
    ref=key(frame['worlds'],index)
    sky=key(read(E/'wind-sphere.json'),index)
    site=key(read(E/'site-resource.json'),index)
    verify(ref,site,frame,sky)
    s=ref['seed']
    pulse=unpack(root/ref['mode']/'bound'/f'{s}-pulse.npz')
    return measure(root,site,sky,ref,pulse,FIELDS)


def measure(root,site,sky,ref,p,fields):
    if fields not in (FIELDS,('conditional',)):
        raise ValueError('unsupported wind series')
    s=ref['seed']
    base=root/ref['mode']/'bound'
    water=received(base,s,'water',site['support'])
    weather=received(base,s,'weather',sky['channels'])
    assert weather['context']==ref['context'] and weather['clock']==ref['clock']
    assert water['physical']==ref['origin']==weather['origin'] and water['activity']==site['access']
    assert weather['coordinates']==ref['coordinates']==water['coordinates']
    assert set(p)==set(fields)|{'land','outside'} and content(p)==ref['fields']
    mesh={name:np.asarray(raw)for name,raw in water['mesh'].items()}
    assert mesh['body'].shape==(N,) and all((v.shape==(N,) and v.dtype.kind=='i'
        and (v>=-1).all() and (v<N).all())for v in mesh.values())
    assert np.array_equal(p['land'],mesh['body']>=0) and np.array_equal(p['land'],mesh['sea']<0)
    assert np.array_equal(p['land'],mesh['drainage']>=0)
    assert (mesh['climate']>=0).all() and (mesh['rock']>=0).all()
    assert p['outside'].dtype==bool and p['outside'].shape==(N,BLOCKS)
    annual=np.asarray(weather['storm'])
    assert annual.shape==(N,) and np.all((annual>=0)&(annual<=1))
    for k in fields:
        assert p[k].shape==(N,len(INDEX),len(COLUMNS)) and np.isfinite(p[k]).all()
        assert np.all(p[k]>=0) and np.all(p[k][:,:,-1]==YEAR//2)
    meta={k:v for k,v in ref.items()if k!='stats'}
    meta.update(version=VERSION,axes=INDEX,columns=COLUMNS,hours=6,width=WIDTH,slots=YEAR,
        limits=LEVELS,extra=EXTRAS,mask=site['support'],weather=sky['channels'],annual=weather['wind'],
        annualLaw=weather['law'],area=water['areaM2'],certificate=source_hash(mesh))
    return base,meta,p,mesh,annual,sky


def source_hash(mesh):
    return content({k:np.ascontiguousarray(mesh[k],dtype='<i4')for k in sorted(mesh)})


def confidence(p,a):
    # Evaluate actual above-threshold slots independently from the pulse integrals.
    assert np.array_equal(a['outside'],p['outside'])
    v=events(a)
    out=[]
    for j,l in enumerate(LEVELS):
        row=p['conditional'][:,2+j,:]
        i,t=np.nonzero(v>=round(10*l))
        b=t//WIDTH
        outside=a['outside'][i,b]
        total=lambda idx:np.bincount(idx,minlength=N)
        hit=(t>0)&(v[i,np.maximum(0,t-1)]<round(10*l))
        assert np.array_equal(total(i),row[:,6]) and np.array_equal(total(i[hit]),row[:,0])
        assert np.array_equal(total(i[t==0]),row[:,4]) and np.array_equal(total(i[t==YEAR-1]),row[:,5])
        # Only the immediately previous occurrence can be the latest in the window.
        same=(np.diff(i)==0)&(np.diff(t)<=WIDTH)
        again=np.r_[False,same][:len(t)]
        complete=hit&(t>=WIDTH)
        assert np.array_equal(total(i[complete]),row[:,2])
        assert np.array_equal(total(i[complete&again]),row[:,1])
        valid=hit&~outside&~a['outside'][i,np.maximum(t-1,0)//WIDTH]
        full=complete&~outside&~a['outside'][i,np.maximum(0,b-1)]
        out.append(np.column_stack((6*total(i),6*total(i[outside]),total(i[valid]),total(i[full]),
            total(i[full&again]),6*total(i[~outside]))))
    return np.stack(out,axis=1)


def collect(index,values,ids):
    # Flatten the trailing dimensions only. Every address has the same physical area.
    if len(np.unique(ids))!=len(ids) or set(ids)!=set(np.flatnonzero(index>=0)):
        raise ValueError('incomplete regional partition')
    names,inverse,size=np.unique(index[ids],return_inverse=True,return_counts=True)
    bins=values[ids].reshape(len(ids),-1)
    groups=np.stack([np.bincount(inverse,weights=v)for v in bins.T],axis=1)
    np.testing.assert_allclose(groups.sum(0),bins.sum(0),atol=1.e-7,rtol=1.e-11)
    return names,size,groups.reshape((len(names),)+values.shape[1:])


def reject_unbound(meta,mesh):
    if source_hash(mesh)!=meta['certificate']:
        raise ValueError('invalid physical addresses')


def partition(meta,mesh,k,raw,reverse=False):
    reject_unbound(meta,mesh)
    selected=mesh[k]
    use=np.flatnonzero(selected>=0)
    if reverse:
        use=use[::-1]
    return collect(selected,raw,use)


def groups(meta,p,mesh,annual,extra,k,fields=FIELDS):
    if fields not in (FIELDS,('conditional',)):
        raise ValueError('unsupported wind series')
    rows=np.column_stack([p['land'],annual,p['outside'].sum(1),extra.reshape(N,-1),
                          *(p[a].reshape(N,-1) for a in fields)])
    ids,sizes,q=partition(meta,mesh,k,rows)
    n,m,r=partition(meta,mesh,k,rows,True)
    assert np.array_equal(n,ids) and np.array_equal(m,sizes)
    np.testing.assert_allclose(q,r,atol=1.e-8,rtol=2.e-12)
    start=3+extra.shape[1]*extra.shape[2]
    arms=q[:,start:].reshape(len(ids),len(fields),len(INDEX),len(COLUMNS))
    periods=q[:,3:start].reshape(len(ids),2,len(EXTRAS))
    if fields==FIELDS:
        np.testing.assert_allclose(arms[:,0,:,6:],arms[:,2,:,6:],rtol=1.e-12,atol=1.e-9)
    for j in range(2):
        a=periods[:,j]
        assert np.all(a[:,0]==a[:,1]+a[:,5]) and np.all(a[:,0]==6*arms[:,0,j+2,6])
        assert (a[:,2]<=arms[:,0,j+2,0]).all() and (a[:,3]<=a[:,2]).all() and (a[:,4]<=a[:,3]).all()
    packet=dict(ids=ids.tolist(),cells=sizes.tolist(),land=q[:,0].astype(int).tolist(),
        annual=q[:,1].tolist(),outside=q[:,2].astype(int).tolist(),
        confidence=periods.astype(int).tolist(),sum=arms[:,0].tolist())
    return packet,arms
