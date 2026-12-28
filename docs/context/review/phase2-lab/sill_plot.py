"""Fixed-scale readings from the signed trials. No geography, flow or weather is regenerated."""
from pathlib import Path
import numpy as np
import sys
from transit_plot import page,plt,PdfPages,E,read,unpack,HOT,BLUE,INK,map_area,scale,LogNorm,SymLogNorm
from simulation import season_signature,SHAPE
from proof4 import fingerprint
from physical_access import states,read_access


def panel(out,items,access,number,a,b,r):
    src,dest=items[a],items[b]
    assert [src['origin'],dest['origin']]==[r['first'],r['second']] and src['surface']==dest['surface']
    seed=r['seed']
    refined=number==3
    title='Устойчивость при делении шага пополам' if refined else 'Поток пара над склоном'
    fig=page(title,f'Мир {seed}   ·   Сумма за 360 суток третьего года, кг/м²   ·   Одинаковые рельеф, суша и ветер',number)
    panels=[]
    avail=[]
    for k,i in enumerate((a,b)):
        row=items[i]
        folder=out/row['mode']
        m=read(folder/f'{seed}.json')
        assert fingerprint(m)==row['origin']
        w=unpack(folder/f'{seed}-observations.npz')
        x=unpack(folder/f'{seed}-terrain.npz')
        assert m['staticHash']==season_signature(x)
        z=x['z']
        for j in range(8,12):
            assert m['seasons'][j]['source']==season_signature({p:v[j].reshape(SHAPE) for p,v in w.items()})
        rain=w['precip'][8:].sum(0)
        panels.append(rain)
        field=read_access(out,row,access[i])
        avail.append(field['newLocal'].sum(0)*90./m['steps'])
        label=row['current']
        assert label['peak']==rain.max()
        text=['Однородная влажность слоя','Профиль по ёмкости'][k] if not refined else 'Профиль по ёмкости'
        im,ax=map_area(fig,.045+.47*k,.441,.438,z,np.maximum(rain,1.),
              text+'   /   '+str(m['steps'])+' шагов за сезон',norm=LogNorm(vmin=1,vmax=40000),cmap='YlGnBu')
        y,x=divmod(rain.argmax(),256)
        ax.scatter([x],[y],s=56,edgecolors='#f03f25',facecolors='none',linewidths=1.3,clip_on=False)
        fig.text(.045+.47*k,.409,
                 f'Пик   {rain.max():,.0f}     /     Доля осадков на 1% площади   {label["fractionInTopPercent"]:.2%}'.replace(',',' '),
                 size=10,color=INK)
    scale(fig,im,.05,.365,.424,['≤1','10','100','1 000','10 000','40 000'],[1,10,100,1000,10000,40000])
    fig.text(.515,.36,'Круг отмечает пик. Внизу показана разность правого и левого полей.',size=9,color=INK)
    v=panels[1]-panels[0]
    d=avail[1]-avail[0]
    im,_=map_area(fig,.045,.072,.296,z,v,'Изменение осадков, кг/м²',cmap='BrBG',
                  norm=SymLogNorm(linthresh=10,vmin=-30000,vmax=30000))
    scale(fig,im,.053,.046,.276,['−10⁴','−10²','0','10²','10⁴'],[-10000,-100,0,100,10000])
    im,ax=map_area(fig,.37,.072,.296,z,np.ma.masked_where(z<=0,d),'Обновлённый сток на месте, суток',cmap='PuOr_r',
                  norm=SymLogNorm(linthresh=1,vmin=-360,vmax=360))
    y,x=divmod(abs(d).argmax(),256)
    ax.scatter([x],[y],s=70,edgecolors='#2733bc',facecolors='none',linewidths=1.,clip_on=False)
    scale(fig,im,.378,.046,.276,['−360','−10','0','10','360'],[-360,-10,0,10,360])
    net=r['channels']['newLocal']
    assert abs(d).max()==net['peakAbsDays']
    data=[('Осадки в целом',f'{v.sum()/panels[0].sum():+.2%}'),
          ('Сумма модулей',f'{abs(v).sum()/panels[0].sum():.2%}'),
          ('Смена длительности',f"{net['changed']} яч."),
          ('Средний сдвиг |Δ|',f"{net['meanAbsDays']:.2f} сут."),
          ('Потеря сезона',str(net['quarterLoss'])),('Прирост сезонов',str(net['quarterGain']))]
    for j,(key,value) in enumerate(data):
        y=.291-.037*j
        fig.text(.695,y,key,size=9.5,color=INK)
        fig.text(.95,y,value,ha='right',size=10,weight='bold',color=BLUE)
    fig.text(.695,.052,'Первый шаг каждого сезона исключён.',size=9,color=HOT)
    fig.text(.695,.032,'Круг отмечает наибольший сдвиг.',size=9,color=HOT)
    return fig


if __name__=='__main__':
    items=states()
    access=read(E/'access-2.json')
    with PdfPages(E.parent/'sill.pdf',metadata={'CreationDate':None,'ModDate':None}) as pdf:
        for i,(a,b) in enumerate([(3,0),(4,1),(0,2)]):
            fig=panel(Path(sys.argv[1]),items,access['observed'],i+1,a,b,access['differences'][i])
            pdf.savefig(fig)
            plt.close(fig)
