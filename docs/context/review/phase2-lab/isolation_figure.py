from pathlib import Path
import numpy as np
from transit_plot import page,plt,PdfPages,E,read,INK,BLUE,HOT
from coast_physics import received
import sys


def plot(pdf,root,x,y,j):
    q=x['groups']
    vals=np.array(x['values'])
    a=y['summary']
    raw=root/'coupled-2-16-1-ticks'/'bound'
    doc=received(raw,x['seed'],'isolation',x['sha'])
    chart=next(r for r in read(E/'approach-loss.json') if r['i']==x['i'])
    m=received(raw,x['seed'],'lanes',chart['sha'])
    land=np.array(m['sign']).reshape(128,256)>0
    z=read(raw/f"{x['seed']}-supply-keys.json")
    hubs=np.isin(np.arange(len(vals)),z['main'])
    loc=vals[:,0].astype(int)
    fig=page(f"Доступность материковых ядер  ·  {x['seed']}",
         f"{q['cores']} центров   /   {a['always']} доступны весь год   /   {a['switches']} меняют цель   /   {q['qualified']} прошли критерий зоны",j)
    for k,(data,label) in enumerate(((1-vals[:,6]/a['times'],'Доля времени без связи с ядром'),
                    (vals[:,1]-vals[:,9],'Годовая цена минус цена лучшего окна'))):
        x0=.05+.466*k
        ax=fig.add_axes([x0,.444,.435,.335])
        ax.imshow(land,interpolation='nearest',cmap=plt.matplotlib.colors.ListedColormap(['#d6ecf5','#eceae2']))
        p=ax.scatter(loc%256,loc//256,c=data,s=30,cmap='magma_r',vmin=0,vmax=1,ec='#515e63',lw=.45)
        ax.scatter(loc[hubs]%256,loc[hubs]//256,marker='*',color='#0e6558',ec='white',s=112,lw=.6)
        ax.set_title(label,color=INK,size=11,loc='left',pad=8,weight='bold')
        ax.set(xticks=[],yticks=[],xlim=(-.5,255.5),ylim=(127.5,-.5))
        ax.spines[:].set_visible(False)
        cb=fig.colorbar(p,cax=fig.add_axes([x0,.406,.435,.012]),orientation='horizontal')
        cb.ax.tick_params(labelsize=8,colors=INK)
    ax=fig.add_axes([.055,.129,.582,.19])
    # Show real example, without replacing an inaccessible interval by a costly trip.
    choices=[(len(v['targets']),1-v['clock']['steps']/a['times'],k) for k,v in enumerate(doc['delivery'])]
    _,_,k=max(choices)
    src=read(raw/f"{x['seed']}-supply.json")['primary'][k]
    cols=['#127a70','#bb5631','#684299','#2f648a']
    for v in src['options']:
        active=[(a,b-a) for a,b in v['use']['windows']]
        ax.broken_barh(active,(z['main'].index(v['goal'])-.3,.6),facecolors=cols[z['main'].index(v['goal'])])
    ax.set_title(f"Центр {k}  ·  выбранная цель по времени",size=11,color=INK,loc='left',weight='bold')
    ax.set_yticks(range(len(cols[:len(z['main'])])),[str(a) for a in z['main']])
    ax.set_ylim(-.5,len(z['main'])-.5)
    ax.set_xlim(0,a['times'])
    ax.set_xticks(np.arange(5)*a['times']/4,['0','90','180','270','360 дней'])
    ax.tick_params(labelsize=9,colors=INK)
    ax.set_facecolor('#f0f3f5')
    ax.spines[:].set_visible(False)
    fig.text(.678,.295,'Исключение одного ядра',color=BLUE,size=11,weight='bold')
    fig.text(.678,.246,f"Центров со сменой цели     {x['core']['changed']}",size=10,color=INK)
    fig.text(.678,.208,f"Рост цены, в среднем            {x['core']['difference']:.3f}".replace('.',','),size=10,color=INK)
    fig.text(.678,.17,f"Потерянных окон¹                 {x['core']['lost']}",size=10,color=INK)
    fig.text(.05,.049,'Звёзды обозначают материковые ядра. Пробелы внизу означают отсутствие пути. ¹ Подсчёт по парам «центр, шаг».',color=BLUE,size=9.6)
    pdf.savefig(fig)
    plt.close(fig)


if __name__=='__main__':
    with PdfPages(E.parent/'isolation.pdf',metadata={'CreationDate':None,'ModDate':None}) as pdf:
        for j,(x,y) in enumerate(zip(read(E/'isolation-checks.json'),read(E/'supply-search.json'),strict=True),1):
            plot(pdf,Path(sys.argv[1]),x,y,j)
