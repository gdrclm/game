"""Small adversarial fixtures for the geographic measurements. No seed search."""
import json
import numpy as np
from geography import N,continents,drain,island_survey,network,routes
from sphere import Planet


def invalid(fn):
    try:
        fn()
    except AssertionError:
        return
    raise AssertionError('missing integrity failure')


def verify():
    p=Planet()
    # Two 410-cell fragments meet only on the newly paired meridian.
    z=np.full((128,256),-1.)
    z[32:73,:10]=z[32:73,-10:]=1.
    z=z.ravel()
    q=np.where(np.arange(N)%256<10,1.,.5)
    body=continents(z,q,p.i,p.j)[0]
    assert len(body)==1 and body[0]['landCells']==820 and body[0]['largestContinentalPatchCells']==410
    assert not continents(z,q,p.i[~p.seam],p.j[~p.seam])[0]
    q[52*256:52*256+10]=0.
    q[52*256+246:52*256+256]=1.
    rolled=continents(z,q,p.i,p.j)[0][0]
    assert rolled['continentalCells']==410 and rolled['largestContinentalPatchCells']==200
    down=np.full(N,-1)
    down[32*256]=32*256+255
    invalid(lambda:drain(p,z,down))
    # A regional body of 16 cells at the authored threshold. Wrong port
    # membership must fail even when the new water node has the right sign.
    grid=dict(width=9,height=9,subdivision=8,originX=99,originY=47)
    fine=np.full((9,9),-1.)
    fine[2:6,2:6]=1.
    reg=dict(islandRecords=[dict(islandId='a',areaCells=16,
        landRuns=[[r*9+2,4] for r in range(2,6)],shoreEdges=[[20,19]])],
        waterNetwork=dict(landfalls=[dict(islandId='a',landCell=20,waterCell=19)]))
    z.fill(-1.)
    graph,anchor,foot,wet,ocean,vec=network(p,z,grid,fine.ravel())
    def observe():
        return island_survey(reg,grid,fine.ravel(),wet,ocean,ocean[N+19])
    assert observe()['connectedOnLargestSea']==1
    reg['waterNetwork']['landfalls'][0]['waterCell']=18
    invalid(observe)
    # Verify both the real edge and an independently severed strait. Adjacent
    # 0 and 255 are joined across the projection; no fabricated ocean hub.
    z.fill(1.)
    z[[1,0,255,254]]= -1.
    graph,anchor,foot,wet,ocean,vec=network(p,z,grid,fine.ravel())
    capture=dict(g=dict(chokepoints=[dict(chokepointId='c')],marineRouteGeometry=[]),
                 links=[dict(sourceReferenceId='b',chokepointId='c')],
                 ad=dict(passages=['c']),graph=dict(islandPassages=[dict(
                    passageId='b',terminalCellIndices=[1,254],shoreCellIndices=[256,511],
                    restrictedCellIndices=[0])]))
    def close():
        return routes(p,capture,graph,anchor,foot,wet,vec)['closures'][0]
    # Near the chart corner the orthogonal seam ALSO pairs 1 with 254.
    # Removal of cell 0 cannot isolate this pair. Away from the corner,
    # cells with the same x coordinates have no such extra adjacency.
    corner=close()
    assert corner['km']>0 and not corner['longerOrCut'] and corner['km']==corner['blockedKm']
    z.fill(1.)
    offset=64*256
    z[offset+np.array([1,0,255,254])]=-1.
    graph,anchor,foot,wet,ocean,vec=network(p,z,grid,fine.ravel())
    strip=capture['graph']['islandPassages'][0]
    for k in ('terminalCellIndices','shoreCellIndices','restrictedCellIndices'):
        strip[k]=[offset+t for t in strip[k]]
    before=close()
    assert before['km']>0 and before['longerOrCut'] and before['blockedKm'] is None
    capture['links'][0]['sourceReferenceId']='bad'
    invalid(close)
    capture['links'][0]['sourceReferenceId']='b'
    assert close()==before
    return dict(joined=body,fragmented=rolled,passage=before,corner=corner)


if __name__=='__main__':
    print(json.dumps(verify(),allow_nan=False,indent=1))
