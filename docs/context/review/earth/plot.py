"""Numerical figures for the isolated lab. No geographic rendering."""
import json
from pathlib import Path
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
import numpy as np

root = Path(__file__).parent
d = json.loads((root/'ledger.json').read_text())
lab = json.loads((root/'results.json').read_text())
rows = lab['rows']
navy, teal, orange, paper, gray = '#162e46','#007369','#ba4d24','#fbfaf6','#dae1e2'
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':11,'pdf.fonttype':42,
                     'axes.labelcolor':navy,'xtick.color':navy,'ytick.color':navy,
                     'axes.spines.top':False,'axes.spines.right':False,
                     'axes.edgecolor':gray,'text.color':navy,'axes.facecolor':paper})

def title(n, heading, subtitle):
    global fig
    fig=plt.figure(figsize=(14,9),facecolor=paper)
    txt(.055,.939,'PATHS      /      06-A2-D      •      ИЗОЛИРОВАННЫЙ СТЕНД',11,teal)
    txt(.91,.939,f'0{n}   /   02',11,teal)
    txt(.055,.859,heading,23)
    txt(.055,.808,subtitle,12,navy,'normal')
    txt(.055,.035,'earth-column-lab-v1      /      12.12.2026',10,teal)
    txt(.71,.035,'Генератор миров не изменён',10,teal)

def txt(x,y,s,size=13,c=navy,weight='bold'):
    fig.text(x,y,s,fontsize=size,color=c,weight=weight)

def panel(x,w=.35):
    a=fig.add_axes([x,.28,w,.39])
    a.grid(axis='x',color=gray,lw=.7)
    a.set_axisbelow(True)
    return a

def finish():
    pdf.savefig(fig)
    plt.close(fig)

with PdfPages(root/'figures.pdf',metadata={'Title':'Paths · Земные ориентиры и связанная вода','CreationDate':None}) as pdf:
    title(1,'Две шкалы для одной опорной колонки',
          'Слева приведены оценки CRUST1.0 с осадками. Справа показано, как меняется отношение мощности к H при разных соглашениях.')
    txt(.055,.722,'01   /   Мощность коры по типам, км',14,teal)
    txt(.54,.722,'02   /   Безразмерное отношение T₀ / H',14,teal)
    labels=['A1   Океан','B-   Плато¹','M-   Растяжение','D-   Платформа','G1   Архей','R2   Гималаи']
    a=panel(.19,.28)
    for i,label in enumerate(labels):
        lo,mid,hi=d['types'][label[:2]]['thickness']
        a.plot([lo,hi],[i,i],lw=6,color=gray,solid_capstyle='round')
        a.plot(mid,i,'o',color=teal,ms=9)
    a.set(yticks=range(6),yticklabels=labels,ylim=(5.6,-.6),xlim=(0,80))
    a=panel(.65,.27)
    for i,s in enumerate(d['analogues'].values()):
        x=s['T0overH']
        c=teal if i<3 else orange
        a.plot(x,i,'o',color=c,ms=10)
        a.text(x+.024,i,f'{x:.3f}'.replace('.',','),va='center',color=c,weight='bold')
    a.axhline(2.5,c=gray)
    a.set(xlim=(.95,1.81),yticks=range(6),ylim=(5.6,-.6),
          yticklabels=['Объём, p = 1','Объём, среднее','Объём, p = 2',
                       'Пара, ρₘ = 3,24','Пара, ρₘ = 3,34','Пара, ρₘ = 3,39'])
    txt(.055,.182,'Полоса охватывает P05–P95. Точка отмечает медиану.',11)
    txt(.055,.133,'¹ B- включает также кору с влиянием расплавов.',10,navy,'normal')
    txt(.55,.182,'Объём сопоставляет запас на всей площади.',11,teal)
    txt(.55,.133,'Пара сопоставляет плавучесть D- и A1 до нагрузки.',11,orange)
    finish()

    title(2,'Нагрузка воды меняет границу затопления',
          'Шесть сеток 16 × 12 используют исходные подсиды и запасы. Это лабораторные профили без географии и текущих контактов V1.')
    txt(.055,.722,'01   /   Уровень воды при одинаковом запасе, V',14,teal)
    txt(.54,.722,'02   /   Доля соседей одного типа, %',14,teal)
    a=panel(.158,.31)
    b=panel(.64,.30)
    for i,r in enumerate(rows):
        s=r['scenarios']['volumeMean']
        for ax,x,y in [(a,s['h'],s['passiveH']),(b,r['stats']['allSame']*100,r['stats']['treeSame']*100)]:
            ax.plot([x,y],[i,i],c=gray,lw=3)
            ax.plot(x,i,'o',ms=9,c=teal)
            ax.plot(y,i,'D',ms=7,c=orange)
    for ax in (a,b):
        ax.set(yticks=range(6),yticklabels=[str(r['seed']) for r in rows],ylim=(5.6,-.6))
    b.axvline(d['adjacentSameType']*100,c=navy,ls='--',lw=1.5)
    b.set(xlim=(50,91),xticks=np.arange(50,91,10))
    txt(.055,.188,'Круг — связанная нагрузка. Ромб — пассивная вода.',11)
    txt(.055,.135,'Для всех шести сеток выбран один масштаб по среднему W.',10,navy,'normal')
    txt(.54,.188,'Круг — все рёбра. Ромб — только рёбра роста.',11)
    txt(.54,.135,'Пунктир — 85,1% в меридиональных парах CRUST1.0.',10,navy,'normal')
    finish()
