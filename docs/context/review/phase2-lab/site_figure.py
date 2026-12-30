"""Side-by-side raw support. Area, not relevance, sets pixel size."""
from pathlib import Path
import numpy as np
from transit_plot import page,plt,PdfPages,E,read,INK,BLUE,HOT
from coast_physics import received
import sys


def plot(pdf,root,x,y,j):
    seed=x['seed']
    assert x['sha']==y['source'] and x['seed']==y['seed']
    raw=root/x['mode']/'bound'
    doc=received(raw,seed,'site',x['sha'])
    verify=received(raw,seed,'site-profiles',y['sha'])
    d={k:np.asarray(v)for k,v in doc['data'].items()}
    site=np.array(doc['cells'])
    dry=d['dry'].sum(1)
    ct=d['locallyBacked'].sum(1)
    film=d['film']
    D=d['opportunity']
    keep=(d['flooded']==0)&(D>0)
    response=np.divide(film,D,out=np.zeros_like(film),where=keep)
    def div(num,den):
        return np.divide(num,den,out=np.full(len(num),np.nan),where=den>0)
    rates=div((film*keep).sum(1),(D*keep).sum(1))
    u=y['summary']
    fig=page(f'Вода на месте  ·  {seed}',f"{x['land']:,} адресов суши    /    {x['basins']:,} водосборов    /    {x['centers']} береговых центров    /    {u['inland']} внутренних участков без пути к ним".replace(',',' '),j)
    for k,(data,label) in enumerate(((div(ct,dry),'Доля местного доступа при сухой поверхности'),
          (rates,'Обмен с поверхностью при наличии дефицита пара'))):
        x0=.05+.466*k
        ax=fig.add_axes([x0,.444,.435,.335])
        image=np.full((256*128,4),plt.matplotlib.colors.to_rgba('#dce7ee'))
        cmap=plt.get_cmap('viridis').copy()
        cmap.set_bad('#b5a28a')
        image[site]=cmap(data)
        ax.imshow(image.reshape(128,256,4),interpolation='nearest')
        ax.set_title(label,color=INK,size=10,loc='left',pad=8,weight='bold')
        ax.set(xticks=[],yticks=[])
        ax.spines[:].set_visible(False)
        cb=fig.colorbar(plt.cm.ScalarMappable(plt.Normalize(0,1),cmap),cax=fig.add_axes([x0,.409,.435,.012]),orientation='horizontal')
        cb.ax.tick_params(labelsize=8,colors=INK)
    a=max(y['result'],key=lambda t:abs(t['change']))
    v=verify['sectors'][a['j']]
    assert v['id']==a['id'] and v['all']['observed']==a['observed']
    fig.text(.05,.330,'■  Бежевым показаны места без наблюдения по условию карты. Голубым — море. Лёд и снег не заменяют жидкую воду.',size=9.7,color=INK)
    ax=fig.add_axes([.066,.118,.41,.145])
    # Phase shift is an explicit observation counterfactual, with neither drift nor rerouting.
    idx=np.arange(4)
    q=v['quarters']
    for off,key,col in [(-.22,'contact',BLUE),(0,'observed','#238770')]:
        val=[z[key]for z in q]
        assert None not in val
        ax.bar(idx+off,val,.2,color=col)
    origins=received(raw,seed,'origins',x['sectors'])
    ids=origins['cores'][a['j']]['cells']
    ix=np.searchsorted(site,ids)
    assert np.array_equal(site[ix],ids)
    moved=(np.roll(d['locallyBacked'][ix],-1,axis=1)*response[ix]).mean(0)/x['steps']
    assert abs(moved.mean()-a['observed']-a['change'])<1.e-12
    ax.bar(idx+.22,moved,.2,color=HOT)
    ax.set_xticks(idx,('I','II','III','IV'))
    ax.set_ylim(0,1.08)
    ax.set_yticks([0.,.5,1.])
    ax.spines[:].set_visible(False)
    ax.tick_params(length=0,colors=INK,labelsize=9)
    ax.set_axisbelow(True)
    ax.grid(axis='y',c='#dfe6e9')
    ax.set_title(f"Сектор с наибольшим сдвигом   ·   центр {a['cell']}",color=INK,loc='left',size=10,weight='bold')
    fig.text(.51,.25,'■  Доступ по местной ячейке в открытое время',size=10,color=BLUE)
    fig.text(.51,.202,'■  Контакт с учётом обмена за ту же четверть',size=10,color='#238770')
    fig.text(.51,.154,'■  Если перенести контакт из следующей четверти',size=10,color=HOT)
    fig.text(.51,.100,f"Годовая оценка меняется с {a['observed']:.4f} до {a['observed']+a['change']:.4f}.".replace('.',',',2),color=INK,size=10,weight='bold')
    fig.text(.05,.044,'Совмещение за четверть не устанавливает момент испарения. Оценки не задают питьевое качество или пригодность для населения.',color=BLUE,size=9.6)
    pdf.savefig(fig)
    plt.close(fig)


if __name__=='__main__':
    with PdfPages(E.parent/'site-water.pdf',metadata={'CreationDate':None,'ModDate':None}) as pdf:
        for j,(x,y) in enumerate(zip(read(E/'site-resource.json'),read(E/'site-checks.json')['worlds'],strict=True),1):
            plot(pdf,Path(sys.argv[1]),x,y,j)
