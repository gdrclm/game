"""Measured discontinuity and length-only route sensitivity on the preserved charts."""
from pathlib import Path
import numpy as np
from hashlib import sha256
import sys
import json
from transit_plot import page,map_area,scale,E,read,plt,PdfPages,INK,BLUE,HOT
from coast_metric import coordinates,arc,xyz
from bearing_source import read_solid,unpack,content,KM,Planet
from regional_bearing import gradient
from proof4 import fingerprint


def address(keys):
    return [np.where(keys<0,(-1-keys)%256,u) if j==0 else np.where(keys<0,(-1-keys)//256,u)
            for j,u in enumerate(coordinates(np.maximum(keys,0)))]


def trail(out,case,origin,key):
    s=case['seed']
    b=out/'sill-2-16-1'/'bound'
    name=case[origin]['method']
    file=b/f'{s}-paths-{name}'
    raw=Path(str(file)+'.json').read_bytes()
    path=unpack(str(file)+'.npz')
    info=json.loads(raw)
    assert sha256(raw).hexdigest()==case[origin]['sha'] and info['paths']==content(path)
    assert fingerprint(info['physical'])==case[origin]['input'] and info['origin']==case['origin']
    bodies=case['maxChangeKm']['bodies']
    u=info['physical']
    target={p['hub']:p['body'] for p in u['ports']}
    routes=[r for r in info['plans'] if sorted([target[r['fromEndpointId']],target[r['toEndpointId']]])==bodies]
    assert len(routes)==1 and routes[0]['km']==case['maxChangeKm'][key]
    r=routes[0]
    lookup={h['id']:h for h in u['physical']}
    line=[]
    for src,id_ in zip(r['nodePathIds'][:-1],r['edgePathIds'],strict=True):
        edge=lookup[id_]
        route=path[id_] if edge['a']==src else path[id_][::-1]
        if line:
            assert line[-1]==route[0]
            line.extend(route[1:].tolist())
        else:
            line.extend(route.tolist())
    x,y=address(np.array(line))
    points=xyz(x,y)
    assert np.isclose(arc(points[:-1],points[1:]).sum()/1.e3,r['km'],rtol=1.e-12)
    return x,y,r,np.asarray([v['cell'][0] for v in u['ports']])


def routes(out,cases):
    fig=page('Одни берега, разные выбранные пути',
        'Самое большое изменение длины у общей пары тел в каждом опыте   •   Цветная линия следует по реальным адресам',2)
    for i,case in enumerate(cases):
        s=case['seed']
        z=read_solid(out,s)[1]['z']*KM
        for j,(source,key,col,label) in enumerate((('initial','original',HOT,'Уклон двух подъячеек'),
                                                    ('resolved','new',BLUE,'Уклон исходной пары'))):
            x,y,r,ports=trail(out,case,source,key)
            _,ax=map_area(fig,.045+.47*j,.477-.403*i,.414,z,z,
              f'{s}   ·   {label}   ·   {r["km"]:,.0f} км'.replace(',',' '),cmap='BrBG_r',vmin=-5,vmax=5,alpha=.55)
            split=np.where((abs(np.diff(x))>1.1)|(abs(np.diff(y))>1.1))[0]+1
            for u,v in zip(np.split(x,split),np.split(y,split),strict=True):
                ax.plot(u,v,c=col,lw=2.2)
            ax.scatter(*address(ports),s=16,facecolors='none',edgecolors=INK,lw=.8)
            ax.scatter(x[[0,-1]],y[[0,-1]],s=45,c=col,edgecolors='white',linewidth=.75,clip_on=False)
            ax.set_xlim(-.5,255.5)
            ax.set_ylim(127.5,-.5)
    fig.text(.045,.03,'Кольца обозначают отобранные высадки. Точки показывают концы пути. На стыках карт линии обрываются только на рисунке.',size=9.4,color=INK)
    return fig


def result(out,p,case):
    s=case['seed']
    m,x=read_solid(out,s)
    assert fingerprint(m)==case['surface']
    g=gradient(p,x['z'],8,'both')
    ex=case['extreme']
    ax,ay=coordinates(np.asarray(ex['tokens']))
    ia,ib=ex['parents']
    t=np.arange(8)/8+.0625
    def profile(c,dx,dy):
        return KM*(x['z'][c]+g[0][c]*dx+g[1][c]*dy)
    inc=round(float(ax[1]-ax[0])*8)
    side=round(float(ay[1]-ay[0])*8)
    assert abs(inc)+abs(side)==1 and ia+inc+256*side==ib
    y0=profile(ia,ax[0]-ia%256+inc*(t-15/16),ay[0]-ia//256+side*(t-15/16))
    y1=profile(ib,ax[1]-ib%256+inc*(t-1/16),ay[1]-ib//256+side*(t-1/16))
    assert np.isclose(y0[-1],ex['landKm']) and np.isclose(y1[0],-ex['depthKm'])
    return t,y0,y1


def diagnostic(out,items):
    p=Planet()
    fig=page('Почему уклон растёт при уточнении',
             'Вертикальный профиль у самой крутой измеренной пары слева   •   Влияние шага по всей береговой линии справа',1)
    for i,r in enumerate(items[:2]):
        y=.506-.39*i
        ax=fig.add_axes([.09,y,.354,.258])
        b=fig.add_axes([.567,y,.35,.258])
        t,v,w=result(out,p,r)
        ax.axhline(0,color='#8eaeb4',lw=.8)
        ax.axvline(0,color='#a5aaaa',ls='--',lw=1.)
        ax.plot(t-1,v,'o-',color=HOT,ms=4)
        ax.plot(t,w,'o-',color=BLUE,ms=4)
        ax.plot([t[-1]-1,t[0]],[v[-1],w[0]],'--',color=INK,lw=1.1)
        ax.set_ylim(-5,5)
        ax.set_title(f"{r['seed']}   ·   Скачок на грани {r['extreme']['jumpKm']:.2f} км",color=INK,loc='left',size=11,weight='bold')
        ax.set_xlabel('Расстояние от грани в долях крупной ячейки',size=9)
        ax.set_ylabel('Высота, км',size=9)
        n=[4,8,16,32,64]
        b.plot(np.arange(5),[r['resampled'][str(k)]['slope']['mean'] for k in n],color=HOT,marker='o',ms=4,label='Два ближних центра')
        b.axhline(r['all']['parent']['mean'],color=BLUE,lw=2,label='Исходная пара')
        b.set_title('Средний уклон с весом длины берега',color=INK,loc='left',size=11,weight='bold')
        b.set_xlabel('Число подъячеек вдоль одной стороны',size=9)
        b.set_ylabel('Перепад / расстояние',size=9)
        b.set_xticks(np.arange(5),labels=list(map(str,n)))
        b.set_ylim(-.085,2.52)
        b.legend(loc='upper left',frameon=False,fontsize=9)
        for q in (ax,b):
            q.tick_params(labelsize=8,colors=INK)
            q.spines[['top','right']].set_visible(False)
            q.grid(axis='y',color='#d9e3e7',lw=.5)
    fig.text(.045,.025,'На всех двенадцати поверхностях разрыв односторонних профилей даёт 97,63–98,11% взвешенного перепада при делении 8 × 8.',size=9.4,color=INK)
    return fig


if __name__=='__main__':
    out=Path(sys.argv[1])
    with PdfPages(E.parent/'bearing.pdf',metadata={'CreationDate':None,'ModDate':None}) as doc:
        for chart in [diagnostic(out,read(E/'regional-bearing.json')['worlds']),routes(out,read(E/'bearing-paths.json'))]:
            doc.savefig(chart,dpi=160)
            plt.close(chart)
