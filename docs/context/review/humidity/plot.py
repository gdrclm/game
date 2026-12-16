"""Plot the measured coverage and the conditional transport limit."""
import sys
import csv
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap
from matplotlib.patches import Patch
import numpy as np
from audit import PINS,HERE,read

def draw(folder):
    with (HERE/'cohorts.csv').open() as f:
        rows={v['group']:v for v in csv.DictReader(f) if v['seed']=='all'}
    bg='#f7f6f0'
    fg='#162e42'
    plt.rcParams.update({'text.color':fg,'axes.labelcolor':fg,'xtick.color':fg,
                         'ytick.color':fg,'font.family':'DejaVu Sans'})
    fig=plt.figure(figsize=(14,11),facecolor=bg)
    fig.text(.055,.949,'06-A2-L     /     ДИАГНОСТИКА АТМОСФЕРНОЙ ВЛАГИ',weight='bold',color='#136f6f',size=12)
    fig.text(.055,.897,'Где четыре пробы находят источник влаги',weight='bold',size=24)
    palette=['#d8e3e7','#007b76','#edb458','#ce5b36','#793e57']
    names=['Вода','Источник найден','Ветер проходит мимо','Вне радиуса лучей','Источник дальше 4 клеток']
    fig.legend(handles=[Patch(color=c,label=t) for c,t in zip(palette,names)],loc='upper left',
               bbox_to_anchor=(.05,.88),ncol=5,frameon=False,fontsize=11)
    for i,pin in enumerate(PINS):
        _,(masks,counts,_,_)=read(pin['integrated'],folder)
        land=masks['land']
        a=land.astype(int)
        for k,key in enumerate(['windMiss','radialMiss','noNearby']):
            a[land&counts[key]]=k+2
        ax=fig.add_axes([.055+.459*(i%2),.587-.26*(i//2),.433,.224])
        ax.imshow(a.reshape(128,256),cmap=ListedColormap(palette),vmin=0,vmax=4,interpolation='nearest')
        ax.set_title(f"{pin['integrated']['seed']}     /     без источника в пробах   {masks['zero'].sum()} из {land.sum()}",
                     loc='left',size=11,weight='bold')
        ax.set_axis_off()
    ax=fig.add_axes([.124,.082,.388,.166],facecolor=bg)
    x=np.arange(5)
    keys=['distance1','distance2','distance3','distance4','farWater']
    values=[float(rows[k]['wet']) for k in keys]
    high=[float(rows[k]['afterFullRay']) for k in keys]
    ax.plot(x,values,'o-',color=palette[1],label='4 шага',lw=2)
    ax.plot(x,high,'s--',color=palette[4],label='До границы',lw=2)
    ax.set_xticks(x,['1','2','3','4','>4'])
    ax.set_ylim(0,.22)
    ax.set_ylabel('Средняя влажность')
    ax.set_xlabel('Расстояние до воды по 8 соседям')
    ax.set_title('Все четыре мира, фиксированная суша',loc='left',weight='bold',size=12)
    ax.spines[['right','top']].set_visible(False)
    ax.grid(axis='y',alpha=.3)
    ax.legend(loc='upper right',frameon=False)
    fig.text(.56,.237,'23 653 клетки без местной и наветренной подпитки',weight='bold',size=12)
    fig.text(.56,.171,'Для 20 452 из них продолжение луча достигает источника.\nМаксимум влажности в этой группе после продления — 0,199.\nИз сухого диапазона не вышла ни одна клетка.',size=11,linespacing=1.5)
    fig.text(.56,.076,'Цвет показывает доступ к источнику, включая местный.\nВ оранжевых клетках источник близок по 8 соседям,\nно недостижим четырьмя пробами при любом угле.\nШкала влажности условная. Осадки не измеряются.',size=10,linespacing=1.45)
    fig.savefig(folder/'coverage.png',dpi=150)
    fig.savefig(folder/'check.png',dpi=70)

if __name__=='__main__':
    draw(Path(sys.argv[1]))
