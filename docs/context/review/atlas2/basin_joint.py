"""Audit the recorded seasonal lake states without advancing the atmosphere."""
import json
from pathlib import Path
import sys
import numpy as np
from pin import SHAPE,PAIRS
from basin import Basins,KGM,RHO
from sphere import Planet


def check_heads(b,saved):
    # Repartition under zero supply. Use the independent tabulated volume
    # curve to invert each active node and compare with every stored column.
    lake=saved.copy().reshape(SHAPE)
    out=b.route(lake,np.zeros_like(lake),np.zeros_like(lake))
    error=(abs(lake.ravel()-saved).sum()+out.sum())/max(1,saved.sum())
    assert error<1e-12
    active=[]
    def visit(i):
        n=b.tree[i]
        if n['mass']==0:
            return
        a,c=n['a'],n['b']
        if a and n['mass']<b.tree[a]['cap']+b.tree[c]['cap']:
            visit(a)
            visit(c)
        else:
            active.append(i)
    for i in b.roots:
        visit(i)
    expected=np.zeros_like(saved)
    for i in active:
        n=b.tree[i]
        x=b.curve(i)
        h=np.interp(n['mass']*b.area/RHO,x['volumeM3'],x['levelV'])
        assert h<=b.edges[i][2]
        ids=b.columns[n['start']:n['end']]['cell']
        expected[ids]=np.maximum(0,h-b.z[ids])*KGM
    worst=float(abs(expected-saved).max())
    assert worst<1.e-8
    return dict(activeLakes=len(active),wetCells=int((saved>0).sum()),
                maxColumnErrorKgM2=worst,zeroSupplyChange=float(error))


def measure(p,folder,seed):
    log=json.loads((folder/f'{seed}.json').read_text())
    with np.load(folder/f'{seed}.npz') as raw:
        x=dict(raw)
    assert log['mode']=='joint' and json.loads(x['identity'].item())==log['identity']
    assert seed==log['identity']['seed'] and p.area==x['area']
    z=x['z']
    down=p.drainage(z)[0]
    assert np.array_equal(down.ravel(),x['down'])
    b=Basins(p,z.reshape(SHAPE),down)
    assert np.array_equal(b.labels,x['basins'])
    total=0.
    records=[]
    for row in log['seasons']:
        stats=row['basins']
        total+=row['means']['spill']*z.size*p.area
        np.testing.assert_allclose(total,stats['oceanReturnKg'],rtol=1.e-11,atol=1.e-6)
        if row['year']!=3:
            continue
        k=row['season']
        lake=x['lake'][k]
        wet=lake>0
        assert np.all(z[wet]>0) and np.all(x['film'][k,wet]==0)
        assert np.array_equal(x['wetFraction'][k],wet|(z<=0))
        assert np.all(x['inundated'][k,wet]==1)
        assert stats['wetM2']==p.area*wet.sum()
        np.testing.assert_allclose(lake.sum()*p.area/RHO,stats['lakeM3'],rtol=1.e-12)
        spill=x['spill'][k]
        terminal=x['terminal'][k]
        donors=np.flatnonzero(x['down']>=0)
        final=donors[z[x['down'][donors]]<=0]
        direct=np.zeros_like(z)
        direct[final]=x['runoff'][k,final]
        assert np.array_equal(direct,terminal) and np.all(z[spill>0]<=0)
        np.testing.assert_allclose((direct+spill).mean(),row['means']['returned'],rtol=1.e-11)
        records.append(dict(season=k,spillKg=float(spill.sum()*p.area),
                            directKg=float(direct.sum()*p.area),**check_heads(b,lake)))
    assert len(records)==4
    # An outlet can be shared. List all graph-compatible paths instead of
    # assigning all its recorded flux to a single upstream edge.
    excess=x['spill'].sum(axis=0)
    outlets=[]
    for j in np.flatnonzero(excess):
        paths=[b.trace(i)['path'] for i in b.roots if b.tree[i]['outlet']==j]
        assert paths
        outlets.append(dict(receiver=int(j),kg=float(excess[j]*p.area),possiblePaths=paths))
    peak=int(x['lake'][-1].argmax())
    return dict(seed=seed,checkpoint=log['identity']['end'],year3=records,year3Spill=outlets,
                lastLakeM3=stats['lakeM3'],peakCell=peak,peakDepthM=float(x['lake'][-1,peak]/RHO),
                capacityFilled=stats['lakeM3']/stats['capacityM3'],totalSpillKg=total,
                totalInternalKg=stats['internalTransfersKg'])


if __name__=='__main__':
    p=Planet()
    print(json.dumps([measure(p,Path(sys.argv[1])/'joint',w['integrated']['seed']) for w in PAIRS],
                     indent=1,allow_nan=False))
