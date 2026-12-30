"""Conditional agreement within the archive and transfer to the spherical source."""
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import sys,json

folder=Path(__file__).parent/'evidence'
read=lambda n:json.loads((folder/(n+'.json')).read_text())
raw,test=read('wind-gauges'),read('wind-gauge-test')
assert [(a['year'],a['hash']) for a in raw['trials']]==[(a['year'],a['hash']) for a in test['trials']]
assert [(a['seed'],a['climate']) for a in raw['actual']]==[(a['seed'],a['climate']) for a in test['actual']]
labels=['Исходный','Давление','Ветер','Оба']
colors=['#2D4452','#129687','#437CB3','#BB614B']
fig,axes=plt.subplots(2,2,figsize=(11.2,6.45),sharex=True)
for j,(name,desc) in enumerate([('water','Открытая вода и прибрежная вода'),('land','Ячейка целиком на суше')]):
    for k in range(2):
        tags=['archive','pressure','vector','both']
        rows=[]
        for t in tags:
            if k==0:
                a=[d['arms'][t][name] for d in raw['trials']] if t=='archive' else [d['arms'][t]['stats'][name]for d in test['trials']]
            else:
                a=[d['report'][name] for d in raw['actual']] if t=='archive' else [d['arms'][t][name] for d in test['actual']]
            rows.append(np.array([s['outside']for s in a])*100)
        ax=axes[k,j]
        ax.set_ylim((0,100))
        ax.grid(axis='y',color='#d4dde2',lw=.6)
        ax.set_axisbelow(True)
        ax.spines[['right','top','left']].set_visible(False)
        ax.tick_params(length=0,pad=6)
        ax.set_xticks(range(len(labels)),labels)
        for t,h in enumerate(rows):
            ax.vlines(t,h.min(),h.max(),color=colors[t],linewidth=2)
            ax.scatter(np.linspace(t-.064,t+.064,len(h)),h,color=colors[t],s=32,edgecolor='white',linewidth=.6)
            ax.text(t,h.max()+3,f'{h.mean():.1f}%',ha='center',color=colors[t],fontweight='bold')
        ax.set_xlim(-.48,3.48)
        if not k: ax.set_title(desc,loc='left',pad=10,fontsize=12)
        if not j: ax.set_ylabel(('4 сферы' if k else '5 лет ERA5')+'  ·  доля, %')
fig.suptitle('Где хотя бы один признак вышел за пределы своей обучающей группы',x=.065,y=.965,ha='left',fontweight='bold',size=15)
fig.text(.065,.885,'Использованы одинаковые способы измерения при обучении и применении. Точки показывают отдельные годы или миры.')
fig.text(.065,.035,'Цифры дают среднее по точкам. Высокое значение ограничивает перенос. Диагностика не измеряет частоту события.')
fig.subplots_adjust(left=.1,bottom=.15,right=.98,top=.79,wspace=.15,hspace=.12)
fig.savefig(Path(sys.argv[1])/'gauges.png',dpi=123)
