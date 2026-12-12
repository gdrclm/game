"""Full-size material diagnostic, still isolated from world assembly."""
import json
import sys
from pathlib import Path
from collections import Counter
import numpy as np
import shapely as sh
from source import b,S,F,VERSION,rng,catalog,draw,project

SPAN=np.array([128,64])*S


def generate(key,db):
    # This job runs in its own process. Reuse E's polygon projector on the larger aperture.
    frame=b.FRAME=sh.box(*(-SPAN),*SPAN)
    label=f'native-v1/{key:08x}/'
    gen=rng(key,'native-centers')
    count=gen.poisson(b.OBS['rate']*frame.area)
    marks=[]
    for i,center in enumerate(gen.uniform(-SPAN,SPAN,(count,2))):
        g=b.random_stream(key,['mark',i])
        sample=b.OBS['donors'][g.integers(len(b.OBS['donors']))]['id']
        marks.append(b.Body(label+str(i),int(g.bit_generator.random_raw()),sample,sh.Point(*center),()))
    pieces=[]
    records=[]
    def emit(source,poly,idx,role,trace=None):
        if poly.area>0:
            pieces.append(b.Piece(source,poly,((int(db['group'][idx]),1.),)))
            records.append((int(idx),role,trace))
    stats=[]
    cuts=[]
    claims=[]
    skip=Counter()
    for o in sorted(marks,key=lambda x:(x.priority,x.key),reverse=True):
        shell,cells,paths,ignored,record=draw(o,db)
        claims.extend(paths)
        skip.update(ignored)
        clip=shell.intersection(frame)
        prev=sh.union_all([p for p in cuts if p.intersects(clip)])
        record['visible']=clip.difference(prev).area
        stats.append(record)
        for cell,idx in cells:
            emit(o.key,cell.intersection(frame).difference(prev),idx,'core')
        cuts.append(clip)
    lookup={(p.source,r[0]):p.polygon for p,r in zip(pieces,records)}
    base=label+'A1'
    paths=[]
    tree=sh.STRtree(cuts)
    reserved=[]
    for source,i,strip in claims:
        donor=lookup.get((source,i))
        if donor is None:
            skip['obscured']+=1
            continue
        band=sh.union_all([p for p,_ in strip])
        if not frame.covers(band) or donor.distance(band)>1e-10:
            skip['clipped']+=1
            continue
        candidates=[cuts[j] for j in tree.query(band)]
        if any(band.intersection(p).area>1e-10 for p in candidates) or any(
                band.intersects(p) and band.intersection(p).area>1e-10 for p in reserved):
            skip['occupied']+=1
            continue
        path=source+'/'+str(i)
        for p,k in strip[:-1]:
            emit(source,p,k,'margin',path)
        emit(base,*strip[-1],'end',path)
        reserved.append(band)
        paths.append([path,[i,*[k for _,k in strip]]])
    # Same intensity, raw area-weighted A1 marks, no grouped supply.
    ext=SPAN+12
    g=rng(key,'native-substrate')
    count=g.poisson(4*np.prod(ext)*b.OBS['a1']['siteRate'])
    sites=g.uniform(-ext,ext,(count,2))
    tiles=sh.get_parts(sh.voronoi_polygons(sh.multipoints(sites),extend_to=frame,ordered=True))
    eligible=np.flatnonzero(db['typ']=='A1')
    prob=db['area'][eligible]
    ids=g.choice(eligible,count,p=prob/prob.sum())
    allcuts=cuts+reserved
    tree=sh.STRtree(allcuts)
    for i,tile in enumerate(sh.intersection(tiles,frame)):
        if not tile.area:
            continue
        assert np.linalg.norm(sh.get_coordinates(tile)-sites[i],axis=1).max()<12
        hits=tree.query(tile)
        rest=tile.difference(sh.union_all([allcuts[k] for k in hits])) if len(hits) else tile
        for poly in sh.get_parts(rest):
            emit(base,poly,ids[i],'background')
    b.validate(pieces,frame)
    return pieces,records,dict(hash=b.digest([b.fingerprint(pieces),records]),origins=stats,paths=paths,excluded=dict(skip))


def main(archives,folder):
    db=catalog(archives)
    folder.mkdir(exist_ok=True,parents=True)
    stats=[]
    for row in json.loads((F/'results.json').read_text())['rows']:
        seed=row['seed']
        print('native',seed,flush=True)
        p,r,info=generate(row['key'],db)
        g,ls,x,f,err=project(p,r,db,(256,128,S))
        sys.path.insert(0,str(Path(__file__).resolve().parent))
        from check import metrics
        stats.append(dict(seed=seed,metrics=metrics(g,ls,x,f,err),**info))
        prior=json.loads((folder.parent/f'{seed}-input.json').read_text())
        state=dict(seed=seed,macroSeed=prior['macroSeed'],inventory=row['inventory'],
                   columns=np.c_[x[:,0],x[:,1]/x[:,0]].tolist(),fractions=f.tolist(),width=256,height=128)
        (folder/f'{seed}-input.json').write_text(json.dumps(state,allow_nan=False))
        del p,r,g,ls,x,f
    (folder/'results.json').write_text(json.dumps(dict(version=VERSION,rows=stats),indent=1,allow_nan=False)+'\n')


if __name__=='__main__':
    main(Path(sys.argv[1]),Path(sys.argv[2]))
