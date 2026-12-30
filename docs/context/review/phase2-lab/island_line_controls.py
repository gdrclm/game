"""Independent state search and scope checks for a pair of existing islands."""
from pathlib import Path
import numpy as np
import json,sys
from itertools import combinations
from island_lines import Sea,symmetric,exact,cover,unique_states,PRIMARY
from axis_search import CalendarSearch
from route_state import content,E,read,received,unpack


def cases():
    # Terminals 5 and 6 have a shortcut via 7. A single voyage cannot make that transfer.
    a,b,w=np.array([(5,0,1),(0,1,1),(1,4,1),(4,6,1),(5,2,2),(2,3,3),(3,6,4),
                    (5,7,1),(7,6,1)],float).T
    g=symmetric(8,a.astype(int),b.astype(int),w)
    g.sort_indices()
    mask=np.ones((32,8),bool)
    mask[:,:5]=(np.arange(32)[:,None]&(1<<np.arange(5)))!=0
    e=Sea(g,np.arange(8),mask,5)
    free=CalendarSearch(g,np.arange(8),mask)
    assert free.one(5,6,mask[-1])[0]==2 and e.one(5,6,mask[-1])[0]==4
    states=unique_states(mask)
    tested=0
    for src,dst in combinations([5,6,7],2):
        closure=[k for k in [5,6,7] if k not in (src,dst)]
        values=np.array([exact(e,src,dst,v,closure) for v in states.active])
        expected=np.isfinite(values)
        witnesses,labels,steps=cover(e,states,src,[dst],expected[:,None])
        for j,h in enumerate(states.active):
            other,path=e.one(dst,src,h)
            n=labels[j]
            assert values[j]==other
            if n<0:
                assert np.isinf(values[j])
            else:
                index,z,line=witnesses[n]
                assert index==0 and z==values[j] and h[line].all() and (line[1:-1]<5).all()
            tested+=1
    # Positive union shortcut 5-0-1-4-6 never coexists; route 5-2-3-6 is open.
    two=unique_states(mask[[29,30]])
    assert e.one(5,6,two.active.any(0))[0]==4
    options,labels,parts=cover(e,two,5,[6],np.ones((2,1),bool))
    assert parts>0 and all(options[v][1]==9 for v in labels)
    for src,dst in [(1,6),(5,5),(5,8)]:
        try:
            e.one(src,dst,mask[0])
        except ValueError:
            continue
        raise AssertionError('foreign or duplicate endpoint')
    return dict(graph=tested,intermediate=2,single=4,incompatible=9,parts=parts,negative=3)


def inspect(root,k):
    select=lambda file:next(v for v in read(E/(file+'.json')) if v['i']==k)
    seal=select('island-lines')
    origin=select('route-origins')
    base=root/seal['mode']/'bound'
    s=seal['seed']
    data=received(base,s,'group-lines',seal['sha'])
    geometry=received(base,s,'origins',origin['sha'])
    table=unpack(base/f'{s}-reach.npz')
    assert table['order'].tolist()==[r['access']for r in geometry['cores']]
    assert content(table)==origin['reach']==select('axis-reach')['proof']
    assert data['active']==geometry['active'] and data['clock']==geometry['clock'] and data['origin']==origin['origin']
    pairs=np.column_stack(np.triu_indices(len(table['order']),1))
    body=table['body'][pairs]
    summary=[]
    for group in data['groups']:
        for row in group['pairs']:
            idx=np.flatnonzero((body.min(1)==row['a'])&(body.max(1)==row['b']))
            assert len(idx)>0
            steps=4*seal['steps']
            def clock(k):
                val=np.bitwise_or.reduce(table[k][idx],axis=0)
                return np.unpackbits(val,count=steps,bitorder='little').astype(bool)
            broad,full=clock('marine'),clock('mixed')
            single=np.zeros(steps,bool)
            for x,y in row['core']['intervals']:
                assert not single[x:y].any()
                single[x:y]=True
            assert not (single&~broad).any() and not (broad&~full).any()
            summary.append([group['sea'],row['a'],row['b'],int(single.sum()),int(broad.sum()),int(full.sum())])
    arr=np.array(summary)[:,3:]
    assert arr[:,0].sum()==seal['summary']['measured']
    return dict(i=k,seed=s,proof=seal['sha'],active=seal['active'],surface=origin['reach'],totals=arr.sum(0).tolist(),
        groups=len(data['groups']),pairs=len(arr),otherSea=int((arr[:,1]>arr[:,0]).sum()),
        transfer=int((arr[:,2]>arr[:,1]).sum()),witness=[r for r in summary if r[3]!=r[-1]])


if __name__=='__main__':
    print(json.dumps(dict(test=cases(),worlds=[inspect(Path(sys.argv[1]),k)for k in PRIMARY]),indent=1))
