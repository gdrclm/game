"""Air observations on a common equal-area raster and measured carrier availability."""
from pathlib import Path
import numpy as np
import sys
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import LogNorm,SymLogNorm
from matplotlib.backends.backend_pdf import PdfPages
from proof4 import fingerprint,read,unpack
from ground import E
from roots import CONFIRMED,REPEATS
from simulation import season_signature,SHAPE

INK='#143843'
BLUE='#11658a'
HOT='#aa451e'
LIGHT='#f4f7f6'


def page(title,subtitle,page):
    fig=plt.figure(figsize=(13,8.5),facecolor='white')
    fig.text(.045,.941,'PATHS     /     PHASE 2     •     ЛАБОРАТОРИЯ',color=BLUE,weight='bold',size=10)
    fig.text(.952,.941,f'{page:02d}',size=10,ha='right',color=BLUE)
    fig.text(.045,.881,title,color=INK,size=21,weight='bold')
    fig.text(.045,.838,subtitle,size=11,color=INK)
    return fig


def map_area(fig,left,base,width,z,v,title,**kw):
    ax=fig.add_axes([left,base,width,width*13/17])
    a=ax.imshow(v.reshape(SHAPE),interpolation='nearest',**kw)
    ax.contour(z.reshape(SHAPE)>0,levels=[.5],colors='#182229',linewidths=.35)
    ax.set_title(title,loc='left',size=10.4,color=INK,pad=6,weight='bold')
    ax.set_xticks([])
    ax.set_yticks([])
    return a,ax


def scale(fig,a,left,bottom,width,labels,ticks):
    box=fig.add_axes([left,bottom,width,.012])
    cal=fig.colorbar(a,cax=box,orientation='horizontal')
    cal.set_ticks(ticks,labels=labels)
    cal.ax.tick_params(labelsize=8,colors=INK)


def climate(out,q,row):
    s=row['seed']
    fig=page('Осадки и перенос через склон',f'Мир {s}   ·   Сумма за 360 суток третьего года, кг/м²   ·   Чёрной линией показана граница суши',1 if s==2027808484 else 2)
    panels=[]
    archive=(q/'repeat' if s in REPEATS else q)/'cosine-1'
    for k,path in enumerate((archive,out/row['mode'])):
        m=read(path/f'{s}.json')
        assert fingerprint(m)==row['reference' if k==0 else 'origin']
        w=unpack(path/f'{s}-observations.npz')
        z=unpack(path/f'{s}-terrain.npz')['z']
        for j in range(8,12):
            assert m['seasons'][j]['source']==season_signature({p:v[j].reshape(SHAPE) for p,v in w.items()})
        rain=w['precip'][8:].sum(0)
        panels.append(rain)
        part=row[['old','current'][k]]
        assert part['peak']==rain.max()
        title=['Сохранённое состояние','Раздельный перенос слоёв'][k]
        a,ax=map_area(fig,.045+.47*k,.441,.438,z,np.maximum(rain,1.),title,
                      norm=LogNorm(vmin=1,vmax=40000),cmap='YlGnBu')
        y,x=divmod(rain.argmax(),256)
        ax.scatter([x],[y],s=56,edgecolors='#f03f25',facecolors='none',linewidths=1.3,clip_on=False)
        fig.text(.045+.47*k,.409,
                 f'Пик   {rain.max():,.0f}     /     Доля осадков на 1% площади   {part["fractionInTopPercent"]:.2%}'.replace(',',' '),
                 size=10,color=INK)
    scale(fig,a,.05,.365,.424,['≤1','10','100','1 000','10 000','40 000'],[1,10,100,1000,10000,40000])
    fig.text(.515,.36,'Логарифмические шкалы. Внизу до ±10 линейно. Круг отмечает пик.',size=9,color=INK)
    v=panels[1]-panels[0]
    im,_=map_area(fig,.045,.072,.296,z,v,'Изменение осадков, кг/м²',cmap='BrBG',norm=SymLogNorm(linthresh=10,vmin=-30000,vmax=30000))
    scale(fig,im,.053,.046,.276,['−10⁴','−10²','0','10²','10⁴'],[-10000,-100,0,100,10000])
    x=.38
    fig.text(x,.279,'Что изменилось на общей сетке',size=12,color=INK,weight='bold')
    for j,(k,label) in enumerate([('mean','Среднее по планете, кг/м²'),('landMean','Над сушей, кг/м²'),
                              ('seaMean','Над водой, кг/м²'),('annualSnowChange','Прирост снега за год, кг/м²')]):
        y=.23-.04*j
        fig.text(x,y,label,size=10,color=INK)
        fig.text(.68,y,f'{row["old"][k]:.2f}   →   {row["current"][k]:.2f}',size=10,color=BLUE,weight='bold')
    fig.text(x,.049,'Пики сохраняются. Оператор завышает доступный запас на части высоких переходов.',size=9,color=HOT)
    return fig


def marine(out,receipts):
    data=read(E/'motion.json')
    fig=page('Доступность моря и фактические маршруты','Открытая вода на двух исходных мирах   ·   Доля времени с выходом в соседнюю макроячейку',3)
    for k,row in enumerate(data[:2]):
        s=row['seed']
        a=unpack(out/f'{s}-motion.npz')
        z=(a['sea']<0).astype(float)
        val=np.ma.array(a['cross'].sum(0)/(4*row['steps']),mask=z>0)
        cmap=plt.get_cmap('Blues').copy()
        cmap.set_bad('#edddbd')
        im,_=map_area(fig,.045+.47*k,.445,.438,z,val,str(s),vmin=0.,vmax=1.,cmap=cmap)
    scale(fig,im,.05,.414,.43,['0','25%','50%','75%','100%'],[0,.25,.5,.75,1.])
    fig.text(.515,.41,'Бежевый цвет обозначает сушу. Здесь нет погодного риска и выбора порта.',size=9,color=INK)
    ax=fig.add_axes([.09,.075,.46,.25])
    x=np.arange(len(receipts))
    n=np.array([v['groups'] for v in receipts])
    g=np.array([v['absentExpanded'] for v in receipts])
    ax.barh(x,n,color='#d1dce0')
    ax.barh(x,n-g,color='#086b65')
    ax.set_yticks(x,labels=[v['seed'] for v in receipts],fontsize=8)
    ax.invert_yaxis()
    ax.set_title('Локальные группы и участие в измеренных путях',loc='left',fontsize=10,color=INK,weight='bold')
    ax.tick_params(axis='x',labelsize=8)
    ax.spines[['top','right']].set_visible(False)
    fig.text(.6,.28,f'{(n-g).sum()} из {n.sum()} групп',size=18,color='#086b65',weight='bold')
    fig.text(.6,.226,'имеют высадку на пути с общим открытым окном.',size=10,color=INK)
    fig.text(.6,.142,'Серым показаны группы без доказанной связи\nс этими линиями. Терминалы охватывают лишь часть\nберегов. Отсутствие линии не доказывает изоляцию.',size=10,linespacing=1.4,color=INK)
    fig.text(.6,.064,'471 проверенный путь   •   3 без одновременного окна',size=10,color=HOT,weight='bold')
    return fig


def draw(q,out):
    info=read(E/'air-1.json')
    with PdfPages(E.parent/'crossing.pdf',metadata={'CreationDate':None,'ModDate':None}) as doc:
        for record in info['worlds']:
            fig=climate(out,q,record)
            doc.savefig(fig)
            plt.close(fig)
        fig=marine(out,read(E/'structural.json'))
        doc.savefig(fig)
        plt.close(fig)


if __name__=='__main__':
    draw(*map(Path,sys.argv[1:3]))
