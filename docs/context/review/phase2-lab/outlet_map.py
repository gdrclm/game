"""Measured mouth populations, one source at a time. No averaging of different drainage addresses."""
import json
from pathlib import Path
from collections import defaultdict
import sys
import numpy as np
from matplotlib.colors import ListedColormap
from coast_outlets import E,read,sha256,content,fingerprint
from transit_plot import page,plt,PdfPages,BLUE,INK,SHAPE,unpack


def source(out,q):
    p=out/q['mode']
    tag=p/'bound'/str(q['seed'])
    raw=Path(str(tag)+'-mouth.json').read_bytes()
    arr=unpack(str(tag)+'-mouth.npz')
    root=read(p/f"{q['seed']}.json")
    assert q['sha']==sha256(raw).hexdigest() and q['origin']==fingerprint(root) and q['signature']==content(arr)
    rows=json.loads(raw)['mouths']
    by=defaultdict(list)
    water=defaultdict(list)
    for r in rows:
        by[r['basin']].append(r)
        water[r['water']].append(r)
    measure=lambda seq:sum(sum(u['kg']) for u in seq)
    example=max((a for a in by.values() if sum(measure([r])>0 for r in a)>1),key=measure)
    gross=measure(rows)
    def excess(mapping):
        return sum(len(a)*measure(a) for a in mapping.values())/gross-1.
    report=dict(seed=q['seed'],origin=q['origin'],sha=q['sha'],repeatBasin=excess(by),repeatWetCell=excess(water),
        first=example[0]['basin'],receiver=example[0]['water'],kg=measure(example),arms=[
        dict(bank=u['bank'],area=u['area'],kg=sum(u['kg']),warmKg=sum(u['warmKg']),
             open=sum(u['newOpen']),cross=sum(u['newAccess']),share=sum(u['kg'])/measure(example)) for u in example])
    assert np.isclose(gross,q['totalKg'],rtol=3.e-13)
    return report,arr,rows


def compare(before,after,m,n):
    assert [(r['bank'],r['water'],r['basin'],r['coast'],r['area']) for r in before]==[
            (r['bank'],r['water'],r['basin'],r['coast'],r['area']) for r in after]
    result={}
    for k in ('kg','warmKg','renewalKg','newOpen','newAccess'):
        t,v=[np.asarray([r[k] for r in seq])/(z if k.startswith('new') else 1.) for seq,z in ((before,m),(after,n))]
        a,b=t.sum(1),v.sum(1)
        result[k]=dict(relative=float((b.sum()-a.sum())/a.sum()),relativeL1=float(abs(b-a).sum()/a.sum()),
                quarterL1=float(abs(t-v).sum()/t.sum()),gained=int(np.count_nonzero((a==0)&(b>0))),
                lost=int(np.count_nonzero((a>0)&(b==0))),changed=int(np.count_nonzero(a!=b)))
    return result


def display(out,q,item):
    r,arrays,rows=item
    p=out/q['mode']
    x=unpack(p/f"{q['seed']}-terrain.npz")
    z=x['z']
    center=r['receiver']
    a,b=divmod(center,256)
    n=3
    ids=np.arange(len(z)).reshape(SHAPE)[a-n:a+n+1,b-n:b+n+1]
    bank_ids= [u['bank'] for u in r['arms']]
    assert len(bank_ids)==2 and ids.shape==(7,7)
    tile=np.where(z>0,1,0)
    for j,k in enumerate(bank_ids):
        tile[arrays['owner']==k]=2+j
        assert np.isin(np.flatnonzero(arrays['owner']==k),ids).all()
    tile[center]=4
    return tile[ids],ids,x['down']


def draw(out,cases,data):
    fig=page('Одно место впадения, разные притоки',
        'Крупнейший сток среди водосборов с несколькими действующими выходами   ·   Фрагменты 7 × 7 из общей сетки',1)
    cmap=ListedColormap(['#d0e4ef','#f3eee1','#7ed6c7','#f7b467','#316f99'])
    for j in range(2):
        r=data[j][0]
        tile,ids,route=display(out,cases[j],data[j])
        x=.067+j*.477
        ax=fig.add_axes([x,.270,.343,.493])
        ax.imshow(tile,cmap=cmap,vmin=0,vmax=4,interpolation='nearest')
        ax.set_xticks(np.arange(7)-.5,labels=[])
        ax.set_yticks(np.arange(7)-.5,labels=[])
        ax.tick_params(length=0)
        ax.grid(color='white',linewidth=1.5)
        for sp in ax.spines.values():
            sp.set_visible(False)
        ax.set_title(f"{r['seed']}    /    {r['first']}",loc='left',size=12,pad=8,weight='bold',color=INK)
        for a,b in zip(*np.where(tile>=2)):
            k=ids[a,b]
            ax.text(b,a-.08,str(k),ha='center',va='center',size=8.3,weight='bold',color='white' if tile[a,b]==4 else INK)
            if tile[a,b]<4:
                i,t=np.argwhere(ids==route[k])[0]
                dx,dy=t-b,i-a
                ax.annotate('',xy=(b+.70*dx,a+.68*dy+.17*(dy==0)),xytext=(b+.22*dx,a+.26*dy+.17*(dy==0)),
                            arrowprops=dict(arrowstyle='-|>',lw=1.1,color=INK,shrinkA=0,shrinkB=0))
        left=x+.012
        for line,arm in enumerate(r['arms']):
            y=.223-.043*line
            fig.text(left,y,'■',color=['#199682','#e08a2b'][line],size=14)
            fig.text(left+.022,y,f"Берег {arm['bank']}     {arm['area']} яч.     {arm['kg']/1.e12:.2f} млрд т     {arm['share']:.1%}",size=10,color=INK)
        fig.text(left,.125,f"Приёмник {r['receiver']}     {r['kg']/1.e12:.2f} млрд т за год",size=11,color=BLUE,weight='bold')
    fig.text(.045,.054,'Синим выделен общий приёмник. Метки указывают адреса клеток. Разделение расхода внутри каждой грани не измерено.',size=10,color=INK)
    with PdfPages(E.parent/'mouths.pdf',metadata={'CreationDate':None,'ModDate':None}) as pdf:
        pdf.savefig(fig)
    plt.close(fig)


if __name__=='__main__':
    out=Path(sys.argv[1])
    cases=read(E/'coast-outlets.json')
    data=[source(out,q) for q in cases]
    draw(out,cases,data)
    result=[dict(seed=cases[b]['seed'],before=cases[a]['sha'],after=cases[b]['sha'],
           differences=compare(data[a][2],data[b][2],cases[a]['steps'],cases[b]['steps']))
           for a,b in ((3,0),(4,1),(0,2))]
    print(json.dumps(dict(controls=[r for r,_,_ in data],changes=result),indent=1,allow_nan=False))
