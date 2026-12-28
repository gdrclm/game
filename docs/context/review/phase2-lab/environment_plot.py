"""Measured responses on the same geographic addresses and the same colour scale."""
from pathlib import Path
import numpy as np
import sys
from transit_plot import page,plt,PdfPages,E,read,HOT,BLUE,INK,map_area,scale,SymLogNorm
from environment_contrast import current,compare,PAIRS


def panel(x,y,r,cut,n):
    assert compare(x,y)==r
    first=cut['contrast']
    assert first['start']==r['initial'] and first['finish']==r['final']
    sub='Профиль пара вместо однородного слоя' if n<3 else 'Деление шага пополам при том же профиле'
    fig=page('От водосбора к природным ограничениям',f'Мир {r["seed"]}   ·   {sub}   ·   Сдвиг за третий год, на сетке 256 × 128',n)
    land=x['land']
    titles=[('climate','humidityPressure','Влажность района'),('measured','waterStress','Водный стресс бассейна'),
        ('food','foodStress','Нагрузка на пищевые ресурсы'),('scarcity','deficitPersistence','Устойчивость дефицита'),
        ('timing','persistence','Непрерывность водной нагрузки'),('timing','recurrence','Возврат водной нагрузки')]
    for j,(k,key,name) in enumerate(titles):
        pos=.042+.313*(j%3)
        base=.55-.31*(j//3)
        z=y['channels'][k][key]-x['channels'][k][key]
        z[~land]=np.nan
        p=r['groups'][k][key]
        a,ax=map_area(fig,pos,base,.286,land,z,name,cmap='RdBu_r',norm=SymLogNorm(linthresh=.001,vmin=-1,vmax=1))
        ax.set_facecolor('#e4ebee')
        i=p['at']
        ax.scatter([i%256],[i//256],s=45,edgecolors='#11151b',facecolors='none',linewidths=1.,clip_on=False)
        fig.text(pos,base-.027,f"Смена в {p['changed']:,} из {p['count']:,}    ·    Среднее |Δ|   {p['meanAbs']:.5f}".replace(',',' '),size=9.4,color=INK)
    scale(fig,a,.047,.155,.38,['−1','−0,1','−0,01','−0,001','0','0,001','0,01','0,1','1'],[-1,-.1,-.01,-.001,0,.001,.01,.1,1])
    fig.text(.472,.159,'Серый фон вне опоры   ·   Круг у максимума |Δ|   ·   Красный означает рост',size=9,color=INK)
    fig.text(.472,.128,'Две карты справа внизу учитывают только участки без затопления весь год.',size=9,color=INK)
    u=first['results']['foodStress']
    fig.text(.043,.065,'Изоляция влияния на foodStress',weight='bold',size=11,color=BLUE)
    for k,(label,v) in enumerate(zip(['Только водосбор','Только район','Оба источника','Взаимодействие'],
                        [u['absolute'][j] for j in (0,2,4,5)])):
        left=.345+.157*k
        fig.text(left,.086,label,color=INK,size=9.2)
        fig.text(left,.05,f'{v:.6f}',weight='bold',color=BLUE,size=11)
    fig.text(.043,.018,'Среднее |Δ|. Геометрическая оценка стресса воды не изменилась.',size=8.5,color=HOT)
    return fig


if __name__=='__main__':
    rows=current(Path(sys.argv[1]))
    probes=read(E/'environment-probe.json')
    contrasts=read(E/'environment-delta.json')
    with PdfPages(E.parent/'environment.pdf',metadata={'CreationDate':None,'ModDate':None}) as pdf:
        for i,(a,b) in enumerate(PAIRS):
            fig=panel(rows[a],rows[b],contrasts[i],probes[i],i+1)
            pdf.savefig(fig)
            plt.close(fig)
