"""Coordinates of saved paths, no redrawing or interpolation of the coast."""
from pathlib import Path
import sys
import numpy as np
from matplotlib.colors import ListedColormap
from transit_plot import page,plt,PdfPages,E,read,unpack,HOT,BLUE,INK,LIGHT
from marine_links import parent
from approach_verify import row
from ledger5 import content
from proof4 import fingerprint


def coords(tokens):
    t=np.array(tokens)
    a=parent(t)
    return (a%256+np.where(t<0,0,(t%8-3.5)/8),
            a//256+np.where(t<0,0,(t%64//8-3.5)/8))


def walk(out):
    [b]=read(E/'bypass.json')
    s=b['seed']
    a=unpack(out/f'{s}-motion.npz')
    receipt=read(out/f'{s}-motion.json')
    assert content(a)==receipt['fields'] and fingerprint(receipt)==row('motion',s)['receipt']
    [r]=b['proof']
    short=b['initial']
    alt=r['shortestAtStep']
    assert r['active']['count']==len(a['window']) and b['same']==r['active']
    fig=page('Два пути между одними высадками',
        f'Мир {s}   ·   Острова {short["a"]} и {short["b"]}   ·   Береговые грани {b["ports"][0]} и {b["ports"][1]}   ·   Третий год, 360 суток',1)
    for k,j in enumerate((r['step'],b['control'][0]['step'])):
        left=.045+.47*k
        ax=fig.add_axes([left,.418,.439,.351])
        mask=np.unpackbits(a['window'][j],bitorder='little')
        colors=ListedColormap(['#d0dbe0','#a4d6e5','#d7bb8a'])
        bg=np.where(a['sea']<0,2,mask)
        ax.imshow(bg.reshape(128,256),cmap=colors,vmin=0,vmax=2,interpolation='nearest')
        ax.set_xlim(91.5,103.5)
        ax.set_ylim(24.4,18.05)
        for trace,c,style in [(alt,BLUE,'-'),(short,HOT,'--')]:
            x,y=coords(trace['path'])
            ax.plot(x,y,style,lw=2.3,color=c)
            ax.scatter(x[1:-1],y[1:-1],s=7,c=c,zorder=4)
        ax.scatter(x[[0,-1]],y[[0,-1]],marker='o',color=INK,edgecolor='white',s=49,zorder=6)
        for x0,y0,u in [(x[0],y[0],short['a']),(x[-1],y[-1],short['b'])]:
            ax.text(x0,y0-.28 if y0<20 else y0+.54,str(u),size=9,ha='center',color=INK,weight='bold')
        ax.set_title(f'Шаг {j}   /   '+('Доступен обход' if k==0 else 'Доступны обе линии'),loc='left',size=12,color=INK,pad=11)
        ax.set_xticks(np.arange(92,104,2))
        ax.set_yticks(np.arange(19,25))
        ax.tick_params(labelsize=8,colors=INK)
        for spine in ax.spines.values():
            spine.set_color('#cedadb')
    fig.text(.045,.375,'Голубой — открытая вода. Серый — вода без прохода. Охра — суша. Точки показывают центры адресов на сетке двух масштабов.',color=INK,size=10)
    ax=fig.add_axes([.266,.203,.677,.124])
    for n,(w,col,label) in enumerate([(b['direct'],HOT,'Короткая линия'),(r['active'],BLUE,'Измеренный обход')]):
        for a1,b1 in w['intervals']:
            dx=360/len(a['window'])
            ax.barh(1-n,(b1-a1)*dx,left=a1*dx,height=.49,color=col)
        path=[short,alt][n]
        fig.text(.045,.289-.062*n,f'{label}   {path["km"]:.2f} км'.replace('.',','),color=col,size=10,weight='bold')
    ax.set_ylim(-.5,1.5)
    ax.set_xlim(0,360)
    ax.set_xticks(np.arange(0,361,30))
    ax.set_yticks([])
    ax.tick_params(labelsize=9,colors=INK)
    for spine in ax.spines.values():spine.set_visible(False)
    difference=format(alt['km']-short['km'],'.2f').replace('.',',')
    fig.text(.045,.105,f'Обход длиннее на {difference} км. Он покрывает все {b["missed"]} шагов разрыва короткой линии.',
             size=13,weight='bold',color=INK)
    fig.text(.045,.061,'Открытые ячейки подтверждают пространственную связность в данный момент. Для длительности перехода нужны отдельные данные.',color=INK,size=10)
    return fig


def overview():
    data=read(E/'group-service.json')
    fig=page('Когда расходятся локальные и стратегические связи',
        'Десять сохранённых миров   ·   Каждая группа островов выделена в пределах одной акватории',2)
    bars=fig.add_axes([.14,.278,.524,.489])
    y=np.arange(len(data))[::-1]
    ids=[str(v['seed']) for v in data]
    ax=bars
    ax.barh(y,[t['groups'] for t in data],color='#c4d7da',height=.6)
    ax.barh(y,[t['allYear'] for t in data],color='#14746f',height=.6)
    ax.set_yticks(y,labels=ids)
    ax.set_xlim(0,max(t['groups'] for t in data)*1.06)
    ax.set_ylim(-.5,9.5)
    ax.tick_params(labelsize=10,colors=INK,length=0,pad=6)
    ax.xaxis.grid(True,alpha=.3)
    for spine in ax.spines.values():
        spine.set_visible(False)
    for k,(column,title) in enumerate([('groups','Всего'),('noMacro','Вне сети¹'),('sometimesClosed','Разрыв²')]):
        x=.718+.093*k
        fig.text(x,.79,title,ha='center',weight='bold',color=BLUE,size=10)
        for j,t in enumerate(data):
            fig.text(x,.736-.0489*j,str(t[column]),ha='center',size=10.4,color=INK)
    fig.text(.045,.177,'Тёмная часть — все пары доступны круглый год. Светлая часть — доступность хотя бы одной пары прерывалась.',color='#14746f',size=11,weight='bold')
    fig.text(.045,.119,'¹ У группы нет действующего маршрута в расширенной стратегической выборке. Локальные линии остаются измеримыми.',color=INK,size=10)
    fig.text(.045,.077,'² Есть моменты без связи между любыми двумя членами группы. В другое время каждая из 219 групп даёт одновременные связи всех пар.',color=INK,size=10)
    return fig


if __name__=='__main__':
    with PdfPages(E.parent/'pairs.pdf',metadata={'CreationDate':None,'ModDate':None}) as doc:
        for fig in (walk(Path(sys.argv[1])),overview()):
            doc.savefig(fig)
            plt.close(fig)
