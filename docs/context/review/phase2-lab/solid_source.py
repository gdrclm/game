"""Independent, explicitly selected laboratory surface. Zero stock is structural."""
from pathlib import Path
import json
import sys
import numpy as np
from roots import ALL,snapshot,read
from sphere import Planet
from material_share import source_check,shares,tests
from crust import assemble,form,birth,inputs
from pin import digest,KM
from proof4 import fingerprint
from simulation import save,emit,refine,season_signature

VERSION='lab-spherical-source-2'
E=Path(__file__).parent/'evidence'


def generate(p,d,seed,*,steps=1,mode='observed',potential=1320.,windScale=1.,origin=None):
    """No checkpoint, tested-seed decision, previous world, or sea geometry input."""
    a=origin if origin is not None else birth(p,d,seed)
    data=assemble(p,inputs(seed),a,mode,steps,potential,windScale,transport_classes=shares)
    x=data.fields
    donor=source_check(data.motion,a[1])
    assert np.array_equal(donor>0,x['oceanShare']>0)
    assert np.array_equal(source_check(data.motion,1.-a[1])>0,x['q']>0)
    assert np.array_equal((x['meltStock']>0)&(x['strain']< -1.e-12)&(donor>0),x['meltDebit']>0)
    assert np.all(x['opening'][donor==0]==0)
    assert abs(data.proof['waterErrorV'])<1.e-12
    data.proof.update(version=VERSION,donors=digest(donor))
    return data


def prepare(p,d,seed,**kw):
    rock=generate(p,d,seed,**kw)
    return physical(p,seed,rock)


def physical(p,seed,rock):
    assert rock.proof['seed']==seed
    source=inputs(seed)
    reg=refine(p,rock.grid())
    fields=dict(**rock.fields,**rock.contact,fineIds=reg['ids'],fineZ=reg['z'])
    info=dict(version=VERSION,seed=seed,streams=source['streams'],profile=source['profileHash'],
              area=p.area,mesh=p.hash,W=source['W'],geology=rock.proof,centres=rock.centres,
              fine=digest(reg['ids'],reg['z']),physical=season_signature(fields))
    return info,fields


def compare(p,d,q,out,s):
    from roots import CONFIRMED
    m,x,obs,w=snapshot(p,q,s)
    src=inputs(s)
    start=birth(p,d,s)
    # Isolated owner regression against pinned bytes, never the older climate loop.
    original=form(p,src,start)
    assert original.proof==m['geology'] and original.centres==m['centres']
    for k,v in {**original.fields,**original.contact}.items():
        assert np.array_equal(v,x[k]),k
    info,fields=prepare(p,d,s,origin=start)
    cert=next(k for k in read(E/'material.json') if k['seed']==s)
    assert cert['origin']==CONFIRMED[s]['origin']
    j=info['geology']
    assert j['classTransfer']==cert['q']
    assert j['mantle']['active']==cert['newActive'] and len(info['centres'])==cert['newZones']
    assert info['streams']==m['streams'] and info['W']==m['W'] and info['profile']==m['profile']
    for k in ('motion','source','gap','shear','W','original'):
        assert j[k]==m['geology'][k],k
    for k in ('bed','owners','uplift','strain','roots','parent','meltStock','gap','shear','quiet','moved','reliefOnly'):
        assert np.array_equal(fields[k],x[k]),k
    a,b=fields['z'],x['z']
    changed=np.flatnonzero(a!=b)
    same=np.array_equal(fields['fineIds'],x['fineIds'])
    diff={'macroCells':int(len(changed)),'sign':int(np.sum((a>0)!=(b>0))),
          'maxChangeM':float(np.max(abs(a-b))*KM*1000),
          'regionalLayout':bool(same),'regionalCells':None,'regionalSign':None}
    if same:
        v=fields['fineZ']
        u=x['fineZ']
        diff.update(regionalCells=int((v!=u).sum()),regionalSign=int(((v>0)!=(u>0)).sum()))
    neg={}
    if s in ALL[:2]:
        alt=generate(p,d,s,mode='still',origin=start)
        assert not alt.fields['opening'].any() and not alt.centres and alt.proof['W']==j['W']
        locked=generate(p,d,s,mode='rigid',origin=start)
        assert not locked.centres and not locked.fields['opening'].any()
        cold=generate(p,d,s,potential=900.,origin=start)
        assert not cold.centres and not cold.fields['meltStock'].any()
        assert np.array_equal(cold.fields['oceanShare'],fields['oceanShare'])
        assert np.array_equal(cold.fields['strain'],fields['strain'])
        assert (cold.fields['z']!=a).any()
        restored,repeat=prepare(p,d,s)
        assert restored==info and all(np.array_equal(v,repeat[k]) for k,v in fields.items())
        neg=dict(noMotion=True,rigid=True,noStock=True,restore=True)
    tag=out/str(s)
    save(str(tag)+'.npz',**fields)
    emit(str(tag)+'.json',info)
    print(s,len(info['centres']),diff,file=sys.stderr,flush=True)
    return dict(seed=s,origin=cert['origin'],version=VERSION,physical=info['physical'],seal=fingerprint(info),
            oldOwnerExact=True,geology=fingerprint(j),newZones=len(info['centres']),active=j['mantle']['active'],
            budget=dict(root=j['maxRootError'],mass=j['error'],waterV=j['waterErrorV']),
            source=j['source'],upper=j['classTransfer'],surface=j['z'],regional=info['fine'],
            differences=diff,controls=neg)


if __name__=='__main__':
    tests()
    p=Planet()
    d,q,out=map(Path,sys.argv[1:4])
    out.mkdir(exist_ok=True,parents=True)
    cases=tuple(map(int,sys.argv[4:])) or ALL
    print(json.dumps([compare(p,d,q,out,s) for s in cases],indent=1,allow_nan=False))
