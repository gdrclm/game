"""Terminal and nonterminal dry sectors. Exact addresses on the two hemisphere charts."""
import sys
from pathlib import Path
import numpy as np
from matplotlib.colors import ListedColormap
from transit_plot import E,read,INK,HOT,BLUE,page,map_area,PdfPages,plt
from route_state import received
from ground import read_solid

WATER='#e4f0f3'
INLAND='#a14621'
WET='#4884ac'
DRY='#e2d3a6'
COAST='#166850'


def views(out):
    proof=read(E/'strategy-support.json')['worlds']
    records=read(E/'strategy-land.json')['worlds']
    data=[]
    for p,r in zip(proof,records,strict=True):
        seed=p['seed']
        obs=received(out/r['mode']/'bound',seed,'mainland',p['evidence'])
        assert p['evidence']==r['sha'] and seed==r['seed']==obs['seed']
        z=read_solid(out,seed)[1]['z'].ravel()
        v=(z>0).astype(int)
        f=obs['fields']
        assert np.all(v[f['allCells']])
        v[f['flooded']]=2
        v[f['cells']]=3
        v[np.array(f['cells'])[np.asarray(f['coast'],bool)]]=4
        points=[a['access'] for a in obs['sectors']if not a['bank']]
        assert len(points)==p['falseCoasts'] and np.all(v[points]==3)
        data.append((seed,z,v,points,p['diagnostics']))
    return data


def maps(data):
    fig=page('Внешний берег и внутреннее затопление',
        'Снимок последнего шага года. Кольцо отмечает сухой участок материка без выхода к морю.',1)
    for j,(s,z,v,points,d) in enumerate(data):
        bottom=.478-.369*(j//2)
        left=.045+.47*(j%2)
        title=f'{s}    ·    внутри {len(points)}    ·    затоплено {(v==2).sum()} клеток'
        _,ax=map_area(fig,left,bottom,.414,z,v,title,cmap=ListedColormap([WATER,'#f4f4f3',WET,DRY,COAST]),
                      vmin=0,vmax=4)
        ax.collections[-1].set_linewidth(.2)
        xy=np.array(points)
        ax.scatter(xy%256,xy//256,s=60,linewidths=1.4,edgecolors=INLAND,facecolors='none')
        ax.axvline(127.5,color=INK,lw=.4,ls=':')
        ax.set(xlim=(-.5,255.5),ylim=(127.5,-.5))
    for x,c,t in [(.045,COAST,'Морской берег'),(.22,WET,'Вода на материке'),(.423,'#876a1b','Сухая часть')]:
        fig.text(x,.058,'●  '+t,color=c,size=10,weight='bold')
    fig.text(.587,.058,'Острова белые. Масштаб колец условный.',size=9.6,color=INK)
    return fig


def balance(data):
    fig=page('Как вес участка влияет на оценку материка',
        'Один и тот же расчёт участков. Меняется только способ усреднения. Каждая строка соответствует одному материку.',2)
    entries=[(s,r)for s,_,_,_,rows in data for r in rows]
    labels=[str(s)+'   /   '+str(r['body']) for s,r in entries]
    for base,key,two,name in [(.232,'core','coreByArea','Потенциал ядра'),(.575,'periphery','peripheryByArea','Фрагментация')]:
        ax=fig.add_axes([base,.174,.298,.59])
        for j,(_,r) in enumerate(entries):
            if j%2==0:
                ax.axhspan(j-.5,j+.5,facecolor='#f3f6f7',ec='none')
            lo,hi=r[key],r[two]
            ax.plot([lo,hi],[j,j],lw=1.8,color='#a3bbc3')
            ax.scatter([lo],[j],s=49,facecolor='white',edgecolor=HOT,lw=1.4,zorder=3)
            ax.scatter([hi],[j],s=21,facecolor=BLUE,edgecolor='none',zorder=4)
        ax.set(xlim=(0,1),ylim=(len(entries)-.5,-.5))
        ax.set_xticks(np.arange(6)*.2,labels=['0','0,2','0,4','0,6','0,8','1'])
        ax.set_yticks(range(len(labels)),labels=labels if base<.5 else ['']*len(labels))
        ax.tick_params(labelsize=9,colors=INK,length=0,pad=9)
        for sp in ax.spines.values():
            sp.set_visible(False)
        ax.grid(axis='x',alpha=.15)
        ax.set_title(name,loc='left',size=11,color=INK,weight='bold',pad=10)
    fig.text(.047,.779,'Мир   /   тело',size=10,weight='bold',color=INK)
    fig.text(.943,.779,'1 кл. / все¹',size=9.7,ha='right',weight='bold',color=INK)
    for j,(_,r) in enumerate(entries):
        fig.text(.937,.174+.59*(11.5-j)/12,f"{r['small']} / {r['sectors']}",size=9.4,ha='right',va='center',color=INK)
    fig.text(.045,.066,'○  Равный вес участков',color=HOT,size=10,weight='bold')
    fig.text(.301,.066,'●  По сухой площади',color=BLUE,size=10,weight='bold')
    fig.text(.564,.066,'¹  Одноклеточные участки и общее число участков.',color=INK,size=9.6)
    return fig


if __name__=='__main__':
    data=views(Path(sys.argv[1]))
    with PdfPages(E.parent/'mainland-support.pdf',metadata={'CreationDate':None,'ModDate':None}) as doc:
        for chart in (maps(data),balance(data)):
            doc.savefig(chart,dpi=180)
            plt.close(chart)
