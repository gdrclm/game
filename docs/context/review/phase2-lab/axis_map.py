"""Two equal-area chart pairs per row. Never draw a shortcut across their outer folds."""
from pathlib import Path
import numpy as np
import sys
from matplotlib.colors import ListedColormap
from matplotlib.collections import LineCollection
from transit_plot import E,read,INK,HOT,BLUE,page,map_area,PdfPages,plt
from route_state import received
from ground import read_solid

LINE='#196782'
ALTERNATE='#d7602b'
ALL='#16876d'


def xy(token):
    token=np.asarray(token)
    cell=np.where(token<0,-token-1,token//64)
    return np.column_stack((cell%256+np.where(token<0,0,(token%8-3.5)/8),
                            cell//256+np.where(token<0,0,(token%64//8-3.5)/8)))


def segments(tokens):
    coords=xy(tokens)
    use=(coords[:,0]<127.5)
    lines=np.stack((coords[:-1],coords[1:]),axis=1)
    on=use[:-1]==use[1:]
    assert np.all(np.abs(lines[on,0]-lines[on,1])<=1.)
    if not np.all(on):
        # Extend each side to its own edge. A chart cut has two true incident faces.
        pair=lines[~on]
        pieces=[]
        for a,b in pair:
            for v in [a,b]:
                x,y=v
                edge=min((-.5,127.5) if x<127.5 else (127.5,255.5),key=lambda k:abs(x-k))
                border=min((-.5,127.5),key=lambda k:abs(y-k))
                limit=(edge,y) if abs(x-edge)<=abs(y-border) else (x,border)
                pieces.append([v,limit])
        return np.concatenate((lines[on],np.asarray(pieces)))
    return lines


def views(out):
    rows=[]
    for r in read(E/'axis-routes.json'):
        seed=r['seed']
        family=next(a for a in read(E/'axis-reach.json') if a['i']==r['i'])
        same=out/family['mode']/'bound'
        m=received(same,seed,'routes',r['sha'])
        v=received(same,seed,'prices',r['source'])
        assert m['origin']==family['origin'] and m['terminals']==v['ends']
        z=read_solid(out,seed)[1]['z']
        rows.append((seed,z,m,v,r))
    return rows


def maps(views):
    fig=page('Физические пути и сезонные ограничения',
        'Точки обозначают все береговые ядра. Кружки выделяют десять стратегических опор каждого мира.',1)
    for j,(s,z,m,v,r) in enumerate(views):
        top=.477-.372*(j//2)
        left=.045+.47*(j%2)
        title=f'{s}    ·    {len(v["cores"])} ядер    ·    {r["interrupted"]} сезонных линий из {r["count"]}'
        q,ax=map_area(fig,left,top,.415,z,z>0,title,cmap=ListedColormap(['#e6f1f6','#dfdfc7']))
        ax.collections[-1].set_linewidth(.22)
        for x in sorted(m['routes'],key=lambda r:-r['steps']):
            intermittent=x['steps']<m['ticks']
            ax.add_collection(LineCollection(segments(x['tokens']),color=ALTERNATE if intermittent else LINE,
                                            linewidths=.65 if intermittent else .48,alpha=.9 if intermittent else .67))
        xy0=xy([k['token'] for k in v['cores']])
        ax.scatter(*xy0.T,s=4,c=INK,linewidths=0)
        xy0=xy([k['token'] for k in v['ends']])
        ax.scatter(*xy0.T,s=31,c='white',edgecolors=INK,linewidths=1.2,zorder=7)
        ax.axvline(127.5,color=INK,lw=.4,ls=':')
        ax.set(xlim=(-.5,255.5),ylim=(127.5,-.5))
    fig.text(.045,.058,'●  Открыто весь год',color=LINE,size=10,weight='bold')
    fig.text(.255,.058,'●  Есть закрытые периоды',color=ALTERNATE,size=10,weight='bold')
    fig.text(.548,.058,'Внешние края соединены с краями второго полушария.',color=INK,size=9.4)
    return fig


def windows(views):
    fig=page('Окна движения по выбранной линии и по всей сети',
       'Сверху вниз идут все 45 пар в порядке расчёта. Один шаг требует одновременного открытия всей линии.',2)
    for j,(seed,z,m,v,r) in enumerate(views):
        x=.045+.469*(j%2)
        y=.485-.356*(j//2)
        ax=fig.add_axes([x,y,.421,.274])
        count=len(m['routes'])
        heat=np.zeros((count,m['ticks']),int)
        for row,route in enumerate(m['routes']):
            for state,key in enumerate(('reachable','window'),start=1):
                for a,b in route[key]['windows']:
                    assert np.all(heat[row,a:b]==state-1)
                    heat[row,a:b]=state
            assert (heat[row]==2).sum()==route['steps']
        lost=(heat==1).sum(1)
        i=int(lost.argmax())
        ax.imshow(heat,cmap=ListedColormap(['#e2e7e9',ALTERNATE,LINE]),aspect='auto',vmin=0,vmax=2,
                  interpolation='nearest',extent=(0,360,count+.5,.5))
        for q in [90,180,270]:
            ax.axvline(q,c='white',lw=.75,alpha=.65)
        ax.set_xticks([0,90,180,270,360])
        ax.set_yticks([1,15,30,45])
        ax.tick_params(labelsize=8,colors=INK)
        label=f'{seed}   ·   № {i+1}    + {360*lost[i]/m["ticks"]:.1f} сут. при смене пути'.replace('.',',')
        label=label.replace('сут,','сут.')
        ax.set_title(label,loc='left',size=10.3,color=INK,pad=8,weight='bold')
    for x,c,t in [(.045,LINE,'Основная линия'),(.281,ALTERNATE,'Только обход'),(.485,'#677986','Нет пути')]:
        fig.text(x,.054,'●  '+t,color=c,size=10,weight='bold')
    fig.text(.65,.054,'Указана наибольшая прибавка в каждом мире.',size=9,color=INK)
    return fig


if __name__=='__main__':
    data=views(Path(sys.argv[1]))
    with PdfPages(E.parent/'paths.pdf',metadata={'CreationDate':None,'ModDate':None}) as doc:
        for chart in (maps(data),windows(data)):
            doc.savefig(chart,dpi=180)
            plt.close(chart)
