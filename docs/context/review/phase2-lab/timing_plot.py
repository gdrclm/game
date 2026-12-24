"""Visual check from frozen diagnostics. No rerun or selection of a favourable sample."""
from pathlib import Path
import numpy as np
import json
import sys
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

HERE=Path(__file__).parent
def read(p):
    return json.loads(p.read_bytes())

def draw(out):
    observed='#15324a'
    modeled='#00766c'
    alt='#bf501c'
    ink='#172e3e'
    plt.rcParams.update({'font.size':10,'text.color':ink,'axes.labelcolor':ink,'axes.spines.top':False,
        'axes.spines.right':False,'axes.edgecolor':'#c3d1db','axes.titleweight':'bold',
        'axes.titlelocation':'left','xtick.color':ink,'ytick.color':ink})
    fig=plt.figure(figsize=(11.7,8.27))
    fig.text(.06,.918,'Место и время природной нагрузки',fontsize=22,weight='bold')
    fig.text(.06,.875,'01    Вода на пересечениях бассейнов и климатических областей',fontsize=14,weight='bold')
    s=2027808484
    a=read(out/f'{s}-cadence.json')
    b=read(out/f'{s}-terrestrial.json')
    ax=fig.add_axes([.08,.56,.37,.242])
    ax.set_title('Одна и та же годовая сумма',pad=10)
    r=next(t for t in a if t['id']=='band_0')
    j=next(t for t in b if t['id']==r['id'])
    assert r['x']==j['permanent']['x']
    x=np.array(r['x'])
    ax.plot(range(1,5),x,'o-',label='Измеренная нагрузка',color=observed,lw=2)
    ax.plot(range(1,5),x[[0,2,1,3]],'x--',label='Обмен II и III четвертей',color=alt,lw=2)
    ax.set_xticks(range(1,5),['I','II','III','IV'])
    ax.set_ylim(0,1)
    ax.legend(frameon=False,loc='lower right',fontsize=9)
    ax.set_ylabel('Водная составляющая')
    ax.text(0,-.24,'2027808484 · band_0 · одномерная нагрузка 0–1',transform=ax.transAxes,fontsize=9)
    ax=fig.add_axes([.56,.56,.375,.242])
    ax.set_title('Где применимо наземное измерение',pad=10)
    src=read(HERE/'evidence'/'dry.json')
    y=np.arange(10)
    offset=np.zeros(10)
    vals=np.array([[r[k] for k in ('full','lakeOnly','marine')]for r in src])
    for column,color in zip(vals.T,[modeled,'#6da4c9',observed],strict=True):
        ax.barh(y,column,left=offset,color=color)
        offset+=column
    ax.set_yticks(y,[f"{r['seed']}" for r in src],fontsize=8)
    ax.invert_yaxis()
    ax.set_xlabel('Области  ·  суша  /  озёра  /  море  (слева направо)',fontsize=9)
    fig.text(.06,.432,'02    Ветер над открытой водой · отложенный 2018 год',fontsize=14,weight='bold')
    tests=read(HERE/'evidence'/'wind-holdout.json')['tests']
    labels=['Знакомый сектор','Отдельный сектор']
    axes=[fig.add_axes([.08+i*.306,.147,.238,.211]) for i in range(3)]
    for i,(ax,key,title) in enumerate(zip(axes,['gale','gale','storm'],
                        ['17,2 м/с · длительность, ч','17,2 м/с · сосед восточнее','24,5 м/с · сосед восточнее'],strict=True)):
        for t,(name,c) in enumerate(zip(['observed','both','independent'],[observed,modeled,alt],strict=True)):
            data=[a['scores'][name][key] for a in tests.values()]
            v=[a['hoursPerComplete'] if i==0 else a['companion']['east1']['fraction'] for a in data]
            ax.bar(np.arange(2)+(t-1)*.25,v,width=.235,color=c)
        ax.set_xticks(range(2),labels,fontsize=8)
        ax.set_title(title,pad=10,fontsize=10)
        ax.set_ylim(0,12 if i==0 else .7)
    fig.legend([Line2D([],[],color=c,lw=6) for c in (observed,modeled,alt)],
        ['ERA5','Общие ранги W3','Независимые ранги'],frameon=False,ncol=3,loc='lower left',bbox_to_anchor=(.064,.066))
    fig.text(.079,.042,'Перекрытие превышений у соседей от 0 до 1. Редкие штормы остаются неопределёнными. Ветер не равен закрытию маршрута.',fontsize=9)
    fig.savefig(HERE/'timing.pdf',metadata={'CreationDate':None,'ModDate':None})
    fig.savefig(out/'timing.png',dpi=92)
    plt.close(fig)

if __name__=='__main__':
    draw(Path(sys.argv[1]))
