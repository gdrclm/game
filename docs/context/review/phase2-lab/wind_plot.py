"""Climate, realization and geographic uncertainty at matching addresses."""
from pathlib import Path
import numpy as np
import sys
from transit_plot import page,plt,PdfPages,E,read,unpack,HOT,BLUE,INK,map_area,scale,LogNorm
from proof4 import fingerprint
from matplotlib.colors import PowerNorm
from wind_clock import align,content
from ledger5 import NAMES


def maps(root,version,item,number):
    s=item['seed']
    out=root/version['calendar']
    fig=page('Ветер над открытой и замёрзшей водой',f'Мир {s}   ·   Третий год   ·   Четыре разные величины в общих координатах',number)
    def get(key):
        return unpack(out/f'{s}-{key}.npz')
    m=read(out/f'{s}.json')
    assert item['physical']==fingerprint(m)==version['origin']
    z=get('terrain')['z']
    cells=np.flatnonzero(z<=0.)
    native=get('wind-load')
    assert content(native)==item['climate']
    wind=get('six-hour')
    assert content(wind)==item['weather']
    v=(wind['bins'][cells]+.5)*.1
    time=get('chronology')['tick'][:,NAMES.index('ocean')]
    n=item['n']
    clock=align(np.unpackbits(time,axis=1,bitorder='little').astype(bool)[:,cells],n)
    assert item['clock']==content(dict(visible=clock))
    gale=v>=17.2
    sea=gale.sum(1)*6.
    crossed=(clock*gale).sum(1)*6./n
    assert np.isclose(crossed.sum(),item['episodes'][0]['openHours'])
    def full(y):
        a=np.full(len(z),np.nan)
        a[cells]=y
        return a
    def panel(x,y,v,text,cmap,ticks,labels,**extra):
        a,_=map_area(fig,x,y,.416,z,full(v),text,cmap=cmap,**extra)
        scale(fig,a,x+.004,y-.026,.406,labels,ticks)
    peak=native['peak'][cells].mean((1,2))
    inc=native['offLeaf'][cells].mean((1,2))
    panel(.055,.476,peak,'Средний десятидневный пик напора, доля порогового','YlGnBu',
          [0,.1,.2,.3,.4,.5],['0','0,1','0,2','0,3','0,4','0,5'],vmin=0,vmax=.5)
    panel(.53,.476,inc,'За границами своей обучающей группы, доля времени','YlOrRd',
          [0,.25,.5,.75,1.],['0','¼','½','¾','1'],vmin=0,vmax=1)
    maximum=6.*np.ceil(sea.max()/6.)
    ticks=[0,maximum/16,maximum/4,maximum*9/16,maximum]
    labels=[f'{t:.1f}' for t in ticks]
    for j,(a,name) in enumerate([(sea,'При любой воде'),(crossed,'Только при открытой воде')]):
        panel(.055+.475*j,.078,a,name+'   ·   ветер ≥ 17,2 м/с, ч','PuBu',ticks,labels,norm=PowerNorm(.5,vmin=0,vmax=maximum))
    fig.text(.055,.009,'Внизу шкала квадратного корня, общая для пары. Ветер над открытой водой сам по себе не доказывает доступность порта.',size=9,color=HOT)
    return fig


def heldout():
    year=read(E/'wind-block-independent.json')[0]
    trial=read(E/'wind-law-independent.json')[0]
    fig=page('Что подтвердил независимый год', 'Реанализ ERA5 за 2017 год   ·   Первые 360 суток   ·   Сектор 270–360° не участвовал в обучении',3)
    x=.053
    fig.text(x,.77,'Климатическая оценка',size=14,weight='bold',color=INK)
    fig.text(.55,.77,'События в отложенном секторе',size=14,weight='bold',color=INK)
    for i,txt in enumerate(['Площадь','Реанализ','Модель','RMSE','r']):
        fig.text([x,.212,.303,.392,.464][i],.706,txt,size=10,color=BLUE,weight='bold')
    groups=year['sectors']
    for i,(name,group) in enumerate([('Всё море','sea'),('Сектор','sector'),('У берега','coast'),('Суша','land'),('Смешанная','mixed'),('Северный край',None)]):
        a=groups[group]['year'] if group else year['tails']['north']['sea']['year']
        color=INK if group else HOT
        y=.65-i*.059
        fig.text(x,y,name,size=10,color=color)
        for j,k in enumerate(['observed','model','rmse','correlation']):
            fig.text([.212,.303,.392,.464][j],y,f'{a[k]:.3f}',size=10,color=color)
    s=trial['measures']['sector']
    for j,k in enumerate(['Показатель','Реанализ','Реализация']):
        fig.text([.55,.755,.855][j],.706,k,size=10,color=BLUE,weight='bold')
    labels=[('gale','count','Отсчёты ≥ 17,2 м/с'),('gale','duration','Длительность, ч'),('gale','peak','Пик, м/с'),
            ('storm','count','Отсчёты ≥ 24,5 м/с'),('storm','duration','Длительность, ч'),('storm','peak','Пик, м/с')]
    for j,(name,k,label) in enumerate(labels):
        y=.65-j*.059
        color=INK if name=='gale' else HOT
        fig.text(.55,y,label,size=10,color=color)
        for i,kind in enumerate(['observed','generated']):
            val=s[kind][name][k]
            fig.text(.755+i*.1,y,str(val) if k=='count' else f'{val:.2f}',size=10,color=color)
    fig.text(x,.272,'Слева — годовые средние нормированных пиков. Справа — шестичасовые отсчёты и только полные эпизоды.',size=10,color=INK)
    fig.text(x,.222,'На северном крае ошибка климатической модели больше ошибки постоянной оценки. Частота редких штормов завышена.',size=10,color=HOT)
    fig.text(x,.177,'Совпадение общего среднего не подтверждает достоверность отдельного события над проливом.',size=10,color=HOT)
    fig.text(x,.086,'Hersbach et al. · Complete ERA5 · doi.org/10.24381/cds.143582cf · ARCO-ERA5 · 128 × 64',size=9,color=BLUE)
    fig.text(x,.045,'Contains modified Copernicus Climate Change Service information 2022. Neither the European Commission nor ECMWF is responsible for this use.',size=8.5,color=INK)
    return fig


if __name__=='__main__':
    with PdfPages(E.parent/'wind.pdf',metadata={'CreationDate':None,'ModDate':None}) as pdf:
        for i,(a,b) in enumerate(zip(read(E/'wind-native.json'),read(E/'wind-clock.json')['worlds'],strict=True)):
            fig=maps(Path(sys.argv[1]),a,b,i+1)
            pdf.savefig(fig)
            plt.close(fig)
        fig=heldout()
        pdf.savefig(fig)
        plt.close(fig)
